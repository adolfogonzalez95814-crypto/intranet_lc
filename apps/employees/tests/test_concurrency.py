"""Doble envío del alta de un empleado, con dos conexiones reales a MySQL (005, research R4)."""

import datetime

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.audit.models import AuditLog
from apps.authz.models import Permission, Role, RolePermission
from apps.authz.services import set_user_roles, sync_catalog
from apps.core.tests.concurrency import is_audit_insert, paused_before, worker
from apps.employees.models import Employee
from apps.employees.services import save_employee

pytestmark = pytest.mark.django_db(transaction=True)

User = get_user_model()


@pytest.fixture
def people():
    """Una persona de TI y otra de RH.

    Los roles se crean aquí: el vaciado de otras pruebas transaccionales borra los de `0002`.
    """
    Role.objects.get_or_create(system_key=Role.BASE, defaults={"name": "Empleado"})
    it_role, _ = Role.objects.get_or_create(system_key=Role.IT, defaults={"name": "TI"})
    rh_role, _ = Role.objects.get_or_create(name="RH")
    sync_catalog()
    RolePermission.objects.get_or_create(
        role=rh_role,
        permission=Permission.objects.get(code="employees.manage"),
        defaults={"scope": "all"},
    )
    pair = []
    for username, role in (("ti.uno", it_role), ("rh.dos", rh_role)):
        user = User.objects.create_user(username)
        set_user_roles(user, [role])
        pair.append(user)
    return pair


def create_as(actor_pk):
    """Un envío del formulario de alta: cada petición lee su cuenta y arma su instancia."""
    employee = Employee(
        employee_number="E-0001",
        first_name="Ana",
        last_name="López",
        position="Analista",
        email="ana@lopezcastro.com",
        phone="5551234567",
        birth_date=datetime.date(1990, 5, 17),
        hire_date=datetime.date(2020, 1, 6),
    )
    save_employee(User.objects.get(pk=actor_pk), employee)


@pytest.mark.parametrize("second_actor", [0, 1], ids=["doble-clic", "dos-personas"])
def test_a_double_submit_creates_one_employee_and_one_record(people, second_actor):
    first, late = people[0], people[second_actor]

    with worker(lambda: create_as(late.pk)) as second:
        # La primera ya insertó y aún no confirma: la segunda pasa todo lo anterior y choca.
        with transaction.atomic(), paused_before(second, is_audit_insert):
            create_as(first.pk)

    assert isinstance(second.error, ValidationError), repr(second.error)
    assert second.error.message_dict == {
        "employee_number": ["Ya existe un empleado con ese número."],
        "email": ["Ese correo ya pertenece a otro empleado."],
    }
    employee = Employee.objects.get()
    [event] = AuditLog.objects.filter(action="employees.create")
    assert (event.user_id, event.entity_id) == (first.pk, str(employee.pk))
