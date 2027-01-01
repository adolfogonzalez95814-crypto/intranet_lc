"""Escrituras del expediente: el archivo y la base cambian juntos (spec 007, historia 2).

En disco debe quedar exactamente lo que señala la base, también tras cada fallo provocado.
"""

import pytest
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, OperationalError, connection, transaction
from django.db.models import ProtectedError

from apps.audit.models import AuditLog
from apps.authz.authorize import AccessDenied, authorize
from apps.authz.models import Permission, Role, RolePermission
from apps.authz.services import set_user_roles
from apps.documents import samples, services
from apps.documents.models import DocumentRequest, DocumentType, StoredFile
from apps.documents.storage import PrivateStorage
from apps.documents.tests.helpers import (
    assert_disk_matches_database,
    request_for,
    saved_file,
    seed_rh_role,
)
from apps.employees.tests.helpers import account, employee
from apps.org.models import Department

pytestmark = pytest.mark.django_db

ORIGINAL = "INE de Ana Prueba.pdf"
CHANGED = (
    "Este documento cambió mientras lo tenía abierto. No se guardó nada: revise el actual "
    "y vuelva a intentarlo."
)


def upload(title="A", name=ORIGINAL, content=None):
    return SimpleUploadedFile(name, content or samples.pdf(title))


def content(stored):
    with stored.file.open("rb") as file:
        return file.read()


def reread(document):
    return DocumentRequest.objects.get(pk=document.pk)


def state():
    """Todo lo que un intento fallido no debe tocar."""
    return (
        list(DocumentRequest.objects.order_by("pk").values()),
        list(StoredFile.objects.order_by("pk").values()),
        AuditLog.objects.count(),
    )


def records():
    return list(
        AuditLog.objects.filter(action__startswith="documents.")
        .order_by("pk")
        .values("user__username", "action", "entity", "entity_id", "result", "data")
    )


def record(document, action, size=None, format="PDF"):
    extra = {} if size is None else {"size": size}  # al eliminar no va
    return {
        "user__username": "rh",
        "action": f"documents.{action}",
        "entity": "document",
        "entity_id": str(document.pk),
        "result": "ALLOW",
        "data": {
            "employee": {"id": document.employee.pk, "label": str(document.employee)},
            "document": {"id": document.pk, "label": document.name},
            "format": format,
            **extra,
        },
    }


@pytest.fixture
def store(django_capture_on_commit_callbacks):
    """`store_file` con los borrados de después del commit ya ejecutados."""

    def run(actor, document, file, *, seen):
        with django_capture_on_commit_callbacks(execute=True):
            services.store_file(actor, document, file, seen=seen)
        return reread(document)

    return run


@pytest.fixture
def rh():
    return account("rh", "RH")


@pytest.fixture
def asked():
    return request_for(employee("1"), "Copia INE")


@pytest.fixture
def replaced(asked):
    """Un documento con actual y anterior: el siguiente reemplazo borra un archivo."""
    asked.current_file = saved_file(samples.pdf("B"))
    asked.previous_file = saved_file(samples.pdf("A"))
    asked.save()
    return asked


def test_the_first_upload_and_the_replacements(store, rh, asked, private_files):
    contents = [samples.pdf(title, pages) for pages, title in enumerate("ABC", start=1)]
    current, seen = None, None
    for step, data in enumerate(contents):
        previous, current = current, store(rh, asked, upload(content=data), seen=seen)
        seen = current.current_file_id

        assert content(current.current_file) == data
        stored = current.current_file
        assert (stored.format, stored.size, stored.uploaded_by) == ("PDF", len(data), rh)
        if step:
            assert current.previous_file_id == previous.current_file_id
            assert content(current.previous_file) == contents[step - 1]
        else:
            assert current.previous_file is None
        assert_disk_matches_database(private_files)

    assert StoredFile.objects.count() == 2  # A ya no está
    assert records() == [
        record(asked, "upload", len(contents[0])),
        record(asked, "replace", len(contents[1])),
        record(asked, "replace", len(contents[2])),
    ]
    names = " ".join(StoredFile.objects.values_list("file", flat=True))
    assert "INE de" not in names + str(records())


def test_uploading_after_a_deletion_keeps_the_previous_version(store, rh, asked, private_files):
    kept = saved_file(samples.pdf("C"))
    asked.previous_file = kept
    asked.save()
    data = samples.jpg()

    after = store(rh, asked, upload(name="d.jpg", content=data), seen=None)

    assert after.previous_file == kept
    assert content(after.current_file) == data
    assert records() == [record(asked, "upload", len(data), "JPG")]
    assert_disk_matches_database(private_files)


