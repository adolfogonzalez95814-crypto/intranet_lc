"""Alta, edición, baja y reactivación de empleados a la vez, con dos conexiones reales a MySQL.

Cubre el doble envío del alta (005 research R4), de la baja y de la reactivación, la baja cruzada
con una edición y dos personas de TI que se dan de baja mutuamente (research R2; FR-020, FR-032,
SC-008). La primera transacción queda abierta hasta ver a la segunda detenida: sin bloqueo, la
prueba falla.
"""

import datetime

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.audit.models import AuditLog
from apps.authz.authorize import AccessDenied
from apps.authz.models import Permission, Role, RolePermission
from apps.authz.services import set_user_roles, sync_catalog
from apps.core.tests.concurrency import (
    is_audit_insert,
    paused_before,
    wait_until_blocked,
    worker,
)
from apps.employees.models import Employee
from apps.employees.services import deactivate_employee, reactivate_employee, save_employee
from apps.employees.tests.helpers import employee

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


# --- la baja (T522) ---


def deactivate(actor_pk, employee_pk):
    """Un envío de la baja: cada petición lee su cuenta y su empleado."""
    actor = User.objects.get(pk=actor_pk)
    return deactivate_employee(actor, Employee.objects.get(pk=employee_pk))


def audit_trail():
    return list(AuditLog.objects.order_by("pk").values_list("user_id", "action", "entity_id"))


def baja_records(actor, person):
    """Los dos registros que deja una baja: el del empleado y el de su cuenta."""
    return [
        (actor.pk, "employees.deactivate", str(person.pk)),
        (actor.pk, "users.update", str(person.user_id)),
    ]


@pytest.fixture
def it_staff(people):
    """Dos personas de TI, cada una con su empleado, en orden de id de cuenta."""
    second = User.objects.create_user("ti.tres")
    set_user_roles(second, [Role.objects.get(system_key=Role.IT)])
    accounts = [people[0], second]
    assert accounts[0].pk < accounts[1].pk
    return [employee(f"000{n}", user=user) for n, user in enumerate(accounts, start=1)]


@pytest.fixture
def ana(people):
    """Empleada con cuenta y sin rol TI: la pueden dar de baja TI y RH."""
    user = User.objects.create_user("alopez")
    set_user_roles(user, [])
    return employee("0100", user=user)


@pytest.mark.parametrize("winner", [0, 1], ids=["gana-id-menor", "gana-id-mayor"])
def test_two_it_people_deactivating_each_other_leave_one_active(it_staff, winner):
    one, other = it_staff[winner], it_staff[1 - winner]

    with worker(lambda: deactivate(other.user_id, one.pk)) as second:
        # Aún sin escribir nada: a la segunda solo la frenan las lecturas bloqueantes.
        with transaction.atomic(), paused_before(second):
            deactivate(one.user_id, other.pk)

    assert isinstance(second.error, AccessDenied), repr(second.error)
    active_it = User.objects.filter(is_active=True, user_roles__role__system_key=Role.IT)
    assert [user.pk for user in active_it] == [one.user_id]
    assert Employee.objects.get(pk=one.pk).is_active
    assert not Employee.objects.get(pk=other.pk).is_active
    assert audit_trail() == baja_records(one.user, other)


@pytest.mark.parametrize("order", ["baja-primero", "edicion-primero"])
def test_a_deactivation_and_an_edit_of_the_same_employee_both_stay(people, ana, order):
    """Actúan personas distintas: solo la fila del empleado puede ponerlas en fila."""
    editor, remover = people

    def edit():
        # Se lee antes de que la baja esté confirmada: la instancia sigue activa.
        record = Employee.objects.get(pk=ana.pk)
        assert record.is_active
        record.position = "Directora"
        save_employee(User.objects.get(pk=editor.pk), record)

    def remove():
        deactivate(remover.pk, ana.pk)

    first, late = (remove, edit) if order == "baja-primero" else (edit, remove)
    with worker(late) as second:
        with transaction.atomic(), paused_before(second):
            first()

    assert second.error is None, repr(second.error)
    stored = Employee.objects.get(pk=ana.pk)
    assert (stored.is_active, stored.position) == (False, "Directora")
    assert not User.objects.get(pk=ana.user_id).is_active
    [update] = AuditLog.objects.filter(action="employees.update")
    assert (update.user_id, update.entity_id) == (editor.pk, str(ana.pk))
    assert update.data == {"changes": {"position": {"old": "Puesto", "new": "Directora"}}}
    others = [row for row in audit_trail() if row[1] != "employees.update"]
    assert others == baja_records(remover, ana)


