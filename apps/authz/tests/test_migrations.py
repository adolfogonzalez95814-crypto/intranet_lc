"""Roles de las cuentas que ya existían (spec 004, US3; FR-018, SC-003; research R7)."""

import datetime

import pytest
from django.contrib.auth import authenticate
from django.contrib.auth.hashers import make_password
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db(transaction=True)

EMPTY = [("authz", "0001_initial"), ("audit", "0001_initial")]
BEFORE = [("authz", "0002_initial_roles"), ("audit", "0001_initial")]
AFTER = [("authz", "0003_assign_roles"), ("audit", "0001_initial")]

PASSWORD = "clave-Segura-123"
NO_CONSOLE = "Sin acceso a la consola:"

# usuario: (activa, personal, superusuario)
ACCOUNTS = {
    "ti": (True, True, True),
    "baja": (False, True, True),
    "luis": (True, True, False),
    "ana": (True, False, True),
    "eva": (True, False, False),
    "raul": (False, False, False),
}


def _migrate(targets):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(targets)
    return MigrationExecutor(connection).loader.project_state(targets).apps


@pytest.fixture
def before():
    """Estado previo a la migración, con los roles recién cargados.

    Se baja hasta antes de `0002` porque un test anterior con `transaction=True` pudo vaciar la BD.
    Al terminar vuelve a la última migración.
    """
    _migrate(EMPTY)
    yield _migrate(BEFORE)
    _migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())


def _create(apps, username, active=True, staff=False, superuser=False):
    return apps.get_model("accounts", "User").objects.create(
        username=username,
        password=make_password(PASSWORD),
        is_active=active,
        is_staff=staff,
        is_superuser=superuser,
    )


def _link(apps, user, number):
    apps.get_model("employees", "Employee").objects.create(
        user=user,
        employee_number=number,
        first_name="Persona",
        last_name="Prueba",
        position="Analista",
        email=f"{number}@lopezcastro.com",
        phone="5551234567",
        birth_date=datetime.date(1990, 5, 17),
        hire_date=datetime.date(2020, 1, 6),
    )


def _populate(apps):
    users = {name: _create(apps, name, *flags) for name, flags in ACCOUNTS.items()}
    _link(apps, users["ti"], "E-0001")
    _link(apps, users["luis"], "E-0002")
    audit = apps.get_model("audit", "AuditLog")
    audit.objects.create(user_id=users["ti"].pk, action="users.create", entity="user")
    audit.objects.create(user_id=users["luis"].pk, action="users.update", entity="user")


def _kept(apps):
    """Lo que la migración no puede cambiar."""

    def rows(app, model, *fields):
        return list(apps.get_model(app, model).objects.order_by("pk").values(*fields))

    return {
        "users": rows("accounts", "User", "id", "username", "password", "is_active"),
        "links": rows("employees", "Employee", "id", "user_id"),
        "audit": rows("audit", "AuditLog"),
    }


def _flags(apps):
    users = apps.get_model("accounts", "User").objects
    return {u.username: (u.is_staff, u.is_superuser) for u in users.all()}


def _roles(apps):
    """Usuario → claves de sus roles de sistema, ordenadas."""
    result = {}
    assignments = apps.get_model("authz", "UserRole").objects
    for username, key in assignments.values_list("user__username", "role__system_key"):
        result.setdefault(username, []).append(key)
    return {username: sorted(keys) for username, keys in result.items()}


def test_forward_backward_and_forward_again(before, capsys):
    _populate(before)
    kept = _kept(before)
    assert len(kept["users"]) == 6 and len(kept["audit"]) == 2
    expected_roles = {name: ["base"] for name in ACCOUNTS} | {"ti": ["base", "it"]}
    expected_flags = {name: (False, False) for name in ACCOUNTS} | {"ti": (True, True)}
    capsys.readouterr()

    after = _migrate(AFTER)

    assert capsys.readouterr().out.splitlines() == [f"{NO_CONSOLE} ana, baja, luis"]
    assert _roles(after) == expected_roles
    assert _flags(after) == expected_flags
    assert _kept(after) == kept
    for username, (active, *_) in ACCOUNTS.items():
        assert (authenticate(username=username, password=PASSWORD) is not None) is active

    back = _migrate(BEFORE)

    assert _roles(back) == {}
    assert _flags(back) == expected_flags  # las marcas retiradas no se recuperan
    assert _kept(back) == kept
    capsys.readouterr()

    again = _migrate(AFTER)

    assert capsys.readouterr().out == ""
    assert _roles(again) == expected_roles
    assert _flags(again) == expected_flags
    assert _kept(again) == kept


def test_warns_when_no_account_qualifies_for_it(before, capsys):
    """Ni una cuenta de TI inactiva ni una con una sola marca cuentan."""
    _create(before, "baja", active=False, staff=True, superuser=True)
    _create(before, "luis", staff=True)
    capsys.readouterr()

    after = _migrate(AFTER)

    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == f"{NO_CONSOLE} baja, luis"
    assert len(lines) == 2 and "createsuperuser" in lines[1]
    assert _roles(after) == {"baja": ["base"], "luis": ["base"]}


def test_empty_database_prints_nothing(before, capsys):
    capsys.readouterr()

    after = _migrate(AFTER)

    assert capsys.readouterr().out == ""
    assert _roles(after) == {}


def test_keeps_roles_already_assigned_and_covers_many_accounts(before):
    """Una BD de desarrollo puede traer cuentas creadas en la consola antes de migrar."""
    users = before.get_model("accounts", "User")
    users.objects.bulk_create(users(username=f"u{n:04}", password="x") for n in range(1500))
    role = before.get_model("authz", "Role").objects.get(system_key="base")
    before.get_model("authz", "UserRole").objects.create(user=users.objects.first(), role=role)

    after = _migrate(AFTER)

    assignments = after.get_model("authz", "UserRole").objects
    assert assignments.count() == 1500
    assert assignments.filter(role__system_key="base").values("user").distinct().count() == 1500