def test_the_thumbnail_goes_with_its_version(store, rh, replaced, private_files):
    oldest = replaced.previous_file
    oldest.thumbnail.save("x.jpg", ContentFile(samples.jpg()))

    store(rh, replaced, upload(), seen=replaced.current_file_id)

    assert not StoredFile.objects.filter(pk=oldest.pk).exists()
    assert_disk_matches_database(private_files)


@pytest.mark.parametrize("seen", ["none", "old", "deleted"])
def test_another_current_file_than_the_one_in_view(store, rh, replaced, private_files, seen):
    if seen == "deleted":  # la persona veía un actual que ya se eliminó
        shown, oldest = replaced.current_file_id, replaced.previous_file
        replaced.previous_file, replaced.current_file = replaced.current_file, None
        replaced.save()
        oldest.file.delete(save=False)
        oldest.delete()
    else:
        shown = None if seen == "none" else replaced.previous_file_id
    before = state()

    with pytest.raises(ValidationError) as error:
        store(rh, replaced, upload(), seen=shown)

    assert error.value.messages == [CHANGED]
    assert state() == before
    assert_disk_matches_database(private_files)


@pytest.mark.parametrize("why", ["unmarked", "retired"])
def test_a_document_no_longer_requested_keeps_the_file(store, rh, asked, private_files, why):
    if why == "unmarked":
        DocumentRequest.objects.filter(pk=asked.pk).update(is_requested=False)
    else:
        DocumentType.objects.filter(pk=asked.document_type_id).update(is_active=False)

    after = store(rh, asked, upload(), seen=None)

    assert after.current_file is not None
    assert after.is_requested == (why == "retired")  # no lo vuelve a marcar
    assert_disk_matches_database(private_files)


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        (None, None, "Seleccione un archivo."),
        ("f.pdf", b"%PDF-1.7", "Solo se aceptan fotos JPG o PNG."),
        ("f.jpg", b"x" * (2 * 1024 * 1024 + 1), "La foto pesa más de 2 MB."),
        ("f.jpg", b"%PDF-1.7", "El archivo no es un JPG o PNG válido."),
    ],
)
def test_the_photo_has_its_own_limits(store, rh, private_files, name, data, message):
    kind = DocumentType.objects.get(key=DocumentType.PHOTO_KEY)
    asked = request_for(employee("1"), kind)
    before = state()

    with pytest.raises(ValidationError) as error:
        store(rh, asked, name and SimpleUploadedFile(name, data), seen=None)

    assert error.value.messages == [message]
    assert state() == before
    assert_disk_matches_database(private_files)


def test_a_document_that_is_not_the_photo_takes_more_than_two_megabytes(
    store, rh, asked, private_files
):
    data = samples.pdf() + b" " * (3 * 1024 * 1024)

    assert store(rh, asked, upload(content=data), seen=None).current_file.size == len(data)
    assert_disk_matches_database(private_files)


def test_permission_lost_with_the_window_open(store, rh, replaced, private_files):
    assert authorize(rh, "documents.manage", replaced.employee)  # permisos ya cargados
    set_user_roles(type(rh).objects.get(pk=rh.pk), Role.objects.filter(name="Empleado"))
    before = state()

    with pytest.raises(AccessDenied):
        store(rh, replaced, upload(), seen=replaced.current_file_id)

    assert state() == before
    assert_disk_matches_database(private_files)


@pytest.mark.parametrize("role", ["Empleado", "Jefe"])
def test_without_manage_not_even_on_your_own_record(store, private_files, role):
    user = account("persona", role)
    asked = request_for(employee("1", user=user), "Copia INE")
    before = state()

    with pytest.raises(AccessDenied):
        store(user, asked, upload(), seen=None)

    assert state() == before
    assert_disk_matches_database(private_files)


def test_department_scope(store, private_files):
    mine, other = (Department.objects.create(name=name) for name in ("Uno", "Dos"))
    role = Role.objects.create(name="Carga de área")
    RolePermission.objects.create(
        role=role, permission=Permission.objects.get(code="documents.manage"), scope="department"
    )
    user = account("area", role.name)
    employee("1", department=mine, user=user)
    near = request_for(employee("2", department=mine), "Copia INE")
    far = request_for(employee("3", department=other), "Copia INE")

    with pytest.raises(AccessDenied):
        store(user, far, upload(), seen=None)
    assert store(user, near, upload(), seen=None).current_file is not None

    assert reread(far).current_file is None
    assert_disk_matches_database(private_files)


