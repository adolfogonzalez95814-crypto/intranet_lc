"""`scope_filter()`: los listados coinciden con `authorize()` registro por registro (FR-011)."""

import logging

import pytest
from django.db.models import Q

from apps.accounts.models import User
from apps.authz import rules
from apps.authz.authorize import authorize
from apps.authz.models import Permission, Role, RolePermission
from apps.authz.permissions import PERMISSIONS
from apps.authz.scope_filter import scope_filter
from apps.documents.models import EquipmentType
from apps.employees.models import Employee

pytestmark = pytest.mark.django_db

VIEW = "employees.view"
ACCOUNTS = "users.view"
MODELS = {"employee": Employee, "user": User, "equipment_type": EquipmentType}


def key(record):
    """Clave de prueba: el nombre del empleado, el usuario de la cuenta o el del equipo."""
    if isinstance(record, EquipmentType):
        return record.name
    return record.first_name if isinstance(record, Employee) else record.username


def listed(user, perm=VIEW, resource_type="employee"):
    """Claves de prueba de los registros que trae el filtro."""
    records = MODELS[resource_type].objects.filter(scope_filter(user, perm, resource_type))
    return sorted(key(record) for record in records)


def compare(org, resource_type):
    """Donde el filtro y `authorize()` no coinciden, y cuántos registros da cada pregunta."""
    records = list(MODELS[resource_type].objects.all())
    differences, results = [], set()
    for who, user in org.users.items():
        for perm in [*PERMISSIONS, "tickets.delete"]:
            expected = sorted(key(r) for r in records if authorize(user, perm, r))
            found = listed(user, perm, resource_type)
            if found != expected:
                differences.append((who, perm, expected, found))
            results.add(len(expected))
    return differences, results, len(records)


def block_systems(org):
    """Regla de bloqueo de ejemplo sobre un campo que admite nulos."""
    systems = org.systems.pk
    return rules.Rule(
        VIEW,
        "employee",
        lambda user, record: record.department_id == systems,
        lambda user: Q(department_id=systems),
    )


@pytest.mark.parametrize("base", ["initial", "004"])
@pytest.mark.parametrize("block", ["real", "by_record", "without_type"])
def test_equivalence_with_authorize(request, org, monkeypatch, only_it, block, base):
    if base == "004":  # con los alcances propio y departamento del rol base
        request.getfixturevalue("base_role_004")
    if block == "by_record":
        monkeypatch.setattr(rules, "BLOCK_RULES", [block_systems(org)])
    elif block == "without_type":
        only_it("documents.view")
    differences, results, total = compare(org, "employee")
    assert differences == []
    # Los datos deben ejercitar los tres casos: nada, una parte y todo.
    assert 0 in results
    assert any(0 < found < total for found in results)
    assert block == "by_record" or total in results


@pytest.fixture
def narrow_account_scopes(org):
    """Alcances que el catálogo no admite en `users.view`, escritos a mano en la BD."""
    permission = Permission.objects.get(code=ACCOUNTS)
    for name, scope in (("Empleado", "own"), ("Jefe", "department")):
        RolePermission.objects.create(
            role=Role.objects.get(name=name), permission=permission, scope=scope
        )


@pytest.mark.usefixtures("narrow_account_scopes")
@pytest.mark.parametrize("block", ["real", "by_record", "without_type"])
def test_equivalence_with_authorize_on_accounts(org, monkeypatch, only_it, block):
    if block == "by_record":  # una regla de empleados no toca las cuentas
        monkeypatch.setattr(rules, "BLOCK_RULES", [block_systems(org)])
    elif block == "without_type":
        only_it(VIEW)
    differences, results, total = compare(org, "user")
    assert differences == []
    assert {0, 1, total} <= results


def test_accounts_are_listed_only_with_the_permission(org):
    everyone = sorted(User.objects.values_list("username", flat=True))
    assert listed(org.users["ti"], ACCOUNTS, "user") == everyone
    for who in ("rh", "boss_a", "luis", "no_roles", "ti_inactive"):
        assert listed(org.users[who], ACCOUNTS, "user") == []


@pytest.mark.usefixtures("narrow_account_scopes")
def test_a_scope_narrower_than_all_leaves_only_the_own_account(org):
    """Las cuentas no tienen departamento: el alcance de más no falla, niega (research R3)."""
    for who in ("luis", "boss_a", "boss_no_employee"):
        assert listed(org.users[who], ACCOUNTS, "user") == [who]
    assert authorize(org.users["boss_a"], ACCOUNTS, org.users["boss_a"])
    assert not authorize(org.users["boss_a"], ACCOUNTS, org.users["luis"])  # mismo departamento


