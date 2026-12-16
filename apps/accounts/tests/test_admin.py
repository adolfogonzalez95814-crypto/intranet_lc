import re

import pytest
from django.contrib.auth import get_user_model

pytestmark = pytest.mark.django_db


@pytest.fixture
def ti_client(client):
    user = get_user_model().objects.create_superuser("ti@empresa.com", "clave-Segura-123")
    client.force_login(user)
    return client


def test_admin_lists_accounts_by_email(ti_client):
    response = ti_client.get("/admin/accounts/user/")
    assert response.status_code == 200
    assert "ti@empresa.com" in response.content.decode()


def test_admin_add_form_has_email_and_no_username(ti_client):
    response = ti_client.get("/admin/accounts/user/add/")
    html = response.content.decode()
    assert response.status_code == 200
    assert 'name="email"' in html
    assert 'name="username"' not in html
    assert 'name="password1"' not in html
    assert 'name="password2"' not in html


def test_admin_change_form_has_no_username(ti_client):
    user = get_user_model().objects.get()
    html = ti_client.get(f"/admin/accounts/user/{user.pk}/change/").content.decode()
    assert 'name="email"' in html
    assert 'name="username"' not in html


# --- T208: alta sin contraseña (FR-015–FR-017, FR-020) ---

ADD_URL = "/admin/accounts/user/add/"
User = get_user_model()


def _add(client, **data):
    payload = {"email": "nueva@empresa.com", "first_name": "", "last_name": ""}
    payload.update(data)
    return client.post(ADD_URL, payload, follow=True)


def _shown_password(response):
    messages = [str(m) for m in response.context["messages"]]
    found = [m for m in messages if "contraseña" in m.lower()]
    assert len(found) == 1
    return found[0], re.search(r"(?<![A-Za-z0-9])([A-Za-z0-9]{12})(?![A-Za-z0-9])", found[0]).group(
        1
    )


def test_add_form_asks_only_email_and_names(ti_client):
    html = ti_client.get(ADD_URL).content.decode()
    for name in ("email", "first_name", "last_name"):
        assert f'name="{name}"' in html
    assert "password" not in html.lower().split("<form", 1)[1].split("</form>", 1)[0].replace(
        "csrfmiddlewaretoken", ""
    )


def test_add_creates_account_with_generated_password_shown_once(ti_client):
    response = _add(ti_client, first_name="Ana", last_name="Pérez")
    user = User.objects.get(email="nueva@empresa.com")
    message, password = _shown_password(response)
    assert user.check_password(password)
    assert user.password != password and password not in user.password
    # una sola vez: al recargar el listado ya no aparece
    again = ti_client.get("/admin/accounts/user/")
    assert password not in again.content.decode()


def test_add_account_is_not_staff_and_cannot_enter_console(ti_client, client):
    response = _add(ti_client)
    _, password = _shown_password(response)
    user = User.objects.get(email="nueva@empresa.com")
    assert not user.is_staff and not user.is_superuser
    client.logout()
    assert client.login(username="nueva@empresa.com", password=password)
    assert client.get("/admin/").status_code == 302


def test_add_rejects_duplicate_email_ignoring_case(ti_client):
    response = _add(ti_client, email="TI@Empresa.com")
    assert response.status_code == 200
    assert "ya existe" in response.content.decode().lower()
    assert User.objects.count() == 1


def test_password_is_not_in_log_entry(ti_client):
    from django.contrib.admin.models import LogEntry

    response = _add(ti_client)
    _, password = _shown_password(response)
    for entry in LogEntry.objects.all():
        assert password not in entry.change_message
        assert password not in entry.object_repr
