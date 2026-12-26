"""Lo que deja cargado `migrate` en una base nueva (FR-001, FR-003)."""

import pytest

from apps.authz.models import Permission, Role, RolePermission
from apps.authz.permissions import PERMISSIONS

pytestmark = pytest.mark.django_db

MATRIX = {
    "Empleado": {"employees.view": "all"},
    "Jefe": {"employees.view": "department"},
    "RH": {
        "employees.view": "all",
        "employees.manage": "all",
        "documents.view": "all",
        "documents.manage": "all",
        "module.rh.access": "all",
    },
    "TI": {
        "employees.view": "all",
        "employees.manage": "all",
        "documents.view": "all",
        "documents.manage": "all",
        "module.rh.access": "all",
        "users.view": "all",
        "users.manage": "all",
    },
}


def test_permissions_match_the_catalog():
    loaded = dict(Permission.objects.values_list("code", "description"))
    assert loaded == {code: perm.description for code, perm in PERMISSIONS.items()}


def test_there_are_four_roles_with_their_permissions_and_scopes():
    loaded = {
        role.name: dict(role.role_permissions.values_list("permission__code", "scope"))
        for role in Role.objects.all()
    }
    assert loaded == MATRIX


def test_every_role_has_a_description():
    descriptions = Role.objects.values_list("description", flat=True)
    assert len(descriptions) == 4
    assert all(descriptions)


def test_only_employee_and_it_are_system_roles():
    keys = dict(Role.objects.values_list("name", "system_key"))
    assert keys == {"Empleado": Role.BASE, "Jefe": None, "RH": None, "TI": Role.IT}


def test_every_assigned_permission_is_in_the_catalog_with_a_valid_scope():
    """Test de catálogo de docs/PERMISOS.md §12."""
    rows = RolePermission.objects.values_list("permission__code", "scope")
    assert rows
    assert [(code, scope) for code, scope in rows if scope not in PERMISSIONS[code].scopes] == []
