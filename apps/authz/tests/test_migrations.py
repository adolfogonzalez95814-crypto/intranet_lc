"""Roles de las cuentas que ya existían (spec 004, US3; FR-018, SC-003; research R7)."""

import datetime
from importlib import import_module
from unittest.mock import Mock

import pytest
from django.contrib.auth import authenticate
from django.contrib.auth.hashers import make_password
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.models.query import QuerySet

from apps.authz.permissions import PERMISSIONS
from apps.authz.services import sync_catalog

pytestmark = pytest.mark.django_db(transaction=True)

EMPTY = [("authz", "0001_initial"), ("audit", "0001_initial")]
BEFORE = [("authz", "0002_initial_roles"), ("audit", "0001_initial")]
AFTER = [("authz", "0003_assign_roles"), ("audit", "0001_initial")]

DIRECTORY = [("authz", "0004_directory_for_everyone"), ("audit", "0001_initial")]

OLD_DESCRIPTION = "Rol base de todas las cuentas: ve su propio registro y sus documentos"
NEW_DESCRIPTION = "Rol base de todas las cuentas: ve el directorio de empleados"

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


def _assign(apps, username, **role):
    user = apps.get_model("accounts", "User").objects.get(username=username)
    role = apps.get_model("authz", "Role").objects.get(**role)
    apps.get_model("authz", "UserRole").objects.create(user=user, role=role)


def test_forward_backward_and_forward_again(before, capsys):
    _populate(before)
    kept = _kept(before)
    assert len(kept["users"]) == 6 and len(kept["audit"]) == 2
    expected_roles = {name: ["base"] for name in ACCOUNTS} | {"ti": ["base", "it"]}
    expected_flags = {name: (False, False) for name in ACCOUNTS} | {"ti": (True, True)}
    capsys.readouterr()

    after = _migrate(AFTER)

    # Empieza en línea nueva: `migrate` deja abierta la suya ("Applying …").
    assert capsys.readouterr().out == f"\n{NO_CONSOLE} ana, baja, luis\n"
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

    assert capsys.readouterr().out == (
        f"\n{NO_CONSOLE} baja, luis\n"
        "Ninguna cuenta recibió el rol TI: cree una con createsuperuser.\n"
    )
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


@pytest.mark.parametrize("flags", [(True, False, False), (True, True, False), (False, True, True)])
def test_it_role_given_before_is_removed_if_the_account_does_not_qualify(before, flags):
    """TI es solo para las activas con las dos marcas, también si alguien lo asignó antes."""
    _create(before, "ana", *flags)
    _assign(before, "ana", system_key="it")

    after = _migrate(AFTER)

    assert _roles(after) == {"ana": ["base"]}
    assert _flags(after) == {"ana": (False, False)}


def test_a_missing_role_changes_nothing_and_the_migration_can_run_again(before):
    _populate(before)
    flags = _flags(before)
    _assign(before, "eva", name="RH")
    roles = before.get_model("authz", "Role").objects
    roles.filter(system_key="it").update(system_key=None, name="Sistemas")

    with pytest.raises(Exception, match="Role matching query does not exist"):
        _migrate(AFTER)

    assert _flags(before) == flags
    assert before.get_model("authz", "UserRole").objects.count() == 1

    # El rol se reconoce por su clave aunque tenga otro nombre, y RH se conserva.
    roles.filter(name="Sistemas").update(system_key="it")
    after = _migrate(AFTER)

    assigned = set(
        after.get_model("authz", "UserRole").objects.values_list("user__username", "role__name")
    )
    assert assigned == {(name, "Empleado") for name in ACCOUNTS} | {
        ("ti", "Sistemas"),
        ("eva", "RH"),
    }


# --- 0004: el directorio para todos (spec 005; FR-028 a FR-030, SC-009; research R1) ---


@pytest.fixture
def before_directory():
    """Estado previo a la 0004, con los roles recién cargados."""
    _migrate(EMPTY)
    yield _migrate(AFTER)
    _migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())


def _base_grants(apps, code):
    return apps.get_model("authz", "RolePermission").objects.filter(
        role__system_key="base", permission__code=code
    )


def _base(apps):
    """Permisos y alcances del rol base."""
    items = apps.get_model("authz", "RolePermission").objects.filter(role__system_key="base")
    return dict(items.values_list("permission__code", "scope"))


def _description(apps):
    return apps.get_model("authz", "Role").objects.get(system_key="base").description


def _rest(apps):
    """Todo lo que la 0004 no puede tocar: otros roles, el catálogo y la auditoría."""

    def rows(app, model, queryset=None):
        objects = apps.get_model(app, model).objects
        return list((queryset or objects.all()).order_by("pk").values())

    roles = apps.get_model("authz", "Role").objects.all()
    grants = apps.get_model("authz", "RolePermission").objects.all()
    return {
        "roles": rows("authz", "Role", roles.exclude(system_key="base")),
        "grants": rows("authz", "RolePermission", grants.exclude(role__system_key="base")),
        "permissions": rows("authz", "Permission"),
        "audit": rows("audit", "AuditLog"),
    }


