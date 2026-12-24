"""Entrar con usuario o correo del empleado vinculado (spec 003 US4, US5; FR-015, FR-021–FR-023;
SC-005; research R3, R4)."""

import datetime
from unittest import mock

import pytest
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.hashers import make_password

from apps.accounts.backends import UsernameOrEmailBackend
from apps.accounts.selectors import user_for_login
from apps.employees.models import Employee

User = get_user_model()
pytestmark = pytest.mark.django_db

PASSWORD = "clave-Segura-123"
ANA_EMAIL = "ana.lopez@lopezcastro.com"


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
    return User.objects.create_user("alopez", PASSWORD)


@pytest.fixture
def ana(alopez):
    """Ana con el usuario `alopez` (vínculo hecho por ORM, US4-2)."""
    return make_employee(user=alopez)


def login(identifier, password=PASSWORD):
    return authenticate(None, username=identifier, password=password)


def test_backend_is_the_only_authentication_backend():
    assert settings.AUTHENTICATION_BACKENDS == ["apps.accounts.backends.UsernameOrEmailBackend"]


# --- selector -------------------------------------------------------------------------------


@pytest.mark.parametrize("typed", ["alopez", "ALopez", "  alopez "])
def test_user_for_login_finds_by_username(alopez, typed):
    assert user_for_login(typed) == alopez


@pytest.mark.parametrize("typed", [ANA_EMAIL, " Ana.Lopez@LopezCastro.com "])
def test_user_for_login_finds_by_linked_employee_email(ana, alopez, typed):
    assert user_for_login(typed) == alopez


@pytest.mark.parametrize("typed", ["", "   ", None, "nadie", "nadie@lopezcastro.com"])
def test_user_for_login_returns_none_without_account(alopez, typed):
    assert user_for_login(typed) is None


def test_user_for_login_ignores_email_of_employee_without_user(alopez):
    make_employee()

    assert user_for_login(ANA_EMAIL) is None


# --- autenticación ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "typed", ["alopez", "ALopez", " alopez ", ANA_EMAIL, " Ana.Lopez@LopezCastro.com "]
)
def test_linked_user_enters_with_username_or_employee_email(ana, alopez, typed):
    """US4-2 y US5: usuario o correo, con cualquier capitalización y espacios."""
    assert login(typed) == alopez


def test_employee_without_user_cannot_enter_with_its_email(alopez):
    """US4-1: tener el mismo correo no vincula nada."""
    make_employee()

    assert login(ANA_EMAIL) is None


def test_changing_the_employee_email_changes_the_accepted_email(ana, alopez):
    """US4-4 / FR-015: entra con el correo nuevo y ya no con el anterior."""
    ana.email = "ana.lopez.c@lopezcastro.com"
    ana.save()

    assert login("ana.lopez.c@lopezcastro.com") == alopez
    assert login(ANA_EMAIL) is None


def test_account_without_employee_only_enters_with_username():
    """US4-5: cuenta técnica sin empleado; ningún correo la abre."""
    soporte = User.objects.create_user("soporte", PASSWORD, legacy_email="soporte@lopezcastro.com")

    assert login("soporte") == soporte
    assert login("soporte@lopezcastro.com") is None


def test_unlinking_the_employee_keeps_username_and_drops_email(ana, alopez):
    ana.user = None
    ana.save()

    assert login("alopez") == alopez
    assert login(ANA_EMAIL) is None


def test_legacy_email_does_not_open_the_account(alopez):
    """FR-026: el correo de la 002 copiado en `legacy_email` no da acceso."""
    alopez.legacy_email = "ana.anterior@lopezcastro.com"
    alopez.save()

    assert login("ana.anterior@lopezcastro.com") is None


def test_old_username_stops_working_after_renaming(ana, alopez):
    """US4-9 / FR-018: entra con el nombre nuevo y ya no con el anterior."""
    alopez.username = "ana.lopez"
    alopez.save()

    assert login("ana.lopez") == alopez
    assert login("alopez") is None
    assert login(ANA_EMAIL) == alopez


def test_relinking_moves_the_email_to_the_new_employee(ana, alopez):
    """US4-7: entra con el correo de Luis y ya no con el de Ana."""
    ana.user = None
    ana.save()
    make_employee(email="luis.perez@lopezcastro.com", number="E-0002", user=alopez)

    assert login("luis.perez@lopezcastro.com") == alopez
    assert login(ANA_EMAIL) is None


@pytest.mark.parametrize("typed", ["alopez", ANA_EMAIL])
def test_wrong_password_is_rejected(ana, typed):
    assert login(typed, "otra-clave-123") is None


@pytest.mark.parametrize("typed", ["alopez", ANA_EMAIL])
def test_inactive_account_is_rejected_even_with_the_right_password(ana, alopez, typed):
    alopez.is_active = False
    alopez.save(update_fields=["is_active"])

    assert login(typed) is None


@pytest.mark.parametrize("credentials", [{}, {"username": "alopez"}, {"password": PASSWORD}])
def test_missing_credentials_are_rejected(alopez, credentials):
    assert authenticate(None, **credentials) is None


def test_username_field_keyword_is_accepted(alopez):
    """Como `ModelBackend`: acepta el nombre del campo `USERNAME_FIELD` como palabra clave."""
    assert UsernameOrEmailBackend().authenticate(None, password=PASSWORD, username="alopez")


@pytest.mark.parametrize(
    "typed", ["nadie", "nadie@lopezcastro.com", ANA_EMAIL, ""], ids=lambda t: t or "empty"
)
def test_hasher_runs_when_no_account_matches(typed):
    """Sin cuenta se calcula igual un hash (mismo tiempo que con cuenta, como `ModelBackend`)."""
    make_employee()  # Ana sin usuario: su correo tampoco tiene cuenta
    with mock.patch("django.contrib.auth.base_user.make_password", wraps=make_password) as hasher:
        assert login(typed, "cualquier-clave-1") is None

    hasher.assert_called_once_with("cualquier-clave-1")


def test_hasher_checks_the_password_when_the_account_exists(alopez):
    with mock.patch("django.contrib.auth.base_user.check_password", return_value=False) as check:
        assert login("alopez", "otra-clave-123") is None

    check.assert_called_once()


def test_staff_permissions_still_come_from_model_backend(alopez):
    alopez.is_superuser = True
    alopez.save(update_fields=["is_superuser"])

    assert UsernameOrEmailBackend().has_perm(alopez, "accounts.change_user")


# --- correo de acceso (R3) --------------------------------------------------------------------


def test_login_email_is_the_linked_employee_email(ana, alopez):
    alopez.refresh_from_db()

    assert alopez.login_email == ANA_EMAIL


def test_login_email_is_none_without_employee(alopez):
    assert alopez.login_email is None


def test_login_email_is_none_for_unsaved_user():
    assert User(username="nuevo").login_email is None
