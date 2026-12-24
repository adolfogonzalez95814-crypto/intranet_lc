"""`set_user_roles`: única escritura de `UserRole` y de las marcas de consola (FR-017, FR-022)."""

import pytest
from django.utils.functional import SimpleLazyObject

from apps.accounts.models import User
from apps.authz import services
from apps.authz.authorize import authorize
from apps.authz.models import Permission, Role, RolePermission, UserRole
from apps.authz.permissions import PERMISSIONS, SCOPE_RANK

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return User.objects.create_user("lperez")


def role(name):
    return Role.objects.get(name=name)


def state(user):
    """Roles y marcas tal como quedaron guardados."""
    stored = User.objects.get(pk=user.pk)
    names = sorted(UserRole.objects.filter(user=user).values_list("role__name", flat=True))
    return names, stored.is_staff, stored.is_superuser


def test_base_role_is_added_even_if_nothing_is_requested(user):
    services.set_user_roles(user, [])
    assert state(user) == (["Empleado"], False, False)


def test_asking_for_the_base_role_or_a_role_twice_assigns_it_once(user):
    services.set_user_roles(user, [role("Empleado"), role("Jefe"), role("Jefe")])
    assert state(user) == (["Empleado", "Jefe"], False, False)


def test_replaces_the_previous_roles(user):
    services.set_user_roles(user, [role("Jefe")])
    services.set_user_roles(user, Role.objects.filter(name="RH"))
    assert state(user) == (["Empleado", "RH"], False, False)


def test_it_role_turns_the_console_flags_on_and_removing_it_turns_them_off(user):
    services.set_user_roles(user, [role("TI")])
    assert state(user) == (["Empleado", "TI"], True, True)
    assert (user.is_staff, user.is_superuser) == (True, True)
    services.set_user_roles(user, [role("RH")])
    assert state(user) == (["Empleado", "RH"], False, False)
    assert (user.is_staff, user.is_superuser) == (False, False)


def test_flags_set_without_the_it_role_are_removed(user):
    User.objects.filter(pk=user.pk).update(is_staff=True, is_superuser=True)
    services.set_user_roles(user, [])
    assert state(user) == (["Empleado"], False, False)


def test_another_role_with_every_permission_does_not_open_the_console(user):
    everything = Role.objects.create(name="Casi TI")
    for permission in Permission.objects.all():
        RolePermission.objects.create(
            role=everything,
            permission=permission,
            scope=max(PERMISSIONS[permission.code].scopes, key=SCOPE_RANK.get),
        )
    services.set_user_roles(user, [everything])
    assert state(user) == (["Casi TI", "Empleado"], False, False)


def test_other_accounts_are_not_touched(user):
    other = User.objects.create_user("amora")
    services.set_user_roles(other, [role("TI")])
    services.set_user_roles(user, [])
    assert state(other) == (["Empleado", "TI"], True, True)


@pytest.mark.parametrize("target", ["assignments", "flags"])
def test_if_it_fails_nothing_is_left_halfway(user, monkeypatch, target):
    services.set_user_roles(user, [role("RH")])

    def fail(*args, **kwargs):
        raise RuntimeError("sin conexión")

    if target == "assignments":
        monkeypatch.setattr(UserRole.objects, "bulk_create", fail)
    else:
        monkeypatch.setattr("django.db.models.query.QuerySet.update", fail)
    with pytest.raises(RuntimeError):
        services.set_user_roles(user, [role("TI")])
    monkeypatch.undo()
    assert state(user) == (["Empleado", "RH"], False, False)
    assert (user.is_staff, user.is_superuser) == (False, False)


def test_new_roles_count_on_the_same_object(user):
    services.set_user_roles(user, [role("RH")])
    assert authorize(user, "employees.manage")
    services.set_user_roles(user, [])
    assert not authorize(user, "employees.manage")


def test_system_roles_are_recognized_even_if_their_name_changes(user):
    Role.objects.filter(system_key=Role.BASE).update(name="Personal")
    Role.objects.filter(system_key=Role.IT).update(name="Sistemas")
    services.set_user_roles(user, [role("Sistemas")])
    assert state(user) == (["Personal", "Sistemas"], True, True)


def test_accepts_the_lazy_user_of_a_request(user):
    services.set_user_roles(SimpleLazyObject(lambda: user), [role("TI")])
    assert state(user) == (["Empleado", "TI"], True, True)
