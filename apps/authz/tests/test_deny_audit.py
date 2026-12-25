"""Auditoría de las escrituras denegadas (FR-028, FR-029, SC-006, research R6)."""

import logging

import pytest
from django.db import OperationalError
from django.test import Client, RequestFactory

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.authz import services
from apps.authz.authorize import AccessDenied
from apps.employees.models import Employee

pytestmark = [pytest.mark.django_db, pytest.mark.urls("tests.urls_authz")]

SENT = {"phone": "999-enviado"}


def login(client, org, who):
    client.force_login(org.users[who])
    return client


def events():
    """Solo las denegaciones: preparar la escena también escribe auditoría."""
    return AuditLog.objects.filter(result="DENY")


def phone(org, key):
    return Employee.objects.get(pk=org.employees[key].pk).phone


def only_event():
    (event,) = events()
    return (
        event.user.username,
        event.action,
        event.entity,
        event.entity_id,
        event.result,
        event.data,
    )


@pytest.mark.parametrize("htmx", [False, True])
def test_missing_permission_is_logged_once_without_what_was_sent(client, org, htmx):
    path = f"/escritura-nombrada/{org.employees['ana'].pk}/"
    headers = {"HX-Request": "true"} if htmx else {}

    response = login(client, org, "luis").post(
        f"{path}?token=secreto-en-la-url", SENT, headers=headers
    )

    assert response.status_code == 403
    assert phone(org, "ana") == "555"
    assert only_event() == (
        "luis",
        "employees.manage",
        "endpoint",
        "test-write",
        "DENY",
        {"permission": "employees.manage", "method": "POST", "path": path},
    )


@pytest.mark.usefixtures("base_role_004")
def test_scope_on_a_record_halfway_through_is_rolled_back_and_logged(client, org):
    ana = org.employees["ana"]
    path = f"/escritura-registro/{ana.pk}/"

    response = login(client, org, "luis").post(path, SENT)

    assert response.status_code == 403
    assert phone(org, "ana") == "555"  # la vista escribió antes de comprobar
    assert only_event() == (
        "luis",
        "employees.view",
        "employee",
        str(ana.pk),
        "DENY",
        {"permission": "employees.view", "method": "POST", "path": path},
    )


@pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
def test_every_write_method_is_logged_once_per_attempt(client, org, method):
    send = getattr(login(client, org, "luis"), method)

    assert send("/consulta/").status_code == 403
    assert [e.data["method"] for e in events()] == [method.upper()]
    assert send("/clase/").status_code == 403
    assert events().count() == 2


@pytest.mark.parametrize("method", ["get", "head", "options", "trace"])
@pytest.mark.parametrize("path", ["/consulta/", "/clase/"])
def test_denied_reads_are_not_logged(client, org, method, path):
    response = getattr(login(client, org, "luis"), method)(path)

    assert response.status_code == 403
    assert not events().exists()


@pytest.mark.parametrize("path", ["/consulta/", "/escritura/1/"])
def test_visitor_without_session_is_sent_to_login_and_not_logged(client, org, path):
    response = client.post(path, SENT)

    assert response.status_code == 302
    assert response["Location"].startswith("/cuenta/login/")
    assert not events().exists()


def test_visitor_denied_by_a_public_view_is_not_logged(client, org, caplog):
    assert client.post("/escritura-publica/", SENT).status_code == 403
    assert not events().exists()
    assert not [r for r in caplog.records if r.name.startswith("apps.")]


def test_csrf_failure_is_not_logged(org):
    client = login(Client(enforce_csrf_checks=True), org, "luis")

    assert client.post(f"/escritura/{org.employees['ana'].pk}/", SENT).status_code == 403
    assert not events().exists()


def test_console_denial_is_not_logged(client, org):
    staff = User.objects.create_user("solo.consola", is_staff=True)
    client.force_login(staff)

    assert client.post("/admin/accounts/user/add/", {}).status_code == 403
    assert not events().exists()


def test_if_logging_fails_the_answer_is_the_same_403(client, org, monkeypatch, caplog):
    path = f"/escritura/{org.employees['ana'].pk}/"
    login(client, org, "luis")
    usual = client.post(path, SENT)

    def fail(*args, **kwargs):
        raise RuntimeError("sin auditoría")

    monkeypatch.setattr(services, "log_event", fail)
    caplog.clear()
    with caplog.at_level(logging.ERROR, logger="apps"):
        response = client.post(path, SENT)

    assert response.status_code == 403
    # La página trae un token CSRF distinto en cada respuesta, si lo trae.
    assert response.content == usual.content
    assert phone(org, "ana") == "555"
    assert [r.levelno for r in caplog.records if r.name.startswith("apps.")] == [logging.ERROR]


@pytest.mark.parametrize(
    ("path", "entity_id"),
    [
        # Sin nombre, Django da la ruta del código de la vista.
        ("/escritura/1/", "tests.urls_authz.write"),
        # Nombre y dirección más largos que las columnas.
        ("/escritura-larga/" + "a" * 300 + "/", "ruta-" + "x" * 59),
    ],
)
def test_unnamed_and_long_routes_are_logged(client, org, path, entity_id):
    response = login(client, org, "luis").post(path, SENT)

    assert response.status_code == 403
    (event,) = events()
    assert (event.entity, event.entity_id, event.data["path"]) == ("endpoint", entity_id, path)


def test_a_session_denied_by_a_public_view_is_logged(client, org):
    assert login(client, org, "luis").post("/escritura-publica/", SENT).status_code == 403
    assert [event.user.username for event in events()] == ["luis"]


def test_a_database_error_while_logging_keeps_the_403(client, org, monkeypatch):
    def fail(*args, **kwargs):
        raise OperationalError(2006, "sin conexión")

    monkeypatch.setattr(services, "log_event", fail)
    assert login(client, org, "luis").post("/consulta/", SENT).status_code == 403


def test_an_unsaved_record_is_logged_without_an_id(client, org):
    request = RequestFactory().post("/x/")
    request.user = org.users["luis"]
    services.log_denied(request, AccessDenied("employees.manage", Employee()))
    assert only_event()[2:4] == ("employee", "")
