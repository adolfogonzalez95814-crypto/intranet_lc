"""Ver y descargar el archivo actual (spec 007: FR-007, FR-013, FR-039, FR-041, FR-042)."""

import os
from urllib.parse import unquote

import pytest
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.authz.models import Permission, Role, RolePermission
from apps.authz.services import set_user_roles
from apps.documents import samples, selectors, services
from apps.documents.models import DocumentType
from apps.documents.tests.helpers import request_for, saved_file
from apps.employees.tests.helpers import account, employee

pytestmark = pytest.mark.django_db

ROUTES = ["view", "download"]
LOST = "El archivo no está disponible. Avise a TI."


def address(route, document):
    return reverse(f"documents:{route}", args=[document.pk])


def body(response):
    assert response.status_code == 200
    # En trozos: el archivo nunca se carga entero en memoria.
    assert response.streaming
    # El cliente de pruebas cierra la respuesta al terminar de leerla.
    return b"".join(response.streaming_content)


def downloads():
    return AuditLog.objects.filter(action="documents.download")


def ana(number="1024"):
    person = employee(number, first_name="Ana", last_name="López")
    person.employee_number = number
    person.save()
    return person


def document(person, kind="Copia INE", content=None, format="PDF", **extra):
    content = content or samples.pdf("Actual")
    return request_for(person, kind, current_file=saved_file(content, format), **extra)


@pytest.fixture
def rh(client):
    user = account("rh", "RH")
    client.force_login(user)
    return user


def test_the_addresses():
    assert reverse("documents:view", args=[7]) == "/expedientes/documentos/7/ver/"
    assert reverse("documents:download", args=[7]) == "/expedientes/documentos/7/descargar/"


@pytest.mark.parametrize(
    "format, content_type, content",
    [
        ("PDF", "application/pdf", samples.pdf()),
        ("JPG", "image/jpeg", samples.jpg()),
        ("PNG", "image/png", samples.png()),
    ],
)
@pytest.mark.parametrize(
    "route, disposition, frame",
    [("view", "inline", "SAMEORIGIN"), ("download", "attachment", "DENY")],
)
def test_the_file_is_delivered_with_the_system_headers(
    client, rh, route, disposition, frame, format, content_type, content
):
    asked = document(ana(), content=content, format=format)

    response = client.get(address(route, asked))

    assert body(response) == content
    assert response["Content-Type"] == content_type
    assert response["Content-Disposition"] == (
        f'{disposition}; filename="Copia INE - 1024.{format.lower()}"'
    )
    assert response["Content-Length"] == str(len(content))
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["X-Frame-Options"] == frame
    assert response["Cache-Control"] == "private, no-store"


@pytest.mark.parametrize(
    "name, filename",
    [
        ("Número de Seguridad Social", "Número de Seguridad Social - 1024.pdf"),
        ('CV / otro "bis"\\: <a>|b?*', "CV - otro bis- ab - 1024.pdf"),
        ("Acta\r\n\tnueva\x00\u202e", "Acta nueva - 1024.pdf"),
    ],
)
def test_the_file_name_keeps_accents_and_drops_what_a_file_cannot_carry(client, rh, name, filename):
    asked = document(ana(), DocumentType.objects.get_or_create(name=name)[0])

    disposition = client.get(address("download", asked))["Content-Disposition"]

    kind, _, value = disposition.partition("; ")
    assert kind == "attachment"
    assert unquote(
        value.removeprefix("filename*=utf-8''").removeprefix("filename=").strip('"')
    ) == (filename)


def test_downloading_records_once_and_viewing_does_not(client, rh):
    person = ana()
    asked = document(person)

    body(client.get(address("view", asked)))
    assert downloads().count() == 0
    body(client.get(address("download", asked)))

    entry = downloads().get()
    assert (entry.user, entry.entity, entry.entity_id, entry.result) == (
        rh,
        "document",
        str(asked.pk),
        "ALLOW",
    )
    assert entry.data == {
        "employee": {"id": person.pk, "label": str(person)},
        "document": {"id": asked.pk, "label": "Copia INE"},
        "format": "PDF",
    }


