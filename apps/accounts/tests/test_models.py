"""Tests de User y UserManager (FR-009, FR-010, FR-011; spec 003 FR-014)."""

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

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
