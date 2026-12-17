"""T210: cambio voluntario de contraseña (FR-012–FR-014)."""

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

pytestmark = pytest.mark.django_db
OLD = "clave-Vieja-123"
NEW = "clave-Nueva-456-xyz"


@pytest.fixture
def ana():
    return get_user_model().objects.create_user("ana@empresa.com", OLD)


@pytest.fixture
def logged(client, ana):
    client.force_login(ana)
    return client


def url():
    return reverse("accounts:password_change")


def post(client, old=OLD, new1=NEW, new2=NEW):
    return client.post(
        url(), {"old_password": old, "new_password1": new1, "new_password2": new2}, follow=True
    )


def test_requires_login(client):
    response = client.get(url())
    assert response.status_code == 302 and "/cuenta/login/" in response["Location"]


def test_form_has_data_ui_markers(logged):
    html = logged.get(url()).content.decode()
    assert 'data-ui="password-change-form"' in html
    assert 'data-ui="password-change-submit"' in html


def test_valid_change_keeps_session_and_shows_confirmation(logged, ana):
    response = post(logged)
    ana.refresh_from_db()
    assert ana.check_password(NEW) and not ana.check_password(OLD)
    assert response.redirect_chain and response.status_code == 200
    assert "Su contraseña se cambió correctamente" in response.content.decode()
    assert logged.get("/").status_code == 200  # la sesión sigue abierta


def test_other_sessions_are_invalidated(logged, ana):
    other = Client()
    other.force_login(ana)
    post(logged)
    assert other.get("/").status_code == 302


@pytest.mark.parametrize(
    "kwargs",
    [
        {"old": "incorrecta"},
        {"new2": "otra-distinta-789"},
        {"new1": "123", "new2": "123"},
    ],
    ids=["actual-incorrecta", "no-coinciden", "no-cumple-reglas"],
)
def test_invalid_input_shows_errors_and_keeps_password(logged, ana, kwargs):
    response = post(logged, **kwargs)
    ana.refresh_from_db()
    assert response.status_code == 200
    assert ana.check_password(OLD)
    assert (
        "errorlist" in response.content.decode() or "invalid-feedback" in response.content.decode()
    )
    assert "Su contraseña se cambió correctamente" not in response.content.decode()


def test_new_account_is_never_forced_to_change_password(client, ana):
    assert (
        client.post("/cuenta/login/", {"username": "ana@empresa.com", "password": OLD}).status_code
        == 302
    )
    assert client.get("/").status_code == 200


def test_reset_password_message_never_shown_to_next_user(ana):
    ti = get_user_model().objects.create_superuser("ti@empresa.com", "clave-TI-999-abc")
    c = Client()
    c.force_login(ti)
    c.post(
        "/admin/accounts/user/",
        {"action": "reset_password", "_selected_action": [ti.pk]},
        follow=True,
    )
    r = c.post("/cuenta/login/", {"username": "ana@empresa.com", "password": OLD}, follow=True)
    assert "Nueva contraseña de" not in r.content.decode().split('data-ui="user-block"')[-1]


def test_submitted_passwords_not_echoed(logged):
    html = post(logged, old="secreto-equivocado-XYZ").content.decode()
    assert "secreto-equivocado-XYZ" not in html and NEW not in html


def test_confirmation_shown_once(logged):
    post(logged)
    assert "Su contraseña se cambió correctamente" not in logged.get("/").content.decode()