def fail(*args, **kwargs):
    raise DatabaseError("provocado")


@pytest.mark.parametrize("failure", ["audit", "database", "disk", "delete_row"])
def test_a_failure_leaves_everything_as_it_was(
    store, rh, replaced, private_files, monkeypatch, failure
):
    def broken_query(execute, sql, *args):
        starts = {"database": "UPDATE `document_requests`", "delete_row": "DELETE FROM"}
        if sql.startswith(starts[failure]):
            fail()
        return execute(sql, *args)

    def partial_write(storage, name, file):
        path = private_files / name
        path.write_bytes(b"a medias")
        raise OSError("disco lleno")

    before = state()
    wrappers = []
    if failure == "audit":
        monkeypatch.setattr(services, "log_event", fail)
    elif failure == "disk":
        monkeypatch.setattr(PrivateStorage, "_save", partial_write)
    else:
        wrappers = [connection.execute_wrapper(broken_query)]

    with pytest.raises(OSError if failure == "disk" else DatabaseError):
        if wrappers:
            with wrappers[0]:
                store(rh, replaced, upload(), seen=replaced.current_file_id)
        else:
            store(rh, replaced, upload(), seen=replaced.current_file_id)

    assert state() == before
    assert_disk_matches_database(private_files)


def test_a_version_that_someone_else_points_at_is_never_deleted(store, rh, replaced, private_files):
    # La base lo admite: el anterior de una solicitud puede ser el actual de otra.
    other = request_for(employee("2"), "Copia INE", current_file=replaced.previous_file)
    before = state()

    with pytest.raises(ProtectedError):
        store(rh, replaced, upload(), seen=replaced.current_file_id)

    assert state() == before
    assert content(reread(other).current_file) == samples.pdf("A")
    assert_disk_matches_database(private_files)


def test_an_old_file_that_cannot_be_deleted_does_not_fail_the_change(
    store, rh, replaced, private_files, monkeypatch, caplog
):
    oldest = replaced.previous_file.file.name

    def locked(storage, name):
        raise PermissionError("en uso")

    monkeypatch.setattr(PrivateStorage, "delete", locked)

    after = store(rh, replaced, upload(), seen=replaced.current_file_id)

    assert content(after.current_file) == samples.pdf("A")
    assert after.previous_file == replaced.current_file
    assert oldest in caplog.text
    (private_files / oldest).unlink()  # lo único que sobra es el que no se dejó borrar
    assert_disk_matches_database(private_files)


# --- eliminar ---


@pytest.fixture
def delete(django_capture_on_commit_callbacks):
    def run(actor, document, *, seen):
        with django_capture_on_commit_callbacks(execute=True):
            services.delete_file(actor, document, seen=seen)
        return reread(document)

    return run


def test_deleting_keeps_the_file_as_the_previous_version(
    store, delete, rh, replaced, private_files
):
    current = replaced.current_file

    after = delete(rh, replaced, seen=current.pk)

    assert (after.current_file, after.previous_file) == (None, current)
    assert after.is_requested  # vuelve a quedar pendiente
    assert content(after.previous_file) == samples.pdf("B")
    assert_disk_matches_database(private_files)  # A ya no está
    assert records() == [record(replaced, "delete")]

    again = store(rh, after, upload("D"), seen=None)

    assert again.previous_file == current
    assert content(again.current_file) == samples.pdf("D")
    assert_disk_matches_database(private_files)


def test_deleting_the_only_version_deletes_nothing(delete, rh, asked, private_files):
    asked.current_file = saved_file(samples.jpg(), "JPG")
    asked.save()

    after = delete(rh, asked, seen=asked.current_file_id)

    assert after.previous_file == asked.current_file
    assert records() == [record(asked, "delete", format="JPG")]
    assert_disk_matches_database(private_files)


@pytest.mark.parametrize("why", ["other", "none", "pending", "unmarked", "retired"])
def test_there_is_no_longer_what_was_going_to_be_deleted(delete, rh, replaced, private_files, why):
    seen = replaced.current_file_id
    if why == "other":
        seen = replaced.previous_file_id
    elif why == "none":
        seen = None
    elif why == "pending":
        seen = None
        replaced = request_for(employee("2"), "Copia INE")
    elif why == "unmarked":
        DocumentRequest.objects.filter(pk=replaced.pk).update(is_requested=False)
    else:
        DocumentType.objects.filter(pk=replaced.document_type_id).update(is_active=False)
    before = state()

    with pytest.raises(ValidationError) as error:
        delete(rh, replaced, seen=seen)

    assert error.value.messages == [CHANGED]
    assert state() == before
    assert_disk_matches_database(private_files)