def _role_created_by_it(apps):
    """Un rol propio con los mismos valores que tenía el base: no se le puede tocar."""
    role = apps.get_model("authz", "Role").objects.create(name="Auditor")
    permissions = apps.get_model("authz", "Permission").objects
    for code in ("employees.view", "documents.view"):
        apps.get_model("authz", "RolePermission").objects.create(
            role=role, permission=permissions.get(code=code), scope="own"
        )


def _untouched(apps):
    pass


def _view_in_department(apps):
    _base_grants(apps, "employees.view").update(scope="department")


def _documents_for_all(apps):
    _base_grants(apps, "documents.view").update(scope="all")


def _both_removed(apps):
    _base_grants(apps, "employees.view").delete()
    _base_grants(apps, "documents.view").delete()


# (ajuste de TI, rol base después de la 0004, rol base tras la reversa)
CASES = {
    "untouched": (
        _untouched,
        {"employees.view": "all"},
        {"employees.view": "own", "documents.view": "own"},
    ),
    "view-in-department": (
        _view_in_department,
        {"employees.view": "department"},
        {"employees.view": "department", "documents.view": "own"},
    ),
    "documents-for-all": (
        _documents_for_all,
        {"employees.view": "all", "documents.view": "all"},
        {"employees.view": "own", "documents.view": "all"},
    ),
    "both-removed": (_both_removed, {}, {"documents.view": "own"}),
}


@pytest.mark.parametrize(("adjust", "forward", "backward"), CASES.values(), ids=CASES)
def test_only_the_initial_values_of_the_base_role_change(
    before_directory, adjust, forward, backward
):
    apps = before_directory
    _role_created_by_it(apps)
    apps.get_model("audit", "AuditLog").objects.create(action="roles.update", entity="role")
    adjust(apps)
    rest = _rest(apps)
    assert len(rest["audit"]) == 1

    after = _migrate(DIRECTORY)

    assert _base(after) == forward
    assert _description(after) == NEW_DESCRIPTION
    assert _rest(after) == rest

    back = _migrate(AFTER)

    assert _base(back) == backward
    assert _description(back) == OLD_DESCRIPTION
    assert _rest(back) == rest

    again = _migrate(DIRECTORY)

    assert _base(again) == forward
    assert _description(again) == NEW_DESCRIPTION
    assert _rest(again) == rest


def test_a_description_changed_by_hand_is_kept(before_directory):
    roles = before_directory.get_model("authz", "Role").objects
    roles.filter(system_key="base").update(description="Texto de TI")

    for target in (DIRECTORY, AFTER, DIRECTORY):
        assert _description(_migrate(target)) == "Texto de TI"


def test_a_failure_halfway_leaves_the_directory_migration_unapplied(before_directory, monkeypatch):
    """MySQL no deshace cambios de tablas, pero sí estos datos: todo o nada, y se puede repetir."""
    module = import_module("apps.authz.migrations.0004_directory_for_everyone")
    initial = _base(before_directory)

    with monkeypatch.context() as patch:
        patch.setattr(module, "_describe", Mock(side_effect=RuntimeError("a la mitad")))
        with pytest.raises(RuntimeError, match="a la mitad"):
            _migrate(DIRECTORY)

    assert _base(before_directory) == initial
    assert _base(_migrate(DIRECTORY)) == {"employees.view": "all"}


def test_the_directory_migration_tolerates_an_emptied_database(before_directory):
    """Sin rol base ni permisos (una BD vaciada) no hay nada que cambiar en ningún sentido."""
    for name in ("RolePermission", "Role", "Permission"):
        before_directory.get_model("authz", name).objects.all().delete()

    for target in (DIRECTORY, AFTER):
        assert not _migrate(target).get_model("authz", "RolePermission").objects.exists()


# --- 0005: el permiso para administrar cuentas (spec 006; FR-026, FR-028; research R1) ---

MANAGE = [("authz", "0005_users_manage"), ("audit", "0001_initial")]


@pytest.fixture
def before_manage():
    """Estado previo a la 0005, con los roles recién cargados."""
    _migrate(EMPTY)
    yield _migrate(DIRECTORY)
    _migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())


def _rows(apps, app, model, **exclude):
    objects = apps.get_model(app, model).objects
    return (
        list(objects.exclude(**exclude).order_by("pk").values())
        if exclude
        else list(objects.order_by("pk").values())
    )


