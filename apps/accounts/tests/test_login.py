"""Entrar y salir con usuario o correo (002 US1: FR-001 a FR-006, FR-026, FR-027; 003 US5:
FR-021 a FR-024, FR-035)."""

import datetime
from html.parser import HTMLParser

import pytest
from django.contrib.auth import SESSION_KEY, get_user_model
from django.urls import reverse

from apps.accounts.forms import GENERIC_LOGIN_ERROR, LoginForm
from apps.employees.models import Employee

pytestmark = pytest.mark.django_db

PASSWORD = "clave-Segura-123"
GENERIC_ERROR = "Usuario o contraseña incorrectos"
ANA_EMAIL = "ana.lopez@lopezcastro.com"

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
        "ana.lopez", PASSWORD, first_name="Ana", last_name="López"
    )


def login(client, email, password=PASSWORD, **extra):
    return client.post(
        reverse("accounts:login"), {"username": email, "password": password, **extra}
    )


def test_urls():
    assert reverse("accounts:login") == "/cuenta/login/"
    assert reverse("accounts:logout") == "/cuenta/logout/"


def test_login_page_is_public_and_labels_the_field_as_username_or_email(client):
    """003 US5-1 / FR-021: "Usuario o correo", campo de texto sin formato de correo."""
    response = client.get(reverse("accounts:login"))
    html = response.content.decode()
    page = Page(html)
    [(tag, attrs)] = page.by_ui("email-input")

    assert response.status_code == 200
    assert "Usuario o correo" in html
    assert "Correo electrónico" not in html
    assert tag == "input"
    assert attrs["type"] == "text"
    assert attrs["name"] == "username"
    assert "Iniciar Sesión" in html
    assert "Comuníquese con el <strong>Departamento de Sistemas</strong>" in html


def test_login_texts_mention_username_or_email(client):
    """El subtítulo y el marcador ya no hablan solo del correo."""
    html = client.get(reverse("accounts:login")).content.decode()
    [(_, attrs)] = Page(html).by_ui("email-input")

    assert "Ingrese con su usuario o correo corporativo" in html
    assert "Ingrese con su correo corporativo" not in html
    assert attrs["placeholder"] == "usuario o nombre@lopezcastro.com"


def test_login_field_accepts_the_longest_employee_email(client):
    """FR-022: el límite es el del correo (254), no el del nombre de usuario (150)."""
    [(_, attrs)] = Page(client.get(reverse("accounts:login")).content.decode()).by_ui("email-input")

    assert attrs["maxlength"] == str(Employee._meta.get_field("email").max_length) == "254"


def test_login_username_field_uses_the_person_icon(client):
    html = client.get(reverse("accounts:login")).content.decode()

    assert 'login-field__icon" aria-hidden="true">person</span>' in html
    assert 'login-field__icon" aria-hidden="true">mail</span>' not in html


def test_login_card_brand_shows_logo_box_and_company_name(client):
    html = client.get(reverse("accounts:login")).content.decode()

    assert '<span class="login__brand-logo" aria-hidden="true">' in html
    assert '<span class="login__brand-name">Lopez Castro</span>' in html


def test_login_help_uses_the_mockup_text(client):
    html = client.get(reverse("accounts:login")).content.decode()

    assert "¿Problemas para acceder?" in html
    assert (
        "Comuníquese con el <strong>Departamento de Sistemas</strong> para la recuperación o"
        " restablecimiento de sus credenciales de acceso institucional."
    ) in html


def test_login_page_has_no_remember_me_nor_forgot_password(client):
    html = client.get(reverse("accounts:login")).content.decode().lower()

    assert "recordarme" not in html
    assert "olvidé" not in html


def test_login_footer_has_no_copyright_legend(client):
    html = client.get(reverse("accounts:login")).content.decode()

    assert 'data-ui="login-footer"' in html
    assert "©" not in html
    assert "Intranet corporativa" not in html


def test_login_page_marks_every_key_element_with_data_ui(client):
    page = Page(client.get(reverse("accounts:login")).content.decode())

    missing = {name for name in DATA_UI if not page.by_ui(name)}
    assert missing == set()


def test_login_page_does_not_use_the_sidebar_layout(client):
    page = Page(client.get(reverse("accounts:login")).content.decode())

    assert not page.by_ui("sidebar")
    assert not page.by_ui("nav")


