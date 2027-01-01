"""La ventana de eliminar (spec 007: FR-009, FR-012, FR-014; escenarios 3, 5 y 6)."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.authz.models import Permission, Role, RolePermission
from apps.documents import samples
from apps.documents.models import DocumentRequest, DocumentType, StoredFile
from apps.documents.tests.helpers import assert_disk_matches_database, request_for, saved_file
from apps.employees.tests.helpers import HX, account, by_id, denials, employee, page_of, window

pytestmark = pytest.mark.django_db

CHANGED = (
    "Este documento cambió mientras lo tenía abierto. No se guardó nada: revise el actual "
    "y vuelva a intentarlo."
)
CONSEQUENCES = [
    "Quedará como pendiente de subir.",
    "El archivo actual se guardará como versión anterior.",
]
LOST = "La versión anterior que estaba guardada se borrará definitivamente."


def address(document):
    return reverse("documents:delete", args=[document.pk])


def record(document):
    return reverse("documents:record", args=[document.employee_id])


def send(client, document, seen, headers=HX):
    return client.post(address(document), {"visto": seen or ""}, headers=headers)


def opener(client, document):
    """La dirección con la que el botón del visor abre la ventana."""
    viewer = reverse("documents:viewer", args=[document.pk])
    return by_id(window(client.get(viewer, headers=HX)), "document-delete").attrs["hx-get"]


def opened(client, document):
    return window(client.get(opener(client, document), headers=HX)).one("delete-modal")


def reread(document):
    return DocumentRequest.objects.get(pk=document.pk)


def state():
    return (
        list(DocumentRequest.objects.order_by("pk").values()),
        list(StoredFile.objects.order_by("pk").values()),
        AuditLog.objects.exclude(result="DENY").count(),
    )


def assert_conflict(response):
    modal = window(response).one("delete-modal")
    assert modal.one("conflict-reason").text == CHANGED
    assert modal.by_tag("form") == [] and modal.all("modal-submit") == []
    assert modal.one("modal-cancel").text == "Cerrar"
    assert "autofocus" in modal.one("modal-cancel").attrs
    assert response["HX-Trigger-After-Swap"] == "documents-changed"


def custom_account(name, *codes):
    role = Role.objects.create(name=f"rol {name}")
    for code in codes:
        RolePermission.objects.create(
            role=role, permission=Permission.objects.get(code=code), scope="all"
        )
    return account(name, role.name)


@pytest.fixture
def rh(client):
    user = account("rh", "RH")
    client.force_login(user)
    return user


@pytest.fixture
def ana():
    person = employee("1", first_name="Ana", last_name="López")
    person.employee_number = "1024"
    person.save()
    return person


@pytest.fixture
def uploaded(ana):
    return request_for(ana, "Copia INE", current_file=saved_file(samples.pdf("B")))


def test_the_window_asks_before_deleting(client, rh, uploaded):
    assert address(uploaded) == f"/expedientes/documentos/{uploaded.pk}/eliminar/"

    response = client.get(opener(client, uploaded), headers=HX)
    modal = window(response).one("delete-modal")

    assert "no-store" in response["Cache-Control"]
    assert modal.one("modal-title").text == "Eliminar Documento"
    assert modal.one("modal-description").text == "Revise las consecuencias antes de confirmar."
    assert modal.one("confirm-question").text == '¿Eliminar "Copia INE" de Ana López (1024)?'
    assert consequences(modal) == CONSEQUENCES
    (form,) = modal.by_tag("form")
    assert form.attrs["hx-post"] == address(uploaded)
    assert (form.attrs["hx-target"], form.attrs["hx-sync"]) == ("#modal-content", "this:drop")
    assert form.attrs["hx-disabled-elt"] == "find [data-ui='modal-submit']"
    (seen,) = [n for n in form.by_tag("input") if n.attrs["name"] == "visto"]
    assert seen.attrs["value"] == str(uploaded.current_file_id)
    # El foco empieza en "Cancelar": la acción destructiva nunca es la de por omisión.
    assert "autofocus" in modal.one("modal-cancel").attrs
    assert modal.one("modal-cancel").text == "Cancelar"
    assert modal.one("modal-submit").text == "Eliminar"
    assert "window__submit--danger" in modal.one("modal-submit").attrs["class"]


def consequences(modal):
    return [item.text for item in modal.one("consequences").by_tag("li")]


def test_the_window_warns_that_the_older_version_goes_away(client, rh, uploaded):
    uploaded.previous_file = saved_file(samples.pdf("A"))
    uploaded.save()

    assert consequences(opened(client, uploaded)) == [*CONSEQUENCES, LOST]


def test_deleting_leaves_the_document_pending(
    client, rh, uploaded, private_files, django_capture_on_commit_callbacks
):
    uploaded.previous_file = saved_file(samples.pdf("A"))
    uploaded.save()
    current = uploaded.current_file

    with django_capture_on_commit_callbacks(execute=True):
        response = send(client, uploaded, current.pk)

    assert response.status_code == 200
    assert response["HX-Reswap"] == "none"
    assert response["HX-Trigger-After-Swap"] == "documents-changed, modal-close"
    assert "Documento eliminado." in response.content.decode()
    after = reread(uploaded)
    assert (after.current_file, after.previous_file) == (None, current)
    assert_disk_matches_database(private_files)
    assert AuditLog.objects.filter(action="documents.delete").count() == 1

    page = page_of(client.get(record(uploaded), {"documento": uploaded.pk}, headers=HX))
    assert by_id(page, "viewer-document").one("viewer-empty").text == (
        "Este documento está pendiente de subir."
    )
    assert page.one("document-pending").text == "Pendiente de subir"


def test_a_file_lost_on_disk_can_be_deleted(
    client, rh, uploaded, django_capture_on_commit_callbacks
):
    uploaded.previous_file = saved_file(samples.pdf("A"))
    uploaded.save()
    current = uploaded.current_file
    current.file.storage.delete(current.file.name)
    uploaded.previous_file.file.storage.delete(uploaded.previous_file.file.name)

    page = page_of(client.get(record(uploaded), {"documento": uploaded.pk}))
    assert (
        page.one("document-delete").attrs["hx-get"]
        == f"{address(uploaded)}?visto={uploaded.current_file_id}"
    )
    with django_capture_on_commit_callbacks(execute=True):
        assert send(client, uploaded, current.pk).status_code == 200

    assert reread(uploaded).current_file is None


@pytest.mark.parametrize("seen", [None, 999999, "no-soy-un-id"])
def test_a_document_that_changed_is_not_deleted(client, rh, uploaded, seen):
    before = state()

    assert_conflict(send(client, uploaded, seen))

    assert state() == before


@pytest.mark.parametrize("why", ["unmarked", "retired"])
def test_unrequested_with_the_window_open_is_not_deleted(client, rh, uploaded, why):
    if why == "unmarked":
        DocumentRequest.objects.filter(pk=uploaded.pk).update(is_requested=False)
    else:
        DocumentType.objects.filter(pk=uploaded.document_type_id).update(is_active=False)
    before = state()

    assert client.get(address(uploaded), headers=HX).status_code == 404
    assert_conflict(send(client, uploaded, uploaded.current_file_id))

    assert state() == before


def test_a_pending_document_has_nothing_to_delete(client, rh, ana):
    pending = request_for(ana, "Copia INE")

    # El botón está apagado: si se llega aquí es porque se eliminó mientras tanto.
    assert_conflict(client.get(address(pending), headers=HX))


def test_a_double_submit_deletes_once(client, rh, uploaded):
    send(client, uploaded, uploaded.current_file_id)

    assert_conflict(send(client, uploaded, uploaded.current_file_id))
    assert AuditLog.objects.filter(action="documents.delete").count() == 1


def test_without_htmx_there_is_no_window(client, rh, uploaded):
    response = client.get(address(uploaded))

    assert response.status_code == 302
    assert response["Location"] == f"{record(uploaded)}?documento={uploaded.pk}"
    assert send(client, uploaded, uploaded.current_file_id, headers={}).status_code == 302
    assert reread(uploaded).current_file is not None


@pytest.mark.parametrize("who", ["Empleado", "Jefe", "solo consulta"])
@pytest.mark.parametrize("own", [True, False], ids=["own", "other"])
def test_without_manage_the_request_is_denied_and_logged(client, private_files, who, own):
    if who == "solo consulta":
        user = custom_account("persona", "documents.view")
    else:
        user = account("persona", who)
    person = employee("1", user=user) if own else employee("1")
    asked = request_for(person, "Copia INE", current_file=saved_file(samples.pdf()))
    client.force_login(user)
    before = state()

    assert client.get(address(asked), headers=HX).status_code == 403
    assert denials().count() == 0  # las consultas negadas no se registran
    assert send(client, asked, asked.current_file_id).status_code == 403

    assert denials().count() == 1
    assert state() == before
    assert_disk_matches_database(private_files)


def buttons(client, document):
    """Los botones del visor, en el orden en que se ven, al elegir una fila y al entrar."""
    viewer = reverse("documents:viewer", args=[document.pk])
    pages = (
        page_of(client.get(viewer, headers=HX)),
        page_of(client.get(record(document), {"documento": document.pk})),
    )
    names = ("document-download", "document-delete", "document-upload")
    for page in pages:
        yield [n for n in page.walk() if n.attrs.get("data-ui") in names]


def test_the_button_sits_between_download_and_upload(client, rh, uploaded):
    for download, delete, upload in buttons(client, uploaded):
        assert [b.text for b in (download, delete, upload)] == [
            "Descargar",
            "Eliminar",
            "Subir nuevo",
        ]
        assert delete.attrs["id"] == "document-delete"  # el foco vuelve por aquí
        assert delete.attrs["hx-get"] == f"{address(uploaded)}?visto={uploaded.current_file_id}"
        assert (delete.attrs["hx-target"], delete.attrs["hx-swap"]) == (
            "#modal-content",
            "innerHTML",
        )
        assert "aria-disabled" not in delete.attrs


def test_a_pending_document_can_neither_be_downloaded_nor_deleted(client, rh, ana):
    pending = request_for(ana, "Copia INE")

    for download, delete, _ in buttons(client, pending):
        assert "disabled" in download.attrs
        # Apagado pero enfocable: tras eliminar, el foco vuelve a él y no se pierde.
        assert delete.attrs["aria-disabled"] == "true"
        assert delete.attrs["id"] == "document-delete"
        assert "disabled" not in delete.attrs and "hx-get" not in delete.attrs


def test_only_who_can_manage_sees_it(client, uploaded):
    client.force_login(custom_account("consulta", "documents.view"))

    for found in buttons(client, uploaded):
        assert [b.attrs["data-ui"] for b in found] == ["document-download"]


def test_from_a_stale_viewer_the_window_only_explains(client, rh, uploaded):
    # Quien la abre todavía ve el anterior: eliminar ahora borraría justo ese para siempre.
    stale = opener(client, uploaded)
    uploaded.previous_file, uploaded.current_file = uploaded.current_file, saved_file(samples.pdf())
    uploaded.save()

    assert_conflict(client.get(stale, headers=HX))


def test_a_tampered_version_is_a_conflict_and_not_an_error(client, rh, uploaded):
    before = state()

    for seen in ("x", "\0", "-1", "9" * 5000):
        assert_conflict(client.get(address(uploaded), {"visto": seen}, headers=HX))
        assert_conflict(send(client, uploaded, seen))

    assert state() == before


def test_a_signed_responsive_is_uploaded_and_deleted_like_a_document(
    client, rh, ana, private_files, django_capture_on_commit_callbacks
):
    signed = request_for(ana, "Monitor")
    upload = SimpleUploadedFile("firmada.pdf", samples.pdf())
    url = reverse("documents:upload", args=[signed.pk])

    with django_capture_on_commit_callbacks(execute=True):
        client.post(url, {"visto": "", "archivo": upload}, headers=HX)
        send(client, signed, reread(signed).current_file_id)

    after = reread(signed)
    assert after.current_file is None and after.previous_file is not None
    records = AuditLog.objects.filter(entity="document", entity_id=signed.pk).order_by("pk")
    assert [(r.action, r.data["document"]["label"]) for r in records] == [
        ("documents.upload", "FO-RSC-18 - monitor"),
        ("documents.delete", "FO-RSC-18 - monitor"),
    ]
    assert_disk_matches_database(private_files)
