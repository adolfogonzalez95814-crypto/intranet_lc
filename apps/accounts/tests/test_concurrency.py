"""Dos personas de TI a la vez, con dos conexiones reales a MySQL (004 SC-005, research R9).

Cada prueba deja abierta una transacción, lanza la otra en un hilo y solo sigue cuando MySQL lo
muestra detenido en una consulta: sin bloqueo, el hilo termina antes y la prueba falla.
En el cruce de dos personas de TI, la primera se detiene antes de escribir nada: así solo la
frenan las lecturas bloqueantes, no los bloqueos que dejan después sus escrituras.
"""

import datetime
import threading
import time
from contextlib import contextmanager

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction

from apps.accounts import services
from apps.audit.models import AuditLog
from apps.authz.models import Role, UserRole
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.employees.services import save_employee

pytestmark = pytest.mark.django_db(transaction=True)

User = get_user_model()

TIMEOUT = 15  # segundos; la espera de MySQL es menor, para que un fallo no deje nada colgado
BLOCKED_FOR = 0.5  # segundos en la misma consulta para darla por detenida


@pytest.fixture
def ti_pair():
    """Dos personas de TI; `first` tiene el id menor.

    Los roles se crean aquí: el vaciado de otras pruebas transaccionales borra los de `0002`.
    """
    for key, name in ((Role.BASE, "Empleado"), (Role.IT, "TI")):
        Role.objects.get_or_create(system_key=key, defaults={"name": name})
    pair = []
    for username in ("ti.uno", "ti.dos"):
        user = User.objects.create_user(username)
        set_user_roles(user, [Role.objects.get(system_key=Role.IT)])
        pair.append(user)
    assert pair[0].pk < pair[1].pk
    return pair


class Worker(threading.Thread):
    """Ejecuta `action` con su propia conexión y guarda cómo terminó."""

    def __init__(self, action):
        super().__init__(daemon=True)
        self.action = action
        self.connection_id = None
        self.error = None

    def run(self):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET SESSION innodb_lock_wait_timeout = 10")
                cursor.execute("SELECT CONNECTION_ID()")
                self.connection_id = cursor.fetchone()[0]
            self.action()
        except BaseException as error:  # se revisa en el hilo de la prueba
            self.error = error
        finally:
            connection.close()


@contextmanager
def worker(action):
    """Lanza el hilo y, pase lo que pase, lo espera.

    Debe envolver a la transacción de la prueba: al salir de ella se sueltan sus bloqueos y el
    hilo puede terminar.
    """
    thread = Worker(action)
    try:
        yield thread
    finally:
        if thread.ident is not None:
            thread.join(TIMEOUT)
            assert not thread.is_alive(), "la segunda transacción no terminó"


def running_query(connection_id):
    """Consulta en curso de otra conexión del mismo usuario; verlas no pide permisos extra."""
    with connection.cursor() as cursor:
        cursor.execute("SHOW FULL PROCESSLIST")
        return next((row[7] for row in cursor.fetchall() if row[0] == connection_id), None)


def wait_until_blocked(thread):
    """Vuelve cuando el hilo lleva `BLOCKED_FOR` segundos en la misma consulta.

    Son consultas de pocas filas, que tardan milisegundos: si una sigue en curso, espera un bloqueo.
    """
    deadline = time.monotonic() + TIMEOUT
    query, since = None, time.monotonic()
    while time.monotonic() < deadline:
        current = running_query(thread.connection_id)
        if current is None or current != query:
            query, since = current, time.monotonic()
        elif time.monotonic() - since >= BLOCKED_FOR:
            return
        if not thread.is_alive():
            pytest.fail(
                f"la segunda transacción no esperó ningún bloqueo (error: {thread.error!r})"
            )
        time.sleep(0.02)
    pytest.fail("no se vio a la segunda transacción esperando un bloqueo")


def is_write(sql):
    return sql.startswith(("INSERT", "UPDATE", "DELETE"))


def is_employee_lock(sql):
    return "FROM `employees`" in sql and "FOR UPDATE" in sql


def is_audit_insert(sql):
    return sql.startswith(f"INSERT INTO `{AuditLog._meta.db_table}`")


@contextmanager
def paused_before(second, matches=is_write):
    """Antes de la primera consulta que cumple `matches`, lanza `second` y la ve parada."""
    paused = []

    def wrapper(execute, sql, params, many, context):
        if not paused and matches(sql):
            paused.append(sql)
            second.start()
            wait_until_blocked(second)
        return execute(sql, params, many, context)

    with connection.execute_wrapper(wrapper):
        yield
    assert paused, "la primera transacción no llegó a esa consulta"


def remove_it_role(actor_pk, target_pk):
    actor, target = User.objects.get(pk=actor_pk), User.objects.get(pk=target_pk)
    services.update_user(actor, target, None, [])


def deactivate(actor_pk, target_pk):
    actor, target = User.objects.get(pk=actor_pk), User.objects.get(pk=target_pk)
    target.is_active = False
    services.update_user(actor, target, None, [Role.objects.get(system_key=Role.IT)])


def active_it_accounts():
    return list(
        User.objects.filter(is_active=True, user_roles__role__system_key=Role.IT).values_list(
            "pk", flat=True
        )
    )


@pytest.mark.parametrize("change", [remove_it_role, deactivate])
@pytest.mark.parametrize("winner", [0, 1], ids=["gana-id-menor", "gana-id-mayor"])
def test_two_it_people_acting_on_each_other_apply_only_one_change(ti_pair, change, winner):
    one, other = ti_pair[winner], ti_pair[1 - winner]

    with worker(lambda: change(other.pk, one.pk)) as second:
        with transaction.atomic(), paused_before(second):
            change(one.pk, other.pk)

    assert isinstance(second.error, PermissionDenied), repr(second.error)
    assert active_it_accounts() == [one.pk]
    [event] = AuditLog.objects.filter(action="users.update")
    assert (event.user_id, event.entity_id) == (one.pk, str(other.pk))


