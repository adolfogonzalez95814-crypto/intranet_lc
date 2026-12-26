"""Escrituras de cuentas de la intranet, con su permiso y su auditoría (006 FR-014 a FR-017, FR-021,
FR-029 y FR-030; research R4).
"""

import json

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.accounts import services
from apps.accounts.models import User
from apps.accounts.tests.users_helpers import account
from apps.audit.models import AuditLog
from apps.authz.authorize import AccessDenied, authorize
from apps.authz.models import Permission, Role, RolePermission, UserRole
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.employees.tests.helpers import employee

pytestmark = pytest.mark.django_db


@pytest.fixture
def ti():
    return account("ti", "TI")


@pytest.fixture
def auditor():
    return Role.objects.create(name="Auditor")


def role(name):
    return Role.objects.get(name=name)


def data_for(username="mruiz", employee=None, first_name="", last_name=""):
    return {
        "username": username,
        "employee": employee,
        "first_name": first_name,
        "last_name": last_name,
    }


def role_names(user):
    return sorted(UserRole.objects.filter(user=user).values_list("role__name", flat=True))


def snapshot():
    """Todo lo que un alta escribe: si es igual antes y después, no quedó nada."""
    return (
        list(User.objects.order_by("pk").values()),
        list(UserRole.objects.order_by("pk").values_list("user_id", "role_id")),
        list(Employee.objects.order_by("pk").values_list("pk", "user_id")),
        list(AuditLog.objects.order_by("pk").values()),
    )


def assert_field_error(actor, data, field, message):
    before = snapshot()
    with pytest.raises(ValidationError) as error:
        services.create_account(actor, data, [])
    assert error.value.message_dict == {field: [message]}
    assert snapshot() == before


# --- alta ---


def test_the_password_works_and_is_neither_stored_readable_nor_audited(ti):
    password = services.create_account(ti, data_for(), [])

    stored = User.objects.get(username="mruiz")
    assert stored.check_password(password)
    assert password not in json.dumps(list(User.objects.values()), default=str)
    assert password not in json.dumps(list(AuditLog.objects.values()), default=str)


def test_a_creation_leaves_one_record_with_every_role_and_the_employee(ti, auditor):
    ana = employee("1024")

    services.create_account(ti, data_for(employee=ana), [auditor])

    stored = User.objects.get(username="mruiz")
    [event] = AuditLog.objects.all()
    assert (event.user_id, event.action, event.entity) == (ti.pk, "users.create", "user")
    assert (event.entity_id, event.result) == (str(stored.pk), "ALLOW")
    assert event.data == {
        "values": {
            "username": "mruiz",
            "employee": {"id": ana.pk, "label": str(ana)},
            "roles": ["Auditor", "Empleado"],
        }
    }
    assert role_names(stored) == ["Auditor", "Empleado"]
    assert Employee.objects.get(pk=ana.pk).user_id == stored.pk
    assert (stored.is_active, stored.is_staff, stored.is_superuser) == (True, False, False)


def test_the_it_role_gives_the_console_flags(ti):
    services.create_account(ti, data_for(), [role("TI")])

    stored = User.objects.get(username="mruiz")
    assert role_names(stored) == ["Empleado", "TI"]
    assert (stored.is_staff, stored.is_superuser) == (True, True)


def test_without_an_employee_the_names_are_saved(ti):
    services.create_account(ti, data_for(first_name="María", last_name="Ruiz"), [])

    stored = User.objects.get(username="mruiz")
    assert (stored.first_name, stored.last_name) == ("María", "Ruiz")
    [event] = AuditLog.objects.all()
    assert event.data["values"]["employee"] is None


def test_with_an_employee_the_names_received_are_ignored(ti):
    data = data_for(employee=employee("1024"), first_name="Otra", last_name="Persona")

    services.create_account(ti, data, [])

    stored = User.objects.get(username="mruiz")
    assert (stored.first_name, stored.last_name) == ("", "")


def test_the_username_is_saved_without_spaces_and_in_lowercase(ti):
    services.create_account(ti, data_for("  MRuiz "), [])

    assert User.objects.exclude(pk=ti.pk).get().username == "mruiz"
    [event] = AuditLog.objects.all()
    assert event.data["values"]["username"] == "mruiz"


# --- errores de campo ---


@pytest.mark.parametrize("username", ["mruiz", " MRUIZ "])
def test_a_taken_username_is_an_error_of_its_field(ti, username):
    account("mruiz")

    assert_field_error(
        ti,
        data_for(username, employee=employee("1024")),
        "username",
        "Ya existe un usuario con ese nombre de usuario.",
    )


def test_an_employee_with_an_account_is_an_error_of_its_field(ti):
    ana = employee("1024", user=account("alopez"))

    assert_field_error(ti, data_for(employee=ana), "employee", "Ese empleado ya tiene usuario.")


def test_an_employee_who_left_is_an_error_of_its_field(ti):
    ana = employee("1024", is_active=False)

    assert_field_error(
        ti,
        data_for(employee=ana),
        "employee",
        "Ese empleado está dado de baja; reactívalo primero en el directorio.",
    )


@pytest.mark.parametrize("failure", [RuntimeError, IntegrityError])
def test_if_the_audit_fails_nothing_is_left(ti, monkeypatch, failure):
    """Un `IntegrityError` que no es del nombre de usuario sale tal cual."""
    ana = employee("1024")
    before = snapshot()
    error = failure("otra causa")

    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(services, "log_event", fail)

    with pytest.raises(failure) as raised:
        services.create_account(ti, data_for(employee=ana), [role("TI")])

    assert raised.value is error
    assert snapshot() == before


# --- negaciones ---


def assert_denied(actor):
    ana = employee("1024")
    before = snapshot()
    with pytest.raises(AccessDenied) as denied:
        services.create_account(actor, data_for(employee=ana), [role("TI")])
    assert denied.value.perm == "users.manage"
    resource = denied.value.resource
    assert isinstance(resource, User)
    assert (resource.pk, resource.username) == (None, "mruiz")
    assert snapshot() == before


def test_a_person_without_the_it_role_is_denied():
    assert_denied(account("lperez"))


def test_the_permission_from_another_role_is_not_enough(auditor):
    """B6: quien da de alta cuentas puede dar el rol TI."""
    permission = Permission.objects.get(code="users.manage")
    RolePermission.objects.create(role=auditor, permission=permission, scope="all")

    assert_denied(account("lperez", "Auditor"))


def lose_the_it_role(actor):
    set_user_roles(User.objects.get(pk=actor.pk), [])


def be_deactivated(actor):
    User.objects.filter(pk=actor.pk).update(is_active=False)


@pytest.mark.parametrize("change", [lose_the_it_role, be_deactivated])
def test_an_actor_who_changed_after_being_loaded_is_denied(ti, change):
    actor = User.objects.get(pk=ti.pk)
    assert authorize(actor, "users.manage")  # sus permisos quedan cargados
    change(ti)

    assert_denied(actor)
