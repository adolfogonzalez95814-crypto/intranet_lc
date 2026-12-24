from django.apps import apps

from apps.authz.permissions import PERMISSIONS, SCOPE_RANK

EXPECTED_SCOPES = {
    "employees.view": ("own", "department", "all"),
    "employees.manage": ("all",),
    "documents.view": ("own", "department", "all"),
    "documents.manage": ("department", "all"),
    "module.rh.access": ("all",),
    "users.view": ("all",),
}


def test_app_is_installed_with_spanish_name():
    assert apps.get_app_config("authz").verbose_name == "Roles y permisos"


def test_catalog_has_exactly_the_six_permissions_with_their_scopes():
    assert {code: perm.scopes for code, perm in PERMISSIONS.items()} == EXPECTED_SCOPES


def test_every_permission_has_a_description():
    assert all(perm.description.strip() for perm in PERMISSIONS.values())


def test_scopes_go_from_narrow_to_wide():
    assert sorted(SCOPE_RANK, key=SCOPE_RANK.get) == ["own", "department", "all"]