def _everything(apps):
    """Las tablas completas, con sus claves primarias."""
    return {
        "roles": _rows(apps, "authz", "Role"),
        "grants": _rows(apps, "authz", "RolePermission"),
        "permissions": _rows(apps, "authz", "Permission"),
        "users": _rows(apps, "accounts", "User"),
        "user_roles": _rows(apps, "authz", "UserRole"),
        "links": _rows(apps, "employees", "Employee"),
        "audit": _rows(apps, "audit", "AuditLog"),
    }


def _all_but_manage(apps):
    """Lo que la 0005 no puede cambiar."""
    return _everything(apps) | {
        "grants": _rows(apps, "authz", "RolePermission", permission__code="users.manage"),
        "permissions": _rows(apps, "authz", "Permission", code="users.manage"),
    }


def _manage_grants(apps):
    items = apps.get_model("authz", "RolePermission").objects.filter(
        permission__code="users.manage"
    )
    return list(items.order_by("pk").values_list("role__system_key", "scope"))


def _manage_descriptions(apps):
    items = apps.get_model("authz", "Permission").objects.filter(code="users.manage")
    return list(items.values_list("description", flat=True))


def _tuned_by_it(apps):
    """Cuentas, vínculos, auditoría y roles ajustados a mano antes de aplicar la spec."""
    _populate(apps)
    grants = apps.get_model("authz", "RolePermission").objects
    grants.filter(role__name="Jefe").update(scope="own")
    grants.filter(role__name="RH", permission__code="documents.manage").delete()
    _role_created_by_it(apps)
    for username, name in (("ti", "TI"), ("eva", "RH"), ("eva", "Auditor")):
        _assign(apps, username, name=name)


@pytest.mark.parametrize("synced", [False, True], ids=["without", "with-sync"])
def test_users_manage_forward_backward_and_forward_again(before_manage, synced):
    apps = before_manage
    _tuned_by_it(apps)
    if synced:  # alguien ya corrió `sync_permissions` con el catálogo nuevo
        sync_catalog()
    rest = _all_but_manage(apps)
    assert all(rest.values())
    previous = _everything(apps)
    description = PERMISSIONS["users.manage"].description

    after = _migrate(MANAGE)

    assert _manage_descriptions(after) == [description]
    assert _manage_grants(after) == [("it", "all")]
    assert _all_but_manage(after) == rest
    if synced:  # las mismas filas, sin duplicar
        assert _everything(after) == previous

    # La reversa borra el permiso también de otro rol que lo hubiera recibido.
    grants = after.get_model("authz", "RolePermission").objects
    grants.create(
        role=after.get_model("authz", "Role").objects.get(name="RH"),
        permission=after.get_model("authz", "Permission").objects.get(code="users.manage"),
        scope="all",
    )

    back = _migrate(DIRECTORY)

    assert _manage_descriptions(back) == []
    assert _manage_grants(back) == []
    assert _everything(back) == rest

    again = _migrate(MANAGE)

    assert _manage_descriptions(again) == [description]
    assert _manage_grants(again) == [("it", "all")]
    assert _all_but_manage(again) == rest


def test_users_manage_goes_to_the_it_role_even_if_renamed(before_manage):
    """Por la clave: un rol llamado "TI" sin ella no lo recibe."""
    roles = before_manage.get_model("authz", "Role").objects
    roles.filter(system_key="it").update(name="Sistemas")
    roles.create(name="TI")

    after = _migrate(MANAGE)

    items = after.get_model("authz", "RolePermission").objects
    assert list(
        items.filter(permission__code="users.manage").values_list("role__name", "scope")
    ) == [("Sistemas", "all")]


def test_a_failure_halfway_leaves_the_users_manage_migration_unapplied(before_manage, monkeypatch):
    """El permiso no queda creado sin su asignación al rol TI: todo o nada, y se puede repetir."""
    _tuned_by_it(before_manage)
    initial = _everything(before_manage)
    original = QuerySet.get_or_create

    def fail_on_the_grant(self, *args, **kwargs):
        if self.model.__name__ == "RolePermission":
            raise RuntimeError("a la mitad")
        return original(self, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(QuerySet, "get_or_create", fail_on_the_grant)
        with pytest.raises(RuntimeError, match="a la mitad"):
            _migrate(MANAGE)

    assert _everything(before_manage) == initial
    assert _manage_grants(_migrate(MANAGE)) == [("it", "all")]


def test_the_users_manage_migration_tolerates_an_emptied_database(before_manage):
    """Sin rol TI no hay a quién darlo: queda solo el permiso, y la reversa lo quita."""
    for name in ("RolePermission", "Role", "Permission"):
        before_manage.get_model("authz", name).objects.all().delete()

    after = _migrate(MANAGE)

    assert _manage_descriptions(after) == [PERMISSIONS["users.manage"].description]
    assert not after.get_model("authz", "RolePermission").objects.exists()
    assert not after.get_model("authz", "Role").objects.exists()

    back = _migrate(DIRECTORY)

    for name in ("RolePermission", "Role", "Permission"):
        assert not back.get_model("authz", name).objects.exists()
