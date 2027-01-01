"""La ventana de subir y reemplazar (spec 007: FR-009, FR-010, FR-014; escenarios 1, 4, 5 y 6)."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.authz.models import Permission, Role, RolePermission
from apps.documents import samples
from apps.documents.models import DocumentRequest, DocumentType, StoredFile
from apps.documents.tests.helpers import assert_disk_matches_database, request_for, saved_file
from apps.employees.tests.helpers import (
    HX,
    account,
    by_id,
    denials,
    employee,
    errors_by_field,
    page_of,
    window,
)

pytestmark = pytest.mark.django_db

CHANGED = (
    "Este documento cambió mientras lo tenía abierto. No se guardó nada: revise el actual "
    "y vuelva a intentarlo."
)
KEPT = "El archivo actual se guardará como versión anterior."
LOST = "La versión anterior que estaba guardada se borrará definitivamente."


def address(document):
    return reverse("documents:upload", args=[document.pk])


def record(document):
    return reverse("documents:record", args=[document.employee_id])


def pdf(title="A", name="INE de Ana.pdf"):
    return SimpleUploadedFile(name, samples.pdf(title))


def send(client, document, file=None, seen="", headers=HX):
    data = {"visto": seen}
    if file is not None:
        data["archivo"] = file
    return client.post(address(document), data, headers=headers)


def opener(client, document):
    """La dirección con la que el botón del visor abre la ventana."""
    viewer = reverse("documents:viewer", args=[document.pk])
    return by_id(window(client.get(viewer, headers=HX)), "document-upload").attrs["hx-get"]


def opened(client, document):
    return window(client.get(opener(client, document), headers=HX)).one("upload-modal")


def seen_by(modal):
    (field,) = [n for n in modal.by_tag("input") if n.attrs["name"] == "visto"]
    return field.attrs.get("value", "")


def consequences(modal):
    return [item.text for node in modal.all("consequences") for item in node.by_tag("li")]


def reread(document):
    return DocumentRequest.objects.get(pk=document.pk)


def state():
    return (
        list(DocumentRequest.objects.order_by("pk").values()),
        list(StoredFile.objects.order_by("pk").values()),
        AuditLog.objects.exclude(result="DENY").count(),
    )


def assert_saved(response):
    assert response.status_code == 200
    assert response["HX-Reswap"] == "none"
    # Primero se redibuja la pantalla y después se cierra la ventana.
    assert response["HX-Trigger-After-Swap"] == "documents-changed, modal-close"
    assert "Documento guardado." in response.content.decode()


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
def asked(ana):
    return request_for(ana, "Copia INE")


@pytest.fixture
def uploaded(asked):
    asked.current_file = saved_file(samples.pdf("B"))
    asked.save()
    return asked


def test_the_window_of_a_pending_document(client, rh, asked):
    assert address(asked) == f"/expedientes/documentos/{asked.pk}/subir/"

    response = client.get(address(asked), headers=HX)
    modal = window(response).one("upload-modal")

    assert "no-store" in response["Cache-Control"]
    assert modal.one("modal-title").text == "Subir Documento"
    assert modal.one("modal-description").text == "Copia INE de Ana López (1024)"
    (form,) = modal.by_tag("form")
    assert form.attrs["hx-post"] == address(asked)
    # Sin esto htmx no envía el archivo y no avisa.
    assert form.attrs["hx-encoding"] == "multipart/form-data"
    assert (form.attrs["hx-target"], form.attrs["hx-sync"]) == ("#modal-content", "this:drop")
    assert form.attrs["hx-disabled-elt"] == "find [data-ui='modal-submit']"
    field = by_id(modal, "id_archivo")
    assert (field.attrs["type"], field.attrs["accept"]) == ("file", ".pdf,.jpg,.jpeg,.png")
    assert "autofocus" in field.attrs
    assert by_id(modal, "id_archivo_label").text == "Archivo *"
    assert by_id(modal, "id_archivo_helptext").text == "PDF, JPG o PNG de hasta 10 MB."
    assert seen_by(modal) == ""
    assert consequences(modal) == []
    assert modal.one("modal-cancel").text == "Cancelar"
    assert modal.one("modal-submit").text == "Subir"


def test_the_window_says_what_happens_to_the_versions(client, rh, uploaded):
    modal = opened(client, uploaded)

    assert seen_by(modal) == str(uploaded.current_file_id)
    assert consequences(modal) == [KEPT]

    uploaded.previous_file = saved_file(samples.pdf("A"))
    uploaded.save()

    assert consequences(opened(client, uploaded)) == [KEPT, LOST]


def test_uploading_and_replacing(client, rh, asked):
    assert_saved(send(client, asked, pdf("A")))
    first = reread(asked).current_file

    assert_saved(send(client, asked, pdf("B"), seen=first.pk))

    after = reread(asked)
    assert after.previous_file == first
    with after.current_file.file.open("rb") as file:
        assert file.read() == samples.pdf("B")


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        (None, None, "Seleccione un archivo."),
        ("a.pdf", b"", "El archivo está vacío."),
        ("a.pdf", b"%PDF-" + b"0" * (10 * 1024 * 1024), "El archivo pesa más de 10 MB."),
        ("a.docx", b"PK", "Solo se aceptan archivos PDF, JPG o PNG."),
        ("a.pdf", b"no soy un PDF", "El archivo no es un PDF, JPG o PNG válido."),
    ],
    ids=["none", "empty", "big", "format", "content"],
)
def test_a_rejected_file_keeps_the_window_open(
    client, rh, uploaded, private_files, name, data, message
):
    before = state()

    file = SimpleUploadedFile(name, data) if name else None
    response = send(client, uploaded, file, seen=uploaded.current_file_id)

    modal = window(response).one("upload-modal")
    assert errors_by_field(modal) == {"archivo": [message]}
    field = by_id(modal, "id_archivo")
    assert field.attrs["aria-invalid"] == "true"
    assert "id_archivo_error" in field.attrs["aria-describedby"]
    assert "HX-Trigger-After-Swap" not in response
    assert state() == before
    assert_disk_matches_database(private_files)


def test_the_photo_has_its_own_texts(client, rh, ana):
    asked = request_for(ana, DocumentType.objects.get(key=DocumentType.PHOTO_KEY))

    modal = opened(client, asked)
    assert by_id(modal, "id_archivo").attrs["accept"] == ".jpg,.jpeg,.png"
    assert by_id(modal, "id_archivo_helptext").text == "JPG o PNG de hasta 2 MB."

    rejected = window(send(client, asked, pdf()))
    assert errors_by_field(rejected) == {"archivo": ["Solo se aceptan fotos JPG o PNG."]}


@pytest.mark.parametrize("seen", ["", "999999", "no-soy-un-id", "²"])
def test_a_document_that_changed_can_only_be_closed(client, rh, uploaded, seen):
    before = state()

    response = send(client, uploaded, pdf("C"), seen=seen)

    modal = window(response).one("upload-modal")
    assert modal.one("conflict-reason").text == CHANGED
    # Sin formulario: no se puede reintentar con la versión vieja sin mirar la actual.
    assert modal.by_tag("form") == [] and modal.all("modal-submit") == []
    assert modal.one("modal-cancel").text == "Cerrar"
    assert "autofocus" in modal.one("modal-cancel").attrs
    assert response["HX-Trigger-After-Swap"] == "documents-changed"
    assert state() == before


def test_a_double_submit_saves_one_version(client, rh, asked, private_files):
    assert_saved(send(client, asked, pdf("A")))

    second = window(send(client, asked, pdf("A")))

    assert second.one("conflict-reason").text == CHANGED
    assert StoredFile.objects.count() == 1
    assert_disk_matches_database(private_files)


@pytest.mark.parametrize("why", ["unmarked", "retired"])
def test_unrequested_with_the_window_open_keeps_the_file(client, rh, asked, why):
    if why == "unmarked":
        DocumentRequest.objects.filter(pk=asked.pk).update(is_requested=False)
    else:
        DocumentType.objects.filter(pk=asked.document_type_id).update(is_active=False)

    # Abrir de nuevo la ventana ya no se puede; enviar la que estaba abierta, sí.
    assert client.get(address(asked), headers=HX).status_code == 404
    assert_saved(send(client, asked, pdf()))

    assert reread(asked).current_file is not None
    # La pantalla se vuelve a pedir y el visor queda sin selección, no con un error.
    page = page_of(client.get(record(asked), {"documento": asked.pk}, headers=HX))
    assert by_id(page, "viewer-document").one("viewer-empty").text == (
        "Seleccione un documento de la lista."
    )


def test_without_htmx_there_is_no_window(client, rh, asked):
    response = client.get(address(asked))

    assert response.status_code == 302
    assert response["Location"] == f"{record(asked)}?documento={asked.pk}"

    assert send(client, asked, pdf(), headers={}).status_code == 302
    assert reread(asked).current_file is None


def test_an_employee_out_of_sight_is_not_found(client, asked):
    # Dado de baja: quien solo sube documentos no lo ve.
    client.force_login(custom_account("carga", "documents.manage"))
    asked.employee.is_active = False
    asked.employee.save()

    assert client.get(address(asked), headers=HX).status_code == 404
    assert send(client, asked, pdf()).status_code == 404


def custom_account(name, *codes):
    role = Role.objects.create(name=f"rol {name}")
    for code in codes:
        RolePermission.objects.create(
            role=role, permission=Permission.objects.get(code=code), scope="all"
        )
    return account(name, role.name)


@pytest.mark.parametrize("who", ["Empleado", "Jefe", "solo consulta"])
@pytest.mark.parametrize("own", [True, False], ids=["own", "other"])
def test_without_manage_the_request_is_denied_and_logged(client, private_files, who, own):
    if who == "solo consulta":
        user = custom_account("persona", "documents.view")
    else:
        user = account("persona", who)
    person = employee("1", user=user) if own else employee("1")
    asked = request_for(person, "Copia INE")
    client.force_login(user)
    before = state()

    assert client.get(address(asked), headers=HX).status_code == 403
    assert denials().count() == 0  # las consultas negadas no se registran
    assert send(client, asked, pdf()).status_code == 403

    assert denials().count() == 1
    assert state() == before
    assert_disk_matches_database(private_files)


def test_the_button_only_for_who_can_manage(client, rh, asked, uploaded):
    def buttons():
        viewer = reverse("documents:viewer", args=[asked.pk])
        from_row = page_of(client.get(viewer, headers=HX))
        from_page = page_of(client.get(record(asked), {"documento": asked.pk}))
        return [node for page in (from_row, from_page) for node in page.all("document-upload")]

    for button in (found := buttons()):
        assert button.text == "Subir nuevo"
        assert button.attrs["id"] == "document-upload"  # el foco vuelve por aquí
        assert button.attrs["hx-get"] == f"{address(asked)}?visto={asked.current_file_id}"
        assert (button.attrs["hx-target"], button.attrs["hx-swap"]) == (
            "#modal-content",
            "innerHTML",
        )
    assert len(found) == 2

    client.force_login(custom_account("consulta", "documents.view"))
    assert buttons() == []


def test_the_screen_asks_for_itself_after_saving(client, rh, uploaded):
    page = page_of(client.get(record(uploaded), {"documento": uploaded.pk, "volver": "q=ana"}))

    refresh = by_id(page, "record-refresh")
    assert refresh.attrs["hx-trigger"] == "documents-changed from:body"
    assert refresh.attrs["hx-get"].startswith(f"{record(uploaded)}?volver=q%3Dana")
    assert refresh.attrs["hx-include"] == (
        "#record-tab-value, #record-search, #record-status, #open-document"
    )
    assert (refresh.attrs["hx-target"], refresh.attrs["hx-select"]) == (
        "#viewer",
        "#viewer-document",
    )
    # Como al elegir una fila: la lista cambia por dentro y no salta.
    assert refresh.attrs["hx-select-oob"] == "#record-tabs, #record-list:innerHTML"

    # La respuesta trae de dónde tomar esas partes, con el documento abierto.
    again = page_of(client.get(record(uploaded), {"documento": uploaded.pk}, headers=HX))
    assert by_id(again, "viewer-document").one("viewer-title").text == "Copia INE"
    assert by_id(again, "record-list") and by_id(again, "record-tabs")


def test_from_a_stale_viewer_the_window_only_explains(client, rh, asked):
    stale = opener(client, asked)  # lo ve pendiente
    asked.current_file = saved_file(samples.pdf())
    asked.save()

    modal = window(client.get(stale, headers=HX)).one("upload-modal")

    assert modal.one("conflict-reason").text == CHANGED
    assert modal.by_tag("form") == []


def test_the_file_is_marked_as_required(client, rh, asked):
    assert "*" in opened(client, asked).one("upload-file-label").text