def test_deleting_without_permission(delete, private_files):
    user = account("persona", "Empleado")
    asked = request_for(
        employee("1", user=user), "Copia INE", current_file=saved_file(samples.pdf())
    )
    before = state()

    with pytest.raises(AccessDenied):
        delete(user, asked, seen=asked.current_file_id)

    assert state() == before
    assert_disk_matches_database(private_files)


@pytest.mark.parametrize("failure", ["audit", "database"])
def test_a_failed_deletion_leaves_everything_as_it_was(
    delete, rh, replaced, private_files, monkeypatch, failure
):
    def broken_query(execute, sql, *args):
        if failure == "database" and sql.startswith("DELETE FROM"):
            fail()
        return execute(sql, *args)

    if failure == "audit":
        monkeypatch.setattr(services, "log_event", fail)
    before = state()

    with pytest.raises(DatabaseError), connection.execute_wrapper(broken_query):
        delete(rh, replaced, seen=replaced.current_file_id)

    assert state() == before
    assert_disk_matches_database(private_files)


# --- con transacciones de verdad: confirmar, deshacer y borrar ocurren como en producción ---


@pytest.fixture
def real():
    """Los datos se crean aquí: el vaciado de otras pruebas transaccionales borra los sembrados."""
    seed_rh_role()
    kind, _ = DocumentType.objects.get_or_create(name="Copia INE")
    asked = request_for(employee("1"), kind)
    asked.current_file = saved_file(samples.pdf("B"))
    asked.previous_file = saved_file(samples.pdf("A"))
    asked.save()
    return account("rh", "RH"), asked


def replace(real, **extra):
    rh, asked = real
    services.store_file(rh, asked, upload("C"), seen=extra.get("seen", asked.current_file_id))


@pytest.mark.django_db(transaction=True)
def test_real_commit_deletes_only_the_displaced_version(real, private_files):
    oldest = private_files / real[1].previous_file.file.name

    replace(real)

    assert not oldest.exists()
    assert_disk_matches_database(private_files)


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("failure", ["audit", "commit"])
def test_real_rollback(real, private_files, monkeypatch, failure):
    before = state()
    if failure == "audit":
        monkeypatch.setattr(services, "log_event", fail)
    else:
        monkeypatch.setattr(connection, "commit", fail)

    with pytest.raises(DatabaseError):
        replace(real)

    monkeypatch.undo()
    assert state() == before
    assert_disk_matches_database(private_files)


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("fails", [True, False])
def test_inside_a_bigger_transaction(real, private_files, fails):
    before = state()

    def save_more():
        with services.files_discarded_on_failure(), transaction.atomic():
            replace(real)
            if fails:
                raise RuntimeError("falla lo de fuera")

    if fails:
        with pytest.raises(RuntimeError):
            save_more()
        assert state() == before
    else:
        save_more()
        assert StoredFile.objects.count() == 2
        assert state() != before
    assert_disk_matches_database(private_files)


@pytest.mark.django_db(transaction=True)
def test_an_error_after_the_commit_keeps_the_saved_file(real, private_files):
    # Un aviso posterior de otro código falla: la base ya señala al archivo nuevo.
    def other_hook():
        raise RuntimeError("después del commit")

    with pytest.raises(RuntimeError):
        with services.files_discarded_on_failure(), transaction.atomic():
            transaction.on_commit(other_hook)
            replace(real)

    current = reread(real[1]).current_file
    assert content(current) == samples.pdf("C")


@pytest.mark.django_db(transaction=True)
def test_a_deadlock_inside_a_bigger_transaction_leaves_no_file(real, private_files):
    def deadlock(execute, sql, params, many, context):
        if sql.startswith("INSERT INTO `audit_log`"):
            execute("ROLLBACK", None, False, context)  # MySQL deshace la transacción entera
            raise OperationalError(1213, "Deadlock found")
        return execute(sql, params, many, context)

    with pytest.raises(OperationalError), connection.execute_wrapper(deadlock):
        with services.files_discarded_on_failure(), transaction.atomic():
            replace(real)

    connection.close()
    assert_disk_matches_database(private_files)
