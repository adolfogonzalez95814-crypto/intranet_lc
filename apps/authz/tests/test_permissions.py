from django.apps import apps

from apps.authz.models import Permission
from apps.authz.permissions import PERMISSIONS, SCOPE_RANK

EXPECTED_SCOPES = {
    "employees.view": ("own", "department", "all"),
    "employees.manage": ("all",),
    "documents.view": ("own", "department", "all"),
    "documents.manage": ("department", "all"),
    "module.rh.access": ("all",),
    "users.view": ("all",),
    "users.manage": ("all",),
}


def test_app_is_installed_with_spanish_name():
    assert apps.get_app_config("authz").verbose_name == "Roles y permisos"


def test_catalog_has_exactly_the_seven_permissions_with_their_scopes():
    assert {code: perm.scopes for code, perm in PERMISSIONS.items()} == EXPECTED_SCOPES


def test_every_permission_has_a_description():
    assert all(perm.description.strip() for perm in PERMISSIONS.values())


def test_managing_accounts_says_it_only_works_with_the_it_role():
    """TI lee esta descripción en la consola al asignar el permiso (B6)."""
    assert PERMISSIONS["users.manage"].description.endswith("Solo surte efecto con el rol TI")
    limit = Permission._meta.get_field("description").max_length
    assert all(len(perm.description) <= limit for perm in PERMISSIONS.values())


def test_scopes_go_from_narrow_to_wide():
    assert sorted(SCOPE_RANK, key=SCOPE_RANK.get) == ["own", "department", "all"]
