"""Lecturas de roles para la consola (004 US4; FR-017, FR-022)."""

import pytest

from apps.accounts.models import User
from apps.authz import selectors
from apps.authz.models import Role
from apps.authz.services import set_user_roles

pytestmark = pytest.mark.django_db


def names(roles):
    return [role.name for role in roles]


def test_assignable_roles_are_all_but_the_base_one_ordered_by_name():
    Role.objects.create(name="Auditor")

    assert names(selectors.assignable_roles()) == ["Auditor", "Jefe", "RH", "TI"]


def test_all_roles_includes_the_base_one_ordered_by_name():
    Role.objects.create(name="Auditor")

    assert names(selectors.all_roles()) == ["Auditor", "Empleado", "Jefe", "RH", "TI"]


def test_roles_of_returns_only_the_roles_of_that_account():
    user = User.objects.create_user("mruiz")
    set_user_roles(user, [Role.objects.get(name="Jefe")])
    set_user_roles(User.objects.create_user("otra"), [Role.objects.get(name="RH")])

    assert names(selectors.roles_of(user)) == ["Empleado", "Jefe"]


def test_has_it_role_looks_at_the_system_key_not_the_name():
    user = User.objects.create_user("mruiz")
    set_user_roles(user, [Role.objects.get(system_key=Role.IT)])
    Role.objects.filter(system_key=Role.IT).update(name="Sistemas")

    assert selectors.has_it_role(user)


def test_has_it_role_ignores_other_roles_and_console_flags():
    user = User.objects.create_user("mruiz")
    set_user_roles(user, [Role.objects.get(name="RH")])
    User.objects.filter(pk=user.pk).update(is_staff=True, is_superuser=True)

    assert not selectors.has_it_role(user)


def test_has_it_role_can_read_with_a_lock(django_assert_num_queries):
    """Lectura bloqueante, solo de las filas de la cuenta y no del rol que todos comparten."""
    user = User.objects.create_user("mruiz")
    set_user_roles(user, [Role.objects.get(system_key=Role.IT)])

    with django_assert_num_queries(1) as captured:
        assert selectors.has_it_role(user, for_update=True)

    assert captured.captured_queries[0]["sql"].endswith("FOR UPDATE OF `user_roles`")


def test_permissions_of_maps_each_code_to_its_scope():
    assert selectors.permissions_of(Role.objects.get(name="Empleado")) == {"employees.view": "all"}
    assert selectors.permissions_of(Role.objects.create(name="Auditor")) == {}
