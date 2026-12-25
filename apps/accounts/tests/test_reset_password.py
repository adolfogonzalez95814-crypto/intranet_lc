"""T209: servicio y acción "Restablecer contraseña" (FR-018, FR-019, FR-023)."""

import re
from unittest import mock

import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.views.debug import ExceptionReporter

from apps.accounts import services
from apps.audit.models import AuditLog
from apps.authz.models import Role
from apps.authz.services import set_user_roles

pytestmark = pytest.mark.django_db
User = get_user_model()
LIST_URL = "/admin/accounts/user/"
PASSWORD_RE = re.compile(r"(?<![A-Za-z0-9])([A-Za-z0-9]{12})(?![A-Za-z0-9])")


@pytest.fixture
def ti(db):
    return User.objects.create_superuser("ti", "clave-Ti-123")


@pytest.fixture
def ana(db):
    return User.objects.create_user("ana", "clave-Ana-123")


def _reset(client, *users):
    return client.post(
        LIST_URL,
        {"action": "reset_password", "_selected_action": [u.pk for u in users]},
        follow=True,
    )


def _shown(response, email):
    found = [str(m) for m in response.context["messages"] if email in str(m)]
    assert len(found) == 1
    return PASSWORD_RE.findall(found[0].split(email, 1)[1])[0]


def test_service_sets_new_password_returns_it_and_logs(ti, ana):
    new = services.reset_password(ti, ana)
    ana.refresh_from_db()
    assert len(new) == 12
    assert ana.check_password(new)
    assert not ana.check_password("clave-Ana-123")
    entry = AuditLog.objects.get()
    assert (entry.user, entry.action, entry.entity, entry.entity_id, entry.result) == (
        ti,
        "users.reset_password",
        "user",
        str(ana.pk),
        "ALLOW",
    )
    assert new not in str(entry.data)


def test_service_is_atomic_when_audit_fails(ti, ana):
    with mock.patch("apps.accounts.services.log_event", side_effect=RuntimeError("boom")):
        with pytest.raises(RuntimeError):
            services.reset_password(ti, ana)
    ana.refresh_from_db()
    assert ana.check_password("clave-Ana-123")
    assert AuditLog.objects.count() == 0


def test_action_shows_password_once_and_old_one_stops_working(client, ti, ana):
    client.force_login(ti)
    response = _reset(client, ana)
    new = _shown(response, "ana")
    ana.refresh_from_db()
    assert ana.check_password(new) and not ana.check_password("clave-Ana-123")
    assert new not in client.get(LIST_URL).content.decode()
    assert AuditLog.objects.filter(action="users.reset_password").count() == 1
    for entry in LogEntry.objects.all():
        assert new not in entry.change_message


def test_action_resets_each_selected_account_with_its_own_password(client, ti, ana):
    otra = User.objects.create_user("otra", "clave-Otra-123")
    client.force_login(ti)
    response = _reset(client, ana, otra)
    assert _shown(response, "ana") != _shown(response, "otra")
    assert AuditLog.objects.filter(action="users.reset_password").count() == 2


def test_two_consecutive_resets_only_last_works(client, ti, ana):
    client.force_login(ti)
    first = _shown(_reset(client, ana), "ana")
    second = _shown(_reset(client, ana), "ana")
    ana.refresh_from_db()
    assert first != second
    assert ana.check_password(second) and not ana.check_password(first)
    assert AuditLog.objects.count() == 2


def test_reset_closes_open_sessions_of_the_account(client, ti, ana):
    from django.test import Client

    other = Client()
    other.force_login(ana)
    assert other.get("/").status_code == 200
    client.force_login(ti)
    _reset(client, ana)
    response = other.get("/")
    assert response.status_code == 302 and "/cuenta/login/" in response["Location"]


def test_self_reset_is_allowed_and_closes_own_session(client, ti):
    client.force_login(ti)
    response = _reset(client, ti)
    assert response.status_code == 200
    assert AuditLog.objects.filter(action="users.reset_password", entity_id=str(ti.pk)).count() == 1
    follow = client.get("/admin/")
    assert follow.status_code == 302 and "login" in follow["Location"]


def test_account_without_the_it_role_cannot_reset_passwords(client, ti):
    """Ningún otro rol abre la consola (004 FR-022)."""
    viewer = User.objects.create_user("view", "clave-View-123")
    set_user_roles(viewer, [Role.objects.get(name="RH")])
    client.force_login(viewer)

    response = _reset(client, ti)

    assert "/admin/login/" in response.redirect_chain[0][0]
    ti.refresh_from_db()
    assert ti.check_password("clave-Ti-123")
    assert AuditLog.objects.count() == 0