@pytest.mark.parametrize("method", ["head", "post"])
def test_only_a_get_downloads(client, rh, method):
    asked = document(ana())

    assert getattr(client, method)(address("download", asked)).status_code == 405
    assert downloads().count() == 0


def test_without_audit_nothing_is_delivered(client, rh, monkeypatch):
    asked = document(ana())
    opened = []
    real_open = selectors.open_file

    def spy(stored):
        opened.append(real_open(stored))
        return opened[-1]

    def fail(*args, **kwargs):
        raise RuntimeError("sin auditoría")

    monkeypatch.setattr(selectors, "open_file", spy)
    monkeypatch.setattr(services, "log_event", fail)

    with pytest.raises(RuntimeError):
        client.get(address("download", asked))

    (handle,) = opened
    assert handle.closed


@pytest.mark.parametrize("route", ROUTES)
def test_a_file_lost_on_disk_says_so_and_records_nothing(client, rh, route):
    asked = document(ana())
    os.remove(asked.current_file.file.path)

    response = client.get(address(route, asked))

    assert response.status_code == 404
    content = response.content.decode()
    assert LOST in content and 'class="error-card"' in content
    assert response["X-Frame-Options"] == "DENY"
    assert downloads().count() == 0


@pytest.mark.parametrize("route", ROUTES)
def test_what_is_not_in_force_or_has_no_file_does_not_exist(client, rh, route):
    person = ana()
    unasked = document(person, "Alta IMSS", is_requested=False)
    retired = document(person, DocumentType.objects.create(name="Viejo", is_active=False))
    pending = request_for(person, "Copia CURP", previous_file=saved_file(samples.pdf()))

    for asked in (unasked, retired, pending):
        response = client.get(address(route, asked))
        assert response.status_code == 404
        assert response["X-Frame-Options"] == "DENY"
    assert downloads().count() == 0


@pytest.mark.parametrize("route", ROUTES)
def test_only_the_current_file_is_delivered(client, rh, route):
    old, new = samples.pdf("Anterior"), samples.pdf("Actual")
    asked = document(ana(), content=new, previous_file=saved_file(old))

    assert body(client.get(address(route, asked))) == new


@pytest.mark.parametrize("route", ROUTES)
def test_rh_reaches_the_record_of_a_deactivated_employee_and_who_cannot_see_it_does_not(
    client, rh, route
):
    leaver = employee("0002", is_active=False)
    asked = document(leaver)
    body(client.get(address(route, asked)))

    role = Role.objects.create(name="Consulta")
    for code in ("employees.view", "documents.view"):
        RolePermission.objects.create(
            role=role, permission=Permission.objects.get(code=code), scope="all"
        )
    reader = account("lector")
    set_user_roles(reader, [role])
    client.force_login(reader)

    assert client.get(address(route, asked)).status_code == 404


@pytest.mark.parametrize("role", ["Jefe", "Empleado"])
@pytest.mark.parametrize("route", ROUTES)
def test_without_the_permission_it_is_denied_also_for_the_own_file(client, route, role):
    user = account("persona", role)
    own = employee("0001", user=user)
    client.force_login(user)

    for asked in (document(own), document(employee("0002", manager=own))):
        response = client.get(address(route, asked))
        assert response.status_code == 403
        assert response["X-Frame-Options"] == "DENY"
    assert downloads().count() == 0


@pytest.mark.parametrize("route", ROUTES)
def test_without_a_session_it_goes_to_the_login(client, route):
    url = address(route, document(ana()))

    response = client.get(url)

    assert response.status_code == 302
    assert response["Location"] == f"/cuenta/login/?next={url}"
    assert downloads().count() == 0