@pytest.mark.parametrize("actor", [0, 1], ids=["actor-id-menor", "actor-id-mayor"])
def test_accounts_are_locked_in_id_order(ti_pair, actor):
    """Con la cuenta de id menor ocupada, la de id mayor sigue libre: así no hay interbloqueo."""
    low, high = ti_pair
    acting, edited = ti_pair[actor], ti_pair[1 - actor]

    with worker(lambda: remove_it_role(acting.pk, edited.pk)) as second:
        with transaction.atomic():
            User.objects.select_for_update().get(pk=low.pk)
            second.start()
            wait_until_blocked(second)
            # Falla al instante si el hilo ya bloqueó la de id mayor.
            User.objects.select_for_update(nowait=True).get(pk=high.pk)

    assert second.error is None, repr(second.error)


def test_the_actor_role_is_read_as_committed_even_under_repeatable_read(ti_pair):
    actor, target = ti_pair
    with connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")

    with worker(lambda: set_user_roles(User.objects.get(pk=actor.pk), [])) as other:
        with transaction.atomic():
            it_rows = UserRole.objects.filter(user=actor, role__system_key=Role.IT)
            assert it_rows.exists()  # fija la foto de esta transacción
            other.start()
            other.join(TIMEOUT)
            assert other.error is None, repr(other.error)
            assert it_rows.exists()  # la lectura normal sigue viendo la foto
            with pytest.raises(PermissionDenied):
                services.update_user(actor, target, None, [])

    assert active_it_accounts() == [target.pk]
    assert not AuditLog.objects.exists()


def reset(actor_pk, target_pk):
    services.reset_password(User.objects.get(pk=actor_pk), User.objects.get(pk=target_pk))


def set_manual(actor_pk, target_pk):
    actor, target = User.objects.get(pk=actor_pk), User.objects.get(pk=target_pk)
    services.set_password(actor, target, "clave-Nueva-456-xyz")


@pytest.mark.parametrize("change", [reset, set_manual])
def test_two_it_people_resetting_each_other_wait_without_deadlock(ti_pair, change):
    one, other = ti_pair

    with worker(lambda: change(other.pk, one.pk)) as second:
        with transaction.atomic(), paused_before(second):
            change(one.pk, other.pk)

    assert second.error is None, repr(second.error)
    assert AuditLog.objects.filter(action="users.reset_password").count() == 2


def make_employee(user):
    return Employee.objects.create(
        user=user,
        employee_number="E-0001",
        first_name="Ana",
        last_name="López",
        position="Analista",
        email="ana@lopezcastro.com",
        phone="5551234567",
        birth_date=datetime.date(1990, 5, 17),
        hire_date=datetime.date(2020, 1, 6),
    )


def test_editing_the_own_employee_while_the_account_is_edited_does_not_deadlock(ti_pair):
    """A edita su ficha de empleado y B edita la cuenta de A: ambos toman primero las cuentas."""
    edited, editor = ti_pair
    employee = make_employee(edited)

    def edit_own_record():
        mine = Employee.objects.get(pk=employee.pk)
        mine.position = "Directora"
        save_employee(User.objects.get(pk=edited.pk), mine)

    def edit_account():
        actor, target = User.objects.get(pk=editor.pk), User.objects.get(pk=edited.pk)
        target.first_name = "Ana"
        services.update_user(
            actor, target, Employee.objects.get(pk=employee.pk), [Role.objects.get(system_key="it")]
        )

    with worker(edit_own_record) as second:
        with transaction.atomic(), paused_before(second, is_employee_lock):
            edit_account()

    assert second.error is None, repr(second.error)
    assert Employee.objects.get(pk=employee.pk).position == "Directora"
    assert User.objects.get(pk=edited.pk).first_name == "Ana"


def test_creating_an_account_while_its_employee_is_edited_does_not_deadlock(ti_pair):
    """La misma persona de TI da de alta la cuenta de E y edita a E en otra pestaña."""
    actor, _ = ti_pair
    employee = make_employee(None)

    def edit_employee():
        record = Employee.objects.get(pk=employee.pk)
        record.position = "Directora"
        save_employee(User.objects.get(pk=actor.pk), record)

    with worker(edit_employee) as second:
        with transaction.atomic(), paused_before(second, is_audit_insert):
            services.create_user(actor, User(username="mruiz"), employee)

    assert second.error is None, repr(second.error)
    employee.refresh_from_db()
    assert (employee.user.username, employee.position) == ("mruiz", "Directora")


def test_two_forms_opened_together_apply_only_the_first(ti_pair):
    """El estado visto se compara ya con la cuenta bloqueada, no antes."""
    first, other = ti_pair
    target = User.objects.create_user("mruiz")
    set_user_roles(target, [])
    seen = services.access_state(True, [])
    it_role = Role.objects.get(system_key=Role.IT)

    def save(actor, active, roles):
        user = User.objects.get(pk=target.pk)
        user.is_active = active
        services.update_user(User.objects.get(pk=actor.pk), user, None, roles, seen_state=seen)

    with worker(lambda: save(other, True, [it_role])) as second:
        with transaction.atomic(), paused_before(second):
            save(first, False, [])

    assert isinstance(second.error, ValidationError), repr(second.error)
    stored = User.objects.get(pk=target.pk)
    assert (stored.is_active, stored.is_staff) == (False, False)
