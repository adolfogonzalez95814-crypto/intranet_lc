"""Tests de User y UserManager (FR-009, FR-010, FR-011)."""

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

User = get_user_model()
pytestmark = pytest.mark.django_db


def test_email_is_normalized_on_create_user():
    user = User.objects.create_user("  Ana@Empresa.COM ", "clave-Segura-123")
    user.refresh_from_db()
    assert user.email == "ana@empresa.com"


def test_email_is_normalized_on_save():
    user = User(email=" Luis@Empresa.com ")
    user.set_password("clave-Segura-123")
    user.save()
    assert User.objects.get().email == "luis@empresa.com"


def test_email_unique_after_normalizing():
    User.objects.create_user("ana@empresa.com", "clave-Segura-123")
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user("ANA@Empresa.com ", "clave-Segura-123")
    assert User.objects.count() == 1


def test_full_clean_rejects_duplicate_with_spanish_message():
    User.objects.create_user("ana@empresa.com", "clave-Segura-123")
    dup = User(email="ana@empresa.com")
    with pytest.raises(ValidationError) as exc:
        dup.full_clean(exclude=["password"])
    assert "Ya existe" in str(exc.value)


@pytest.mark.parametrize("bad", ["", "no-es-correo", "a@"])
def test_full_clean_rejects_empty_or_malformed(bad):
    with pytest.raises(ValidationError) as exc:
        User(email=bad).full_clean(exclude=["password"])
    assert "email" in exc.value.message_dict
    assert User.objects.count() == 0


def test_create_user_rejects_empty_email():
    with pytest.raises(ValueError):
        User.objects.create_user("", "clave-Segura-123")
    assert User.objects.count() == 0


def test_create_superuser_sets_flags():
    user = User.objects.create_superuser("ti@empresa.com", "clave-Segura-123")
    assert user.is_staff is True
    assert user.is_superuser is True
    assert user.check_password("clave-Segura-123")


def test_create_user_is_not_staff():
    user = User.objects.create_user("x@empresa.com", "clave-Segura-123")
    assert not user.is_staff
    assert not user.is_superuser


def test_model_shape():
    assert User.USERNAME_FIELD == "email"
    assert User.REQUIRED_FIELDS == []
    assert User._meta.db_table == "users"
    assert not hasattr(User, "username") or User.username is None
    assert "username" not in [f.name for f in User._meta.get_fields()]