@pytest.mark.parametrize("second_actor", [1, 0], ids=["doble-clic", "dos-personas"])
def test_a_double_submit_deactivates_once(people, ana, second_actor):
    first, late = people[1], people[second_actor]
    results = []

    with worker(lambda: results.append(deactivate(late.pk, ana.pk))) as second:
        with transaction.atomic(), paused_before(second):
            results.append(deactivate(first.pk, ana.pk))

    assert second.error is None, repr(second.error)
    assert results == [True, False]
    assert audit_trail() == baja_records(first, ana)


@pytest.mark.parametrize("actor", [0, 1], ids=["actor-id-menor", "actor-id-mayor"])
def test_the_deactivation_locks_accounts_in_id_order_before_the_employee(it_staff, actor):
    """Con la cuenta de id menor ocupada, la mayor y el empleado siguen libres."""
    low, high = (person.user_id for person in it_staff)
    acting, removed = it_staff[actor], it_staff[1 - actor]

    with worker(lambda: deactivate(acting.user_id, removed.pk)) as second:
        with transaction.atomic():
            User.objects.select_for_update().get(pk=low)
            second.start()
            wait_until_blocked(second)
            # Fallan al instante si el hilo ya bloqueó alguna de las dos filas.
            User.objects.select_for_update(nowait=True).get(pk=high)
            Employee.objects.select_for_update(nowait=True).get(pk=removed.pk)

    assert second.error is None, repr(second.error)
    assert not Employee.objects.get(pk=removed.pk).is_active


# --- la reactivación (T526) ---


@pytest.mark.parametrize("second_actor", [1, 0], ids=["doble-clic", "dos-personas"])
def test_a_double_submit_reactivates_once(people, ana, second_actor):
    Employee.objects.filter(pk=ana.pk).update(is_active=False)
    first, late = people[1], people[second_actor]
    results = []

    def reactivate(actor):
        person = Employee.objects.get(pk=ana.pk)
        results.append(reactivate_employee(User.objects.get(pk=actor.pk), person))

    with worker(lambda: reactivate(late)) as second:
        with transaction.atomic(), paused_before(second):
            reactivate(first)

    assert second.error is None, repr(second.error)
    assert results == [True, False]
    assert audit_trail() == [(first.pk, "employees.reactivate", str(ana.pk))]


# --- cambios de jefe cruzados (T528; FR-013) ---


@pytest.mark.parametrize("winner", [0, 1], ids=["gana-id-menor", "gana-id-mayor"])
def test_two_people_making_each_other_manager_save_only_the_first(people, winner):
    """Cada edición se validó antes de que la otra se guardara: juntas cerrarían un ciclo."""
    pair = [employee("0001"), employee("0002")]
    one, other = pair[winner], pair[1 - winner]

    def assign(actor, person, manager):
        record = Employee.objects.get(pk=person.pk)
        record.manager = manager
        record.full_clean()
        save_employee(User.objects.get(pk=actor.pk), record)

    with worker(lambda: assign(people[1], other, one)) as second:
        with transaction.atomic(), paused_before(second):
            assign(people[0], one, other)

    assert isinstance(second.error, ValidationError), repr(second.error)
    assert second.error.message_dict == {"manager": ["Ese jefe forma un ciclo de jefes."]}
    assert Employee.objects.get(pk=one.pk).manager_id == other.pk
    assert Employee.objects.get(pk=other.pk).manager_id is None
    assert audit_trail() == [(people[0].pk, "employees.update", str(one.pk))]