def test_valid_credentials_enter_the_home(client, user):
    response = login(client, "ana.lopez")

    assert response.status_code == 302
    assert response["Location"] == reverse("core:home")
    assert client.session[SESSION_KEY] == str(user.pk)


def test_generic_message_constant_is_the_new_text():
    assert GENERIC_LOGIN_ERROR == GENERIC_ERROR


@pytest.mark.parametrize("typed", ["  Ana.Lopez ", "ANA.LOPEZ"])
def test_username_is_normalized_before_checking_credentials(client, user, typed):
    response = login(client, typed)

    assert response.status_code == 302
    assert client.session[SESSION_KEY] == str(user.pk)


@pytest.mark.parametrize(
    ("email", "password", "active"),
    [
        ("nadie", PASSWORD, True),
        ("ana.lopez", "otra-clave-123", True),
        ("ana.lopez", PASSWORD, False),
    ],
    ids=["unknown-user", "wrong-password", "inactive-account"],
)
def test_invalid_credentials_show_the_same_generic_message(client, user, email, password, active):
    user.is_active = active
    user.save(update_fields=["is_active"])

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
    response = login(client, "ana.lopez", "")

    assert "password" in response.context["form"].errors
    assert GENERIC_ERROR not in response.content.decode()
    assert SESSION_KEY not in client.session


def test_empty_username_is_rejected_before_checking_credentials(client, user):
    response = login(client, "")

    assert "username" in response.context["form"].errors
    assert GENERIC_ERROR not in response.content.decode()
    assert SESSION_KEY not in client.session


def test_logged_in_person_opening_login_goes_to_the_home(client, user):
    client.force_login(user)

    response = client.get(reverse("accounts:login"))

    assert response.status_code == 302
    assert response["Location"] == reverse("core:home")


def test_internal_next_is_honored_after_login(client, user):
    response = login(client, "ana.lopez", next="/admin/")

    assert response["Location"] == "/admin/"


@pytest.mark.parametrize(
    "target", ["https://evil.example/", "//evil.example/", "javascript:alert(1)"]
)
def test_external_next_is_ignored_after_login(client, user, target):
    response = login(client, "ana.lopez", next=target)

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


# --- spec 003: usuario o correo del empleado vinculado (US5, US4-1/2/4/5) ---------------------


def make_employee(email=ANA_EMAIL, number="E-0001", user=None):
    return Employee.objects.create(
        user=user,
        employee_number=number,
        first_name="Ana",
        last_name="López",
        position="Analista",
        email=email,
        phone="5551234567",
        birth_date=datetime.date(1990, 5, 17),
        hire_date=datetime.date(2020, 1, 6),
    )


@pytest.fixture
def alopez():
    return get_user_model().objects.create_user("alopez", PASSWORD)


@pytest.fixture
def ana(alopez):
    return make_employee(user=alopez)


@pytest.mark.parametrize(
    "typed", ["alopez", "ALopez", " alopez ", ANA_EMAIL, " Ana.Lopez@LopezCastro.com "]
)
def test_linked_person_enters_with_username_or_employee_email(client, ana, alopez, typed):
    """003 US4-2 / US5 / SC-005."""
    response = login(client, typed)

    assert response.status_code == 302
    assert response["Location"] == reverse("core:home")
    assert client.session[SESSION_KEY] == str(alopez.pk)


def test_new_employee_email_enters_and_old_one_does_not(client, ana, alopez):
    """003 US4-4 / FR-015."""
    ana.email = "ana.lopez.c@lopezcastro.com"
    ana.save()

    rejected = login(client, ANA_EMAIL)
    assert rejected.status_code == 200
    assert GENERIC_ERROR in rejected.content.decode()
    assert SESSION_KEY not in client.session

    accepted = login(client, "ana.lopez.c@lopezcastro.com")
    assert accepted.status_code == 302
    assert client.session[SESSION_KEY] == str(alopez.pk)


def test_account_without_employee_enters_only_with_username(client):
    """003 US4-5."""
    soporte = get_user_model().objects.create_user(
        "soporte", PASSWORD, legacy_email="soporte@lopezcastro.com"
    )

    rejected = login(client, "soporte@lopezcastro.com")
    assert GENERIC_ERROR in rejected.content.decode()
    assert SESSION_KEY not in client.session

    assert login(client, "soporte").status_code == 302
    assert client.session[SESSION_KEY] == str(soporte.pk)


