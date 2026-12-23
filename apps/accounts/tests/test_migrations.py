"""Migración de cuentas de la 002 al nombre de usuario (spec 003, US6, FR-014/FR-033)."""

import datetime
import importlib

import pytest
from django.contrib.auth import authenticate
from django.contrib.auth.hashers import make_password
from django.db import IntegrityError, connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

OLD = [("accounts", "0001_initial"), ("audit", "0001_initial")]
LATEST_ACCOUNTS = [("accounts", "0004_username_required"), ("audit", "0001_initial")]


def _migrate(targets):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(targets)
    return MigrationExecutor(connection).loader.project_state(targets).apps


@pytest.fixture
def old_state():
    """Base de datos en el estado de la 002; al terminar vuelve a la última migración."""
    apps = _migrate(OLD)
    yield apps
    executor = MigrationExecutor(connection)
    _migrate(executor.loader.graph.leaf_nodes())


def _create(apps, email, **extra):
    user_model = apps.get_model("accounts", "User")
    extra.setdefault("password", make_password("clave-Segura-123"))
    return user_model.objects.create(email=email, **extra)


def _forward(apps):
    return _migrate(LATEST_ACCOUNTS)


pytestmark = pytest.mark.django_db(transaction=True)


def test_forward_derives_usernames_and_collisions_get_a_suffix(old_state):
    _create(old_state, "ana.lopez@lopezcastro.com")
    _create(old_state, "Ana.Lopez@otro.com")
    users = _forward(old_state).get_model("accounts", "User")
    names = list(users.objects.order_by("id").values_list("username", flat=True))
    assert names == ["ana.lopez", "ana.lopez2"]


def test_forward_keeps_accounts_flags_passwords_and_audit_untouched(old_state):
    ti = _create(old_state, "ti@lopezcastro.com", is_staff=True, is_superuser=True)
    _create(old_state, "baja@lopezcastro.com", is_active=False)
    audit = old_state.get_model("audit", "AuditLog")
    audit.objects.create(user_id=ti.pk, action="users.reset_password", entity="user")
    before_ids = list(audit.objects.values_list("id", flat=True))

    new_apps = _forward(old_state)
    users = new_apps.get_model("accounts", "User")
    assert users.objects.count() == 2
    ti_after = users.objects.get(username="ti")
    assert ti_after.is_staff and ti_after.is_superuser
    assert users.objects.get(username="baja").is_active is False
    audit_after = new_apps.get_model("audit", "AuditLog")
    assert list(audit_after.objects.values_list("id", flat=True)) == before_ids
    assert audit_after.objects.filter(user_id=ti.pk).count() == 1


def test_existing_account_logs_in_with_username_and_old_password(old_state):
    _create(old_state, "ana.lopez@lopezcastro.com")
    _forward(old_state)
    user = authenticate(username="ana.lopez", password="clave-Segura-123")
    assert user is not None and user.legacy_email == "ana.lopez@lopezcastro.com"


def test_forward_handles_forbidden_chars_and_empty_local_part(old_state):
    _create(old_state, "o'brien+x@a.com")
    _create(old_state, "ñandú@a.com")
    _create(old_state, "José.López@a.com")
    _create(old_state, "@a.com")
    _create(old_state, "!!!@a.com")
    users = _forward(old_state).get_model("accounts", "User")
    names = list(users.objects.order_by("id").values_list("username", flat=True))
    assert names == ["obrien+x", "nandu", "jose.lopez", "usuario", "usuario2"]


def test_backward_restores_emails_and_removes_usernames(old_state):
    _create(old_state, "ana.lopez@lopezcastro.com")
    _create(old_state, "Ana.Lopez@otro.com")
    _forward(old_state)
    restored_apps = _migrate(OLD)
    restored = restored_apps.get_model("accounts", "User")
    emails = list(restored.objects.order_by("id").values_list("email", flat=True))
    assert emails == ["ana.lopez@lopezcastro.com", "ana.lopez@otro.com"]
    assert "username" not in {f.name for f in restored._meta.get_fields()}
    with pytest.raises(IntegrityError):
        _create(restored_apps, "ana.lopez@lopezcastro.com")


def test_username_function_orders_and_trims_to_150():
    module = importlib.import_module("apps.accounts.migrations.0003_username_backfill")
    long_local = "a" * 200
    names = module.build_usernames([long_local, long_local, "ana", "ana"])
    assert names[0] == "a" * 150
    assert names[1] == "a" * 149 + "2"
    assert names[2:] == ["ana", "ana2"]
    assert all(len(name) <= 150 for name in names)


def test_username_function_skips_already_assigned_suffix():
    module = importlib.import_module("apps.accounts.migrations.0003_username_backfill")
    assert module.build_usernames(["ana", "ana2@x.com", "ana"]) == ["ana", "ana2", "ana3"]


def test_backward_works_with_accounts_created_after_migrating(old_state):
    _create(old_state, "ana@lopezcastro.com")
    new_apps = _forward(old_state)
    users = new_apps.get_model("accounts", "User")
    users.objects.create(username="nueva1", password="x")
    users.objects.create(username="nueva2", password="x")
    restored = _migrate(OLD).get_model("accounts", "User")
    emails = set(restored.objects.values_list("email", flat=True))
    assert emails == {
        "ana@lopezcastro.com",
        "nueva1@sin-correo.invalid",
        "nueva2@sin-correo.invalid",
    }


def test_forward_assigns_suffixes_in_signup_order_not_by_id(old_state):
    """FR-025: el sufijo sigue el orden de alta (`date_joined`), aunque el id diga otra cosa."""
    now = timezone.now()
    _create(old_state, "ana@lopezcastro.com", date_joined=now)
    _create(old_state, "ana@otro.com", date_joined=now - datetime.timedelta(days=5))

    users = _forward(old_state).get_model("accounts", "User")

    assert users.objects.get(legacy_email="ana@otro.com").username == "ana"
    assert users.objects.get(legacy_email="ana@lopezcastro.com").username == "ana2"


def test_forward_and_backward_change_nothing_else_in_the_row(old_state):
    """FR-026 y US6-3: clave, nombre, apellidos, marcas y fechas quedan iguales."""
    fields = (
        "id password first_name last_name is_active is_staff is_superuser last_login date_joined"
    ).split()
    _create(old_state, "ana@a.com", first_name="Ana", last_name="López", last_login=timezone.now())
    _create(old_state, "ti@a.com", first_name="Tomás", is_staff=True, is_superuser=True)
    _create(old_state, "baja@a.com", last_name="Pérez", is_active=False)

    def rows(apps):
        return list(apps.get_model("accounts", "User").objects.order_by("id").values(*fields))

    before = rows(old_state)
    assert rows(_forward(old_state)) == before
    assert rows(_migrate(OLD)) == before
