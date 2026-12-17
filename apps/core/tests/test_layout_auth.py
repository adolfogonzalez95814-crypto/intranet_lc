"""Layout con sesión: nombre de la persona y cierre de sesión por POST (FR-007, FR-008)."""

import re

import pytest
from django.contrib.auth import SESSION_KEY, get_user_model
from django.urls import reverse

pytestmark = pytest.mark.django_db


def home_html(client, **user_fields):
    user = get_user_model().objects.create_user(
        "ana.lopez@empresa.com", "clave-Segura-123", **user_fields
    )
    client.force_login(user)
    return client.get(reverse("core:home")).content.decode()


def user_name(html):
    return re.search(r'data-ui="user-name"[^>]*>([^<]*)<', html).group(1).strip()


def test_sidebar_shows_first_and_last_name(client):
    html = home_html(client, first_name="Ana", last_name="López Castro")

    assert user_name(html) == "Ana López Castro"
    assert "Nombre Apellido" not in html


def test_sidebar_falls_back_to_the_email_without_names(client):
    html = home_html(client)

    assert user_name(html) == "ana.lopez@empresa.com"


def test_role_and_modules_stay_placeholders(client):
    html = home_html(client)

    assert "Rol del usuario" in html
    assert "Empleados/Usuarios" in html


def test_logout_is_a_post_form_with_csrf_token(client):
    html = home_html(client)

    form = re.search(r"<form[^>]*>.*?</form>", html, re.S)
    assert form is not None
    tag = re.match(r"<form[^>]*>", form.group(0)).group(0)
    assert 'method="post"' in tag.lower()
    assert f'action="{reverse("accounts:logout")}"' in tag
    assert "csrfmiddlewaretoken" in form.group(0)
    assert re.search(r'<button[^>]*type="submit"[^>]*data-ui="logout"', form.group(0))


def test_logout_is_enabled_and_not_a_get_link(client):
    html = home_html(client)

    assert 'aria-disabled="true"' not in html
    assert not re.search(r'<a[^>]*data-ui="logout"', html)


def test_submitting_the_sidebar_form_ends_the_session(client):
    home_html(client)

    response = client.post(reverse("accounts:logout"))

    assert response["Location"] == reverse("accounts:login")
    assert SESSION_KEY not in client.session