@pytest.fixture
def equipment(org):
    """Dos equipos y los alcances de departamento y propio sobre ellos, que no deben alcanzarlos."""
    for number in (1, 2):
        EquipmentType.objects.create(
            name=f"Equipo de prueba {number}", responsive_name=f"Responsiva de prueba {number}"
        )
    for name, code, scope in (
        ("Jefe", "documents.manage", "department"),
        ("Jefe", "documents.view", "department"),
        ("Empleado", "documents.view", "own"),
    ):
        RolePermission.objects.update_or_create(
            role=Role.objects.get(name=name),
            permission=Permission.objects.get(code=code),
            defaults={"scope": scope},
        )


@pytest.mark.usefixtures("equipment")
@pytest.mark.parametrize("block", ["real", "without_type"])
def test_equivalence_with_authorize_on_equipment_types(org, monkeypatch, only_it, block):
    if block == "without_type":
        only_it("documents.manage")
    differences, results, total = compare(org, "equipment_type")
    assert differences == []
    assert results == {0, total}  # sin dueño ni departamento: todo o nada


@pytest.mark.usefixtures("equipment")
def test_only_the_scope_all_reaches_an_equipment_type(org):
    everything = sorted(EquipmentType.objects.values_list("name", flat=True))
    for who in ("rh", "ti", "technical"):
        assert listed(org.users[who], "documents.manage", "equipment_type") == everything
    for who in ("boss_a", "boss_nodept", "boss_no_employee", "luis", "ti_inactive"):
        assert listed(org.users[who], "documents.manage", "equipment_type") == []
        assert listed(org.users[who], "documents.view", "equipment_type") == []


@pytest.mark.parametrize("resource_type", ["employee", "user"])
def test_a_rule_without_type_empties_every_listing(org, only_it, resource_type):
    everything = sorted(key(record) for record in MODELS[resource_type].objects.all())
    assert listed(org.users["rh"], VIEW, resource_type) == everything
    only_it(VIEW)
    assert listed(org.users["rh"], VIEW, resource_type) == []
    assert listed(org.users["roleless_boss"], VIEW, resource_type) == []  # gana a la concesión
    assert listed(org.users["ti"], VIEW, resource_type) == everything


def test_the_base_role_lists_every_employee(org):
    everyone = sorted(Employee.objects.values_list("first_name", flat=True))
    assert listed(org.users["luis"]) == everyone


def test_own_scope_lists_only_the_own_record(base_role_004, org):
    assert listed(org.users["luis"]) == ["luis"]


def test_department_scope_lists_the_department_and_the_direct_reports(base_role_004, org):
    assert listed(org.users["boss_a"]) == sorted(
        ["boss_a", "boss_b", "eva", "inactive_boss", "luis", "no_account_a", "rh"]
        + ["roleless_boss"]
    )


def test_manager_without_any_role_still_lists_their_reports(org):
    assert listed(org.users["roleless_boss"]) == ["pepe"]


def test_inactive_account_and_unknown_permission_list_nothing(org, caplog):
    with caplog.at_level(logging.ERROR):
        assert listed(org.users["ti_inactive"]) == []
        assert listed(org.users["inactive_boss"]) == []
        assert not caplog.records
        assert listed(org.users["ti"], "tickets.delete") == []
    assert "tickets.delete" in caplog.text
    assert not Employee.objects.filter(scope_filter(None, VIEW, "employee")).exists()


def test_block_rule_removes_records_even_with_scope_all(org, monkeypatch):
    monkeypatch.setattr(rules, "BLOCK_RULES", [block_systems(org)])
    found = listed(org.users["ti"])
    assert "no_department" in found and "luis" in found
    assert not {"ti", "ana", "pepe", "boss_b"} & set(found)


def test_a_user_already_loaded_is_not_queried_again(org, django_assert_num_queries):
    user = org.users["boss_a"]
    with django_assert_num_queries(2):
        scope_filter(user, VIEW, "employee")
    with django_assert_num_queries(0):
        scope_filter(user, VIEW, "employee")


def test_a_user_without_pk_does_not_own_what_has_no_owner():
    user = User(username="sin-guardar")
    user.perms = {"documents.manage": "department"}
    user.department_id = user.employee_id = None
    user.is_it = False
    assert not authorize(user, "documents.manage", EquipmentType())
