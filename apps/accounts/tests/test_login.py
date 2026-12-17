"""Entrar y salir con el correo corporativo (US1: FR-001 a FR-006, FR-026, FR-027)."""

from html.parser import HTMLParser

import pytest
from django.contrib.auth import SESSION_KEY, get_user_model
from django.urls import reverse

pytestmark = pytest.mark.django_db

PASSWORD = "clave-Segura-123"
GENERIC_ERROR = "Correo o contraseña incorrectos"

DATA_UI = {
    "login-page", "topbar", "logo", "company", "welcome", "welcome-eyebrow", "welcome-title",
    "login-card", "card-brand", "login-title", "login-subtitle", "login-form", "email-label",
    "email-input", "password-label", "password-input", "password-toggle", "login-submit",
    "login-help", "login-footer",
}  # fmt: skip


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.elements = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    def by_ui(self, name):
        return [(t, a) for t, a in self.elements if a.get("data-ui") == name]


@pytest.fixture
def user():
    return get_user_model().objects.create_user(
        "ana.lopez@empresa.com", PASSWORD, first_name="Ana", last_name="López"
    )


def login(client, email, password=PASSWORD, **extra):
    return client.post(
        reverse("accounts:login"), {"username": email, "password": password, **extra}
    )


def test_urls():
    assert reverse("accounts:login") == "/cuenta/login/"
    assert reverse("accounts:logout") == "/cuenta/logout/"


def test_login_page_is_public_and_labels_the_field_as_email(client):
    response = client.get(reverse("accounts:login"))
    html = response.content.decode()

    assert response.status_code == 200
    assert "Correo electrónico" in html
    assert "Iniciar Sesión" in html
    assert "Comuníquese con el Departamento de Sistemas" in html


def test_login_page_has_no_remember_me_nor_forgot_password(client):
    html = client.get(reverse("accounts:login")).content.decode().lower()

    assert "recordarme" not in html
    assert "olvidé" not in html


def test_login_page_marks_every_key_element_with_data_ui(client):
    page = Page(client.get(reverse("accounts:login")).content.decode())

    missing = {name for name in DATA_UI if not page.by_ui(name)}
    assert missing == set()


def test_login_page_does_not_use_the_sidebar_layout(client):
    page = Page(client.get(reverse("accounts:login")).content.decode())

    assert not page.by_ui("sidebar")
    assert not page.by_ui("nav")


def test_valid_credentials_enter_the_home(client, user):
    response = login(client, "ana.lopez@empresa.com")

    assert response.status_code == 302
    assert response["Location"] == reverse("core:home")
    assert client.session[SESSION_KEY] == str(user.pk)


@pytest.mark.parametrize("typed", ["  Ana.Lopez@Empresa.com ", "ANA.LOPEZ@EMPRESA.COM"])
def test_email_is_normalized_before_checking_credentials(client, user, typed):
    response = login(client, typed)

    assert response.status_code == 302
    assert client.session[SESSION_KEY] == str(user.pk)


@pytest.mark.parametrize(
    ("email", "password", "active"),
    [
        ("nadie@empresa.com", PASSWORD, True),
        ("ana.lopez@empresa.com", "otra-clave-123", True),
        ("ana.lopez@empresa.com", PASSWORD, False),
    ],
    ids=["unknown-email", "wrong-password", "inactive-account"],
)
def test_invalid_credentials_show_the_same_generic_message(client, user, email, password, active):
    user.is_active = active
    user.save()

    response = login(client, email, password)

    assert response.status_code == 200
    assert GENERIC_ERROR in response.content.decode()
    assert SESSION_KEY not in client.session


@pytest.mark.parametrize(
    "data", [{"username": "", "password": ""}, {"username": "", "password": PASSWORD}]
)
def test_empty_fields_show_required_errors_without_credential_message(client, user, data):
    response = client.post(reverse("accounts:login"), data)
    form = response.context["form"]

    assert response.status_code == 200
    assert "username" in form.errors
    assert GENERIC_ERROR not in response.content.decode()
    assert SESSION_KEY not in client.session


def test_empty_password_shows_required_error_without_credential_message(client, user):
    response = login(client, "ana.lopez@empresa.com", "")

    assert "password" in response.context["form"].errors
    assert GENERIC_ERROR not in response.content.decode()
    assert SESSION_KEY not in client.session


def test_malformed_email_is_rejected_before_checking_credentials(client, user):
    response = login(client, "no-es-un-correo")

    assert "username" in response.context["form"].errors
    assert GENERIC_ERROR not in response.content.decode()
    assert SESSION_KEY not in client.session


def test_logged_in_person_opening_login_goes_to_the_home(client, user):
    client.force_login(user)

    response = client.get(reverse("accounts:login"))

    assert response.status_code == 302
    assert response["Location"] == reverse("core:home")


def test_internal_next_is_honored_after_login(client, user):
    response = login(client, "ana.lopez@empresa.com", next="/admin/")

    assert response["Location"] == "/admin/"


@pytest.mark.parametrize(
    "target", ["https://evil.example/", "//evil.example/", "javascript:alert(1)"]
)
def test_external_next_is_ignored_after_login(client, user, target):
    response = login(client, "ana.lopez@empresa.com", next=target)

    assert response["Location"] == reverse("core:home")


def test_anonymous_request_is_sent_to_login_keeping_the_destination(client):
    response = client.get("/")

    assert response.status_code == 302
    assert response["Location"] == f"{reverse('accounts:login')}?next=/"


def test_logout_by_post_ends_the_session_and_shows_login(client, user):
    client.force_login(user)

    response = client.post(reverse("accounts:logout"))

    assert response.status_code == 302
    assert response["Location"] == reverse("accounts:login")
    assert SESSION_KEY not in client.session


def test_logout_by_get_does_not_end_the_session(client, user):
    client.force_login(user)

    response = client.get(reverse("accounts:logout"))

    assert response.status_code == 405
    assert client.session[SESSION_KEY] == str(user.pk)


def test_login_page_carries_next_into_the_form(client):
    response = client.get(reverse("accounts:login"), {"next": "/admin/"})

    assert 'name="next" value="/admin/"' in response.content.decode()