def failure_cases(alopez):
    """Cada tipo de fallo de credenciales de FR-023 (más correo anterior y usuario anterior)."""
    make_employee()  # Ana sin usuario
    alopez.legacy_email = "alopez.anterior@lopezcastro.com"
    alopez.username = "alopez2"
    alopez.save()
    luis = make_employee(email="luis.perez@lopezcastro.com", number="E-0002")
    inactive = get_user_model().objects.create_user("inactivo", PASSWORD, is_active=False)
    luis.user = inactive
    luis.save()
    return {
        "unknown-user": ("nadie", PASSWORD),
        "unknown-email": ("nadie@lopezcastro.com", PASSWORD),
        "employee-without-user": (ANA_EMAIL, PASSWORD),
        "wrong-password": ("alopez2", "otra-clave-123"),
        "legacy-email": ("alopez.anterior@lopezcastro.com", PASSWORD),
        "old-username": ("alopez", PASSWORD),
        "inactive-by-username": ("inactivo", PASSWORD),
        "inactive-by-email": ("luis.perez@lopezcastro.com", PASSWORD),
        "malformed-email": ("ana@", PASSWORD),
    }


def test_every_credential_failure_gives_the_same_answer(client, alopez):
    """003 US5-2 / FR-023: mismo estado, mismo mensaje y mismos errores en todos los casos."""
    answers = {}
    for case, (typed, password) in failure_cases(alopez).items():
        response = login(client, typed, password)
        form = response.context["form"]
        alert = Page(response.content.decode())
        answers[case] = (
            response.status_code,
            form.non_field_errors(),
            {name: errors for name, errors in form.errors.items() if name != "__all__"},
            response.content.decode().count(GENERIC_ERROR),
            len(alert.elements),
            SESSION_KEY in client.session,
        )

    expected = (200, [GENERIC_ERROR], {}, 1, answers["unknown-user"][4], False)
    assert answers == dict.fromkeys(answers, expected)


def test_malformed_email_is_not_a_field_error(client, user):
    """003 FR-035: el caso "correo mal formado" de la 002 deja de aplicar."""
    form = LoginForm(data={"username": "no es @ correo", "password": PASSWORD})

    assert not form.is_valid()
    assert "username" not in form.errors
    assert form.non_field_errors() == [GENERIC_ERROR]


def test_person_who_entered_with_email_can_change_password_and_logout(client, ana, alopez):
    """003 US5-4 / FR-024: el resto del acceso de la 002 no cambia."""
    assert login(client, ANA_EMAIL).status_code == 302

    response = client.post(
        reverse("accounts:password_change"),
        {
            "old_password": PASSWORD,
            "new_password1": "clave-Nueva-456-xyz",
            "new_password2": "clave-Nueva-456-xyz",
        },
    )
    assert response.status_code == 302
    assert client.session[SESSION_KEY] == str(alopez.pk)

    client.post(reverse("accounts:logout"))
    assert SESSION_KEY not in client.session
    assert login(client, ANA_EMAIL, "clave-Nueva-456-xyz").status_code == 302


@pytest.mark.parametrize("typed", ["ALopez", " Ana.Lopez@LopezCastro.com "])
def test_admin_login_accepts_username_or_employee_email(client, ana, alopez, typed):
    """003 FR-024: la pantalla nativa de /admin usa el mismo backend."""
    alopez.is_staff = True
    alopez.save(update_fields=["is_staff"])

    response = client.post(
        "/admin/login/", {"username": typed, "password": PASSWORD, "next": "/admin/"}
    )

    assert response.status_code == 302
    assert response["Location"] == "/admin/"
    assert client.session[SESSION_KEY] == str(alopez.pk)


def test_admin_login_rejects_email_of_employee_without_user(client, alopez):
    alopez.is_staff = True
    alopez.save(update_fields=["is_staff"])
    make_employee()

    response = client.post("/admin/login/", {"username": ANA_EMAIL, "password": PASSWORD})

    assert response.status_code == 200
    assert SESSION_KEY not in client.session
