"""Tests de User y UserManager (FR-009, FR-010, FR-011; spec 003 FR-014)."""

from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.employees.models import Employee

User = get_user_model()
pytestmark = pytest.mark.django_db


def test_username_is_normalized_on_create_user():
    user = User.objects.create_user("  Ana.Lopez ", "clave-Segura-123")
    user.refresh_from_db()
    assert user.username == "ana.lopez"


def test_username_is_normalized_on_save():
    user = User(username=" Luis ")
    user.set_password("clave-Segura-123")
    user.save()
    assert User.objects.get().username == "luis"


def test_username_unique_after_normalizing():
    User.objects.create_user("ana", "clave-Segura-123")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user("ANA ", "clave-Segura-123")
    assert User.objects.count() == 1


def test_full_clean_rejects_duplicate_with_spanish_message():
    User.objects.create_user("ana", "clave-Segura-123")
    dup = User(username="Ana")
    with pytest.raises(ValidationError) as exc:
        dup.full_clean(exclude=["password"])
    assert "Ya existe un usuario con ese nombre de usuario." in str(exc.value)


@pytest.mark.parametrize("bad", ["", "con espacio", "ana@empresa.com", "ñandú", "a/b"])
def test_full_clean_rejects_empty_or_invalid_username(bad):
    with pytest.raises(ValidationError) as exc:
        User(username=bad).full_clean(exclude=["password"])
    assert "username" in exc.value.message_dict
    assert User.objects.count() == 0


def test_full_clean_accepts_allowed_characters():
    User(username="ana.lopez_2+x-y").full_clean(exclude=["password"])


def test_create_user_rejects_empty_username():
    with pytest.raises(ValueError):
        User.objects.create_user("", "clave-Segura-123")
    assert User.objects.count() == 0


def test_create_superuser_sets_flags():
    user = User.objects.create_superuser("ti", "clave-Segura-123")
    assert user.is_staff is True
    assert user.is_superuser is True
    assert user.check_password("clave-Segura-123")


def test_create_user_is_not_staff():
    user = User.objects.create_user("x", "clave-Segura-123")
    assert not user.is_staff
    assert not user.is_superuser


def test_model_shape():
    assert User.USERNAME_FIELD == "username"
    assert User.REQUIRED_FIELDS == []
    assert User._meta.db_table == "users"
    names = [f.name for f in User._meta.get_fields()]
    assert "email" not in names
    assert "legacy_email" in names


@pytest.mark.parametrize("flag", ["is_staff", "is_superuser"])
def test_create_superuser_refuses_to_run_without_a_console_flag(flag):
    """El rol TI trae las dos marcas: pedir una cuenta sin alguna es un error, no se ignora."""
    with pytest.raises(ValueError, match=flag):
        User.objects.create_superuser("ana", "Clave-Segura-123", **{flag: False})
    assert not User.objects.exists()


# --- T418: un guardado completo no escribe estado ni marcas (004 FR-022, research R2) ---

ACCESS = ("is_active", "is_staff", "is_superuser")


def access_of(user):
    return User.objects.values_list(*ACCESS).get(pk=user.pk)


def test_full_save_of_an_existing_account_does_not_write_state_or_flags():
    """El objeto se cargó antes de que otra persona retirara el acceso."""
    pk = User.objects.create_superuser("x", "clave-Segura-123").pk
    user = User.objects.get(pk=pk)
    User.objects.filter(pk=pk).update(is_active=False, is_staff=False, is_superuser=False)
    user.first_name = "Ana"
    user.set_password("otra-Clave-456")

    user.save()

    assert access_of(user) == (False, False, False)
    stored = User.objects.get(pk=user.pk)
    assert stored.first_name == "Ana" and stored.check_password("otra-Clave-456")


@pytest.mark.parametrize("name", ACCESS)
@pytest.mark.parametrize("origin", ["creada", "leida", "refrescada"])
def test_changing_state_or_flags_without_naming_them_is_an_error(name, origin):
    """Bloquear una cuenta desde un script no puede perderse sin aviso."""
    user = User.objects.create_user("x")
    if origin == "leida":
        user = User.objects.get(pk=user.pk)
    elif origin == "refrescada":
        user.refresh_from_db()
    before = access_of(user)
    setattr(user, name, not getattr(user, name))
    user.refresh_from_db(fields=["first_name"])  # releer otro campo no olvida el cambio
    user.first_name = "Ana"

    with pytest.raises(ValueError, match=name):
        user.save()

    assert access_of(user) == before
    assert User.objects.get(pk=user.pk).first_name == ""


def test_full_save_works_after_naming_the_state():
    user = User.objects.create_user("x")
    user.is_active = False
    user.save(update_fields=["is_active"])
    user.first_name = "Ana"

    user.save()

    assert access_of(user) == (False, False, False)


def test_state_and_flags_are_written_when_named():
    user = User.objects.create_user("x")
    user.is_active, user.is_staff, user.is_superuser = False, True, True

    user.save(update_fields=ACCESS)

    assert access_of(user) == (False, True, True)


def test_insert_writes_state_and_flags():
    user = User(username="x", is_active=False, is_staff=True, is_superuser=True)

    user.save()

    assert access_of(user) == (False, True, True)


def test_full_save_leaves_deferred_fields_out(django_assert_num_queries):
    pk = User.objects.create_user("x").pk
    partial = User.objects.only("username").get(pk=pk)
    User.objects.filter(pk=pk).update(first_name="Ana")

    with django_assert_num_queries(1):
        partial.save()

    assert User.objects.get(pk=pk).first_name == "Ana"


# --- T605: nombre de la persona (006 FR-032, data-model) ---


@pytest.mark.parametrize("own", [{}, {"first_name": "Anita", "last_name": "Pérez"}])
def test_display_name_is_the_employee_name_when_linked(own):
    user = User.objects.create_user("alopez", **own)
    Employee.objects.create(
        user=user,
        employee_number="E-0001",
        first_name="Ana",
        last_name="López",
        position="Analista",
        email="ana.lopez@lopezcastro.com",
        phone="555",
        birth_date=date(1990, 5, 17),
        hire_date=date(2020, 1, 6),
    )

    assert User.objects.get(pk=user.pk).display_name == "Ana López"
    # Las listas lo traen con la cuenta: sin consultas aparte.
    assert User.objects.select_related("employee").get(pk=user.pk).display_name == "Ana López"


@pytest.mark.parametrize(
    ("own", "expected"),
    [
        ({"first_name": "Ana", "last_name": "López Castro"}, "Ana López Castro"),
        ({"first_name": "Ana"}, "Ana"),
        ({"last_name": "López"}, "López"),
        ({}, "alopez"),
    ],
)
def test_display_name_without_employee(own, expected):
    user = User.objects.create_user("alopez", **own)

    assert User.objects.get(pk=user.pk).display_name == expected
    assert User.objects.select_related("employee").get(pk=user.pk).display_name == expected