def test_self_reset_shows_new_password_on_rendered_page(client, ti):
    client.force_login(ti)
    body = _reset(client, ti).content.decode()
    match = re.search(r"ti: ([A-Za-z0-9]{12})\.", body)
    assert match
    ti.refresh_from_db()
    assert ti.check_password(match.group(1))


# --- T418: la pantalla de contraseña de la consola queda auditada (004 FR-030) ---

NEW = "clave-Nueva-456-xyz"
MANUAL = {"password1": NEW, "password2": NEW, "usable_password": "true"}
DISABLED = {"usable_password": "false", "unset-password": ""}


def password_url(user):
    return f"{LIST_URL}{user.pk}/password/"


def reset_events():
    return list(AuditLog.objects.filter(action="users.reset_password").order_by("pk"))


@pytest.mark.parametrize(
    ("data", "mode"), [(MANUAL, "manual"), (DISABLED, "disabled")], ids=["manual", "sin-clave"]
)
def test_password_screen_logs_one_event_and_keeps_the_history(client, ti, ana, data, mode):
    client.force_login(ti)

    response = client.post(password_url(ana), data)

    assert response.status_code == 302
    ana.refresh_from_db()
    assert ana.check_password(NEW) if mode == "manual" else not ana.has_usable_password()
    [event] = reset_events()
    assert (event.user, event.entity, event.entity_id, event.result) == (
        ti,
        "user",
        str(ana.pk),
        "ALLOW",
    )
    assert event.data == {"mode": mode}
    assert event.created_at is not None
    assert LogEntry.objects.filter(object_id=str(ana.pk), user=ti).count() == 1


@pytest.mark.parametrize(
    "data",
    [{**MANUAL, "password2": "no-coincide-1"}, {**MANUAL, "password1": "1", "password2": "1"}],
    ids=["no-coinciden", "debil"],
)
def test_invalid_password_submission_logs_nothing(client, ti, ana, data):
    client.force_login(ti)

    response = client.post(password_url(ana), data)

    assert response.status_code == 200
    ana.refresh_from_db()
    assert ana.check_password("clave-Ana-123")
    assert not AuditLog.objects.exists()


def test_password_screen_saves_nothing_if_the_audit_fails(client, ti, ana):
    client.force_login(ti)
    client.raise_request_exception = False

    with mock.patch("apps.accounts.services.log_event", side_effect=RuntimeError("boom")):
        response = client.post(password_url(ana), MANUAL)

    assert response.status_code == 500
    ana.refresh_from_db()
    assert ana.check_password("clave-Ana-123")
    assert not LogEntry.objects.exists()


def test_changing_the_own_password_in_the_console_keeps_the_session(client, ti):
    client.force_login(ti)

    client.post(password_url(ti), MANUAL)

    assert client.get("/admin/").status_code == 200
    [event] = reset_events()
    assert (event.user, event.entity_id) == (ti, str(ti.pk))


def test_the_actor_is_not_kept_on_the_shared_admin(client, ti, ana):
    from django.contrib import admin

    model_admin = admin.site.get_model_admin(User)
    before = dict(vars(model_admin))
    client.force_login(ti)

    client.post(password_url(ana), MANUAL)

    assert vars(model_admin) == before


@pytest.mark.parametrize("lost", ["role", "active"])
@pytest.mark.parametrize("operation", ["reset", "set"])
def test_password_services_reject_an_actor_without_it_role_or_inactive(ti, ana, operation, lost):
    if lost == "role":
        set_user_roles(User.objects.get(pk=ti.pk), [])
    else:
        User.objects.filter(pk=ti.pk).update(is_active=False)

    with pytest.raises(PermissionDenied):
        if operation == "reset":
            services.reset_password(ti, ana)
        else:
            services.set_password(ti, ana, NEW)

    assert User.objects.get(pk=ana.pk).check_password("clave-Ana-123")
    assert not AuditLog.objects.exists()


def test_an_error_report_does_not_show_the_written_password(client, ti, ana):
    password = "clave-Nueva-456-xyz"
    client.force_login(ti)
    client.raise_request_exception = False

    with mock.patch("apps.accounts.services.log_event", side_effect=RuntimeError("fallo")):
        response = client.post(
            password_url(ana),
            {"password1": password, "password2": password, "usable_password": "true"},
        )

    assert response.status_code == 500
    # El reporte que Django arma fuera de desarrollo, con las variables de cada función.
    html = ExceptionReporter(response.wsgi_request, *response.exc_info).get_traceback_html()
    assert "RuntimeError" in html and "set_password" in html
    assert password not in html
