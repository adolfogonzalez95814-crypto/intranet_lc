"""Etiqueta de roles que ve la persona en la barra lateral (FR-025, research R4)."""

import pytest

from apps.accounts.models import User
from apps.authz.authorize import authorize
from apps.authz.loader import load_access
from apps.authz.models import Permission, Role, RolePermission
from apps.authz.services import set_user_roles

pytestmark = pytest.mark.django_db


def account(*names):
    user = User.objects.create_user("persona")
    set_user_roles(user, Role.objects.filter(name__in=names))
    return user


def label(user):
    load_access(user)
    return user.role_label


def test_only_the_base_role_shows_its_name():
    assert label(account()) == "Empleado"


def test_several_roles_hide_the_base_one_in_alphabetical_order():
    assert label(account("RH", "Jefe")) == "Jefe · RH"


def test_a_single_extra_role_hides_the_base_one():
    assert label(account("TI")) == "TI"


def test_alphabetical_order_ignores_case():
    Role.objects.create(name="auditor")
    assert label(account("RH", "auditor", "Jefe")) == "auditor · Jefe · RH"


def test_account_without_roles():
    assert label(User.objects.create_user("sin.roles")) == "Sin rol"


def test_base_role_is_recognized_by_its_key_not_by_its_name():
    Role.objects.filter(system_key=Role.BASE).update(name="Personal")
    user = account("Jefe")
    assert label(user) == "Jefe"
    set_user_roles(user, [])
    assert label(user) == "Personal"
    Role.objects.create(name="Empleado")  # el nombre no lo convierte en el rol base
    set_user_roles(user, Role.objects.filter(name="Empleado"))
    assert label(user) == "Empleado"


def test_role_without_permissions_or_with_an_unknown_scope_still_counts():
    Role.objects.create(name="Auditor")
    odd = Role.objects.create(name="Raro")
    RolePermission.objects.create(
        role=odd, permission=Permission.objects.get(code="users.view"), scope="otro"
    )
    user = account("Auditor", "Raro")

    assert label(user) == "Auditor · Raro"
    assert "users.view" not in user.perms


@pytest.mark.parametrize(
    ("names", "expected"), [((), False), (("Jefe", "RH"), False), (("RH", "TI"), True)]
)
def test_it_staff_is_recognized(names, expected):
    user = account(*names)
    load_access(user)
    assert user.is_it is expected


def test_it_staff_is_recognized_by_the_key_not_by_the_name_or_the_console_flags():
    Role.objects.filter(system_key=Role.IT).update(name="Sistemas")
    Role.objects.create(name="TI")
    user = account("TI")
    User.objects.filter(pk=user.pk).update(is_staff=True, is_superuser=True)
    user.refresh_from_db()
    load_access(user)
    assert user.is_it is False
    set_user_roles(user, Role.objects.filter(name="Sistemas"))
    authorize(user, "employees.view")
    assert user.is_it is True


def test_it_role_without_permissions_still_counts():
    RolePermission.objects.filter(role__system_key=Role.IT).delete()
    user = account("TI")
    load_access(user)
    assert user.is_it is True


@pytest.mark.parametrize("names", [(), ("Jefe", "RH", "TI")])
def test_label_costs_no_extra_queries(django_assert_num_queries, names):
    user = account(*names)
    with django_assert_num_queries(2):
        load_access(user)


def test_label_is_recalculated_with_the_permissions_after_a_role_change():
    user = account("RH")
    load_access(user)
    set_user_roles(user, Role.objects.filter(name="Jefe"))
    authorize(user, "employees.view")
    assert user.role_label == "Jefe"
