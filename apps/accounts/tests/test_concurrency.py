"""Dos personas de TI a la vez, con dos conexiones reales a MySQL (004 SC-005, research R9).

Cada prueba deja abierta una transacción, lanza la otra en un hilo y solo sigue cuando MySQL lo
muestra detenido en una consulta: sin bloqueo, el hilo termina antes y la prueba falla.
En el cruce de dos personas de TI, la primera se detiene antes de escribir nada: así solo la
frenan las lecturas bloqueantes, no los bloqueos que dejan después sus escrituras.
"""

import datetime

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.test import Client

from apps.accounts import services
from apps.accounts.tests.users_helpers import save_window, shown
from apps.audit.models import AuditLog
from apps.authz.authorize import AccessDenied
from apps.authz.models import Permission, Role, RolePermission, UserRole
from apps.authz.services import delete_role, save_role, set_user_roles, sync_catalog
from apps.core.tests.concurrency import (
    TIMEOUT,
    is_audit_insert,
    is_employee_lock,
    paused_before,
    wait_until_blocked,
    worker,
)
from apps.employees.models import Employee
from apps.employees.services import deactivate_employee, save_employee
from apps.employees.tests.helpers import employee

pytestmark = pytest.mark.django_db(transaction=True)

User = get_user_model()


@pytest.fixture
def ti_pair():
    """Dos personas de TI; `first` tiene el id menor.

    Los roles se crean aquí: el vaciado de otras pruebas transaccionales borra los de `0002`.
    """
    for key, name in ((Role.BASE, "Empleado"), (Role.IT, "TI")):
        Role.objects.get_or_create(system_key=key, defaults={"name": name})
    sync_catalog()  # sin sus permisos, TI no puede guardar empleados
    pair = []
    for username in ("ti.uno", "ti.dos"):
        user = User.objects.create_user(username)
        set_user_roles(user, [Role.objects.get(system_key=Role.IT)])
        pair.append(user)
    assert pair[0].pk < pair[1].pk
    return pair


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


# --- T425: roles editados, borrados o asignados a la vez (004 FR-023, research R8 y R9) ---


@pytest.fixture
def auditor(ti_pair):
    sync_catalog()
    role = Role.objects.create(name="Auditor")
    permission = Permission.objects.get(code="employees.view")
    RolePermission.objects.create(role=role, permission=permission, scope="own")
    return role


def scope_of(role):
    return RolePermission.objects.get(role=role).scope


def edit_role(actor, role, scope):
    save_role(
        User.objects.get(pk=actor.pk),
        Role.objects.get(pk=role.pk),
        {"employees.view": scope},
        seen_state="employees.view:own",
    )


def assert_rejected(thread, text):
    assert isinstance(thread.error, ValidationError), repr(thread.error)
    assert text in thread.error.messages[0]


def test_two_edits_of_a_role_apply_only_the_first(ti_pair, auditor):
    one, other = ti_pair
    with worker(lambda: edit_role(other, auditor, "department")) as second:
        with transaction.atomic(), paused_before(second):
            edit_role(one, auditor, "all")
    assert_rejected(second, "cambiaron mientras lo editaba")
    assert scope_of(auditor) == "all"


@pytest.mark.parametrize("late", ["editar", "borrar"])
def test_a_deleted_role_cannot_be_edited_nor_deleted_again(ti_pair, auditor, late):
    """La segunda persona tenía abierta la página del rol, o hizo doble clic en borrar."""
    one, other = ti_pair
    stale = Role.objects.get(pk=auditor.pk)
    second_change = {
        "editar": lambda: save_role(other, stale, {"employees.view": "all"}),
        "borrar": lambda: delete_role(other, stale),
    }[late]
    with worker(second_change) as second:
        with transaction.atomic(), paused_before(second):
            delete_role(one, auditor)
    assert_rejected(second, "ya no existe")
    assert AuditLog.objects.filter(action__startswith="roles.").count() == 1


def test_a_role_being_deleted_cannot_be_assigned(ti_pair, auditor):
    one, other = ti_pair
    person = User.objects.create_user("mruiz")
    set_user_roles(person, [])
    with worker(lambda: services.update_user(other, person, None, [auditor])) as second:
        with transaction.atomic(), paused_before(second):
            delete_role(one, auditor)
    assert_rejected(second, "ya no existe")
    assert not Role.objects.filter(pk=auditor.pk).exists()
    assert [link.role.system_key for link in UserRole.objects.filter(user=person)] == [Role.BASE]


def test_two_roles_with_the_same_name_create_only_the_first(ti_pair):
    one, other = ti_pair
    sync_catalog()
    with worker(lambda: save_role(other, Role(name="AUDITOR"), {})) as second:
        with transaction.atomic(), paused_before(second, is_audit_insert):
            save_role(one, Role(name="Auditor"), {})
    assert_rejected(second, "Ya existe un rol con ese nombre.")
    assert list(Role.objects.filter(system_key=None).values_list("name", flat=True)) == ["Auditor"]


def test_deactivating_the_actor_waits_for_its_role_edit(ti_pair, auditor):
    one, other = ti_pair
    with worker(lambda: deactivate(other.pk, one.pk)) as second:
        with transaction.atomic(), paused_before(second):
            edit_role(one, auditor, "all")
    assert second.error is None, repr(second.error)
    assert scope_of(auditor) == "all"
    assert not User.objects.get(pk=one.pk).is_active


def test_who_edits_a_role_is_read_as_committed_even_under_repeatable_read(ti_pair, auditor):
    actor, _ = ti_pair
    with connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
    with worker(lambda: set_user_roles(User.objects.get(pk=actor.pk), [])) as other:
        with transaction.atomic():
            assert UserRole.objects.filter(user=actor, role__system_key=Role.IT).exists()
            other.start()
            other.join(TIMEOUT)
            assert other.error is None, repr(other.error)
            with pytest.raises(PermissionDenied):
                edit_role(actor, auditor, "all")
    assert scope_of(auditor) == "own"


def test_the_seen_permissions_are_compared_with_the_committed_ones(ti_pair, auditor):
    """La consola ya leyó en la misma transacción: con REPEATABLE READ esa foto queda vieja."""
    one, other = ti_pair

    def late_edit():
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        with transaction.atomic():
            assert scope_of(auditor) == "own"
            edit_role(other, auditor, "department")

    with worker(late_edit) as second:
        with transaction.atomic(), paused_before(second):
            edit_role(one, auditor, "all")
    assert_rejected(second, "cambiaron mientras lo editaba")
    assert scope_of(auditor) == "all"


# --- T525: la baja de un empleado y los cambios de su cuenta a la vez (005 FR-025, SC-005) ---


def leave(actor, employee):
    person = Employee.objects.get(pk=employee.pk)
    deactivate_employee(User.objects.get(pk=actor.pk), person)


def assert_no_active_account_of_who_left():
    assert not User.objects.filter(is_active=True, employee__is_active=False).exists()


@pytest.mark.parametrize("order", ["baja-primero", "activacion-primero"])
def test_a_deactivated_employee_never_keeps_an_active_account(ti_pair, order):
    """La cuenta ya estaba inactiva: ambas personas la bloquean antes de decidir."""
    remover, activator = ti_pair
    account = User.objects.create_user("alopez", is_active=False)
    set_user_roles(account, [])
    ana = make_employee(account)

    def remove():
        leave(remover, ana)

    def activate():
        user = User.objects.get(pk=account.pk)
        user.is_active = True
        shown = Employee.objects.get(pk=ana.pk)
        assert shown.is_active  # se leyó antes de que la baja se confirmara
        services.update_user(User.objects.get(pk=activator.pk), user, shown, [])

    first, late = (remove, activate) if order == "baja-primero" else (activate, remove)
    with worker(late) as second:
        with transaction.atomic(), paused_before(second):
            first()

    if order == "baja-primero":
        assert_rejected(second, "El empleado de esta cuenta está dado de baja")
    else:
        assert second.error is None, repr(second.error)
    assert_no_active_account_of_who_left()
    assert not Employee.objects.get(pk=ana.pk).is_active
    events = AuditLog.objects.filter(action="users.update").order_by("pk")
    changes = [event.data["changes"] for event in events]
    on, off = ({"is_active": {"old": not value, "new": value}} for value in (True, False))
    assert changes == ([] if order == "baja-primero" else [on, off])


@pytest.mark.parametrize("change", ["alta", "edicion"])
@pytest.mark.parametrize("order", ["baja-primero", "vinculo-primero"])
def test_an_employee_leaving_while_being_linked_gets_only_one_of_both(ti_pair, order, change):
    """Sin cuenta todavía: solo la fila del empleado puede ponerlas en fila."""
    remover, linker = ti_pair
    account = User.objects.create_user("soporte")
    set_user_roles(account, [])
    ana = make_employee(None)

    def link():
        actor, shown = User.objects.get(pk=linker.pk), Employee.objects.get(pk=ana.pk)
        if change == "alta":
            services.create_user(actor, User(username="alopez"), shown)
        else:
            services.update_user(actor, User.objects.get(pk=account.pk), shown, [])

    def remove():
        leave(remover, ana)

    first, late = (remove, link) if order == "baja-primero" else (link, remove)
    with worker(late) as second:
        # La primera ya escribió al empleado y aún no confirma.
        with transaction.atomic(), paused_before(second, is_audit_insert):
            first()

    stored = Employee.objects.get(pk=ana.pk)
    if order == "baja-primero":
        assert_rejected(second, "Ese empleado está dado de baja")
        assert (stored.is_active, stored.user_id) == (False, None)
        assert not User.objects.filter(username="alopez").exists()
    else:
        assert_rejected(second, "La cuenta de este empleado acaba de cambiar")
        assert stored.is_active and stored.user_id is not None
    assert_no_active_account_of_who_left()
    assert AuditLog.objects.count() == 1


# --- T528: cambiar el jefe de alguien mientras una cuenta pasa del jefe a esa persona ---


@pytest.mark.parametrize("order", ["jefe-primero", "cuenta-primero"])
@pytest.mark.parametrize("boss_first", [True, False], ids=["jefe-id-menor", "jefe-id-mayor"])
def test_assigning_a_manager_while_their_account_moves_does_not_deadlock(
    ti_pair, order, boss_first
):
    """Guardar el jefe también bloquea su fila: las dos operaciones piden ambas por id."""
    editor, linker = ti_pair
    account = User.objects.create_user("soporte")
    set_user_roles(account, [])
    pair = [employee("0001"), employee("0002")]
    boss, person = pair if boss_first else reversed(pair)
    Employee.objects.filter(pk=boss.pk).update(user=account)

    def assign():
        record = Employee.objects.get(pk=person.pk)
        record.manager = Employee.objects.get(pk=boss.pk)
        save_employee(User.objects.get(pk=editor.pk), record)

    def move():
        actor, target = User.objects.get(pk=linker.pk), User.objects.get(pk=account.pk)
        services.update_user(actor, target, Employee.objects.get(pk=person.pk), [])

    first, late = (assign, move) if order == "jefe-primero" else (move, assign)
    with worker(late) as second:
        with transaction.atomic(), paused_before(second):
            first()

    assert second.error is None, repr(second.error)
    stored = Employee.objects.get(pk=person.pk)
    assert (stored.manager_id, stored.user_id) == (boss.pk, account.pk)
    assert Employee.objects.get(pk=boss.pk).user_id is None


def test_the_current_employee_is_read_as_committed_even_under_repeatable_read(ti_pair):
    """Otra persona ya le quitó el empleado a esta cuenta y se lo dio a otra: ahí se queda."""
    actor, colleague = ti_pair
    edited, other_account = (User.objects.create_user(name) for name in ("alopez", "lperez"))
    for account in (edited, other_account):
        set_user_roles(account, [])
    moved, chosen = employee("0001", user=edited), employee("0002")

    def move_first():
        person = User.objects.get(pk=colleague.pk)
        services.update_user(person, User.objects.get(pk=edited.pk), None, [])
        record = Employee.objects.get(pk=moved.pk)
        services.update_user(person, User.objects.get(pk=other_account.pk), record, [])

    with connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
    with worker(move_first) as other:
        with transaction.atomic():
            assert Employee.objects.filter(user=edited).exists()  # fija la foto
            other.start()
            other.join(TIMEOUT)
            assert other.error is None, repr(other.error)
            services.update_user(actor, User.objects.get(pk=edited.pk), chosen, [])

    links = dict(Employee.objects.values_list("pk", "user_id"))
    assert links == {moved.pk: other_account.pk, chosen.pk: edited.pk}
    [event] = AuditLog.objects.filter(user=actor)
    new = {"id": chosen.pk, "label": str(chosen)}
    assert event.data == {"changes": {"employee": {"old": None, "new": new}}}


# --- T615: dos altas a la vez desde la intranet (006 FR-014, FR-015; research R4) ---


@pytest.mark.parametrize(
    ("usernames", "shared_employee", "field", "message"),
    [
        (("mruiz", "MRUIZ"), False, "username", "Ya existe un usuario con ese nombre de usuario."),
        (("mruiz", "lperez"), True, "employee", "Ese empleado ya tiene usuario."),
    ],
    ids=["mismo-usuario", "mismo-empleado"],
)
def test_two_creations_that_collide_create_only_the_first(
    ti_pair, usernames, shared_employee, field, message
):
    one, other = ti_pair
    ana = employee("0001") if shared_employee else None

    def create(actor, username):
        chosen = Employee.objects.get(pk=ana.pk) if ana else None
        data = {"username": username, "employee": chosen, "first_name": "", "last_name": ""}
        services.create_account(User.objects.get(pk=actor.pk), data, [])

    with worker(lambda: create(other, usernames[1])) as second:
        with transaction.atomic(), paused_before(second, is_audit_insert):
            create(one, usernames[0])

    assert isinstance(second.error, ValidationError), repr(second.error)
    assert second.error.message_dict == {field: [message]}
    created = User.objects.exclude(pk__in=[one.pk, other.pk]).get()
    assert created.username == "mruiz"
    if ana:
        assert Employee.objects.get(pk=ana.pk).user_id == created.pk
    [event] = AuditLog.objects.filter(action="users.create")
    assert (event.user_id, event.entity_id) == (one.pk, str(created.pk))


# --- T617: ediciones desde la intranet a la vez que otros cambios (006 FR-020, FR-031, FR-037) ---


@pytest.mark.parametrize("winner", [0, 1], ids=["gana-id-menor", "gana-id-mayor"])
def test_two_it_people_removing_each_others_role_from_the_intranet(ti_pair, winner):
    one, other = ti_pair[winner], ti_pair[1 - winner]
    windows = {target.pk: shown(target) for target in ti_pair}

    def remove(actor, target):
        actor, target_now = (User.objects.get(pk=user.pk) for user in (actor, target))
        save_window(actor, target_now, windows[target.pk], roles=[])

    with worker(lambda: remove(other, one)) as second:
        with transaction.atomic(), paused_before(second):
            remove(one, other)

    assert isinstance(second.error, AccessDenied), repr(second.error)
    assert active_it_accounts() == [one.pk]
    [event] = AuditLog.objects.all()
    assert (event.action, event.user_id, event.entity_id) == (
        "users.update",
        one.pk,
        str(other.pk),
    )


@pytest.mark.parametrize("leaving", ["actual", "nuevo"])
@pytest.mark.parametrize("order", ["baja-primero", "cambio-primero"])
def test_changing_the_employee_while_one_of_them_leaves(ti_pair, order, leaving):
    remover, editor = ti_pair
    target = User.objects.create_user("mruiz", password="clave-Segura-123")
    set_user_roles(target, [])
    current, new = employee("0001", user=target), employee("0002")
    gone = current if leaving == "actual" else new
    window = shown(target)
    window[1]["employee"] = Employee.objects.get(pk=new.pk)  # leído antes de la baja

    def change():
        actor, stored = User.objects.get(pk=editor.pk), User.objects.get(pk=target.pk)
        save_window(actor, stored, window)

    def remove():
        leave(remover, gone)

    first, late = (remove, change) if order == "baja-primero" else (change, remove)
    with worker(late) as second:
        with transaction.atomic(), paused_before(second, is_audit_insert):
            first()

    stored = User.objects.get(pk=target.pk)
    linked_now = Employee.objects.filter(user=target).get()
    assert_no_active_account_of_who_left()
    actions = sorted(AuditLog.objects.values_list("action", flat=True))
    if order == "cambio-primero":
        assert_rejected(second, "La cuenta de este empleado acaba de cambiar")
        assert (linked_now.pk, stored.is_active) == (new.pk, True)
        assert Employee.objects.get(pk=gone.pk).is_active
        assert actions == ["users.reset_password", "users.update"]
        return
    expected = "cambiaron mientras la editaba" if leaving == "actual" else "está dado de baja"
    assert_rejected(second, expected)
    assert linked_now.pk == current.pk
    assert stored.check_password("clave-Segura-123")
    assert "users.reset_password" not in actions
    assert not AuditLog.objects.filter(user=editor).exists()


@pytest.mark.parametrize("field", ["username", "first_name"])
def test_the_intranet_saves_nothing_if_the_console_saved_first(ti_pair, field):
    """La consola solo compara roles y estado; la intranet, todo lo que mostró la ventana."""
    console, intranet = ti_pair
    target = User.objects.create_user("mruiz")
    set_user_roles(target, [])
    window = shown(target)

    def save_in_console():
        user = User.objects.get(pk=target.pk)
        setattr(user, field, "consola")
        services.update_user(User.objects.get(pk=console.pk), user, None, [])

    def save_in_intranet():
        actor, user = User.objects.get(pk=intranet.pk), User.objects.get(pk=target.pk)
        save_window(actor, user, window, last_name="Intranet")

    with worker(save_in_intranet) as second:
        with transaction.atomic(), paused_before(second):
            save_in_console()

    assert_rejected(second, "cambiaron mientras la editaba")
    stored = User.objects.get(pk=target.pk)
    assert (getattr(stored, field), stored.last_name) == ("consola", "")
    [event] = AuditLog.objects.all()
    assert event.user_id == console.pk


# --- T619: desactivarse mutuamente desde la intranet (006 FR-031, SC-007) ---


@pytest.mark.parametrize("winner", [0, 1], ids=["gana-id-menor", "gana-id-mayor"])
def test_two_it_people_deactivating_each_other_from_the_intranet(ti_pair, winner):
    one, other = ti_pair[winner], ti_pair[1 - winner]

    def switch_off(actor, target):
        actor, target = (User.objects.get(pk=user.pk) for user in (actor, target))
        services.set_account_active(actor, target, False)

    with worker(lambda: switch_off(other, one)) as second:
        with transaction.atomic(), paused_before(second):
            switch_off(one, other)

    assert isinstance(second.error, AccessDenied), repr(second.error)
    assert active_it_accounts() == [one.pk]
    [event] = AuditLog.objects.all()
    assert (event.action, event.user_id, event.entity_id) == (
        "users.update",
        one.pk,
        str(other.pk),
    )


# --- T620: orden de los bloqueos y transacción propia de los servicios de la intranet ---


@pytest.mark.parametrize("operation", ["editar", "desactivar"])
def test_the_intranet_locks_the_account_before_its_employee(ti_pair, operation):
    """Con la cuenta ocupada, su empleado sigue libre: así no hay interbloqueo."""
    actor, _ = ti_pair
    target = User.objects.create_user("mruiz")
    set_user_roles(target, [])
    person = employee("0001", user=target)

    def write():
        who, stored = User.objects.get(pk=actor.pk), User.objects.get(pk=target.pk)
        if operation == "editar":
            save_window(who, stored, username="nuevo")
        else:
            services.set_account_active(who, stored, False)

    with worker(write) as second:
        with transaction.atomic():
            User.objects.select_for_update().get(pk=target.pk)
            second.start()
            wait_until_blocked(second)
            # Falla al instante si el hilo ya bloqueó al empleado.
            Employee.objects.select_for_update(nowait=True).get(pk=person.pk)

    assert second.error is None, repr(second.error)


def test_a_reset_from_the_intranet_opens_its_own_transaction(ti_pair):
    """Las demás pruebas corren dentro de una transacción y no notarían que falta."""
    actor, target = ti_pair

    password = services.reset_account_password(actor, target)

    assert User.objects.get(pk=target.pk).check_password(password)
    assert AuditLog.objects.filter(action="users.reset_password").count() == 1


# --- T635: cambiar la propia contraseña no deshace lo que TI hizo a la vez (006 FR-037, SC-007) ---

OLD, NEW = "clave-Vieja-123", "clave-Nueva-456-xyz"


def is_password_update(sql):
    return sql.startswith("UPDATE `users`") and "`password`" in sql


@pytest.mark.parametrize("order", ["persona-primero", "ti-primero"])
@pytest.mark.parametrize("path", ["/cuenta/contrasena/", "/admin/password_change/"])
def test_changing_the_own_password_never_undoes_what_it_did_meanwhile(ti_pair, path, order):
    """TI le quita el empleado y el nombre a la cuenta: manda la contraseña que vio TI."""
    editor, target = ti_pair
    target.set_password(OLD)
    target.save()
    employee("0001", user=target)
    visitor = Client()
    visitor.force_login(target)
    shown_to_it, answers = [], []

    def change_own_password():
        data = {"old_password": OLD, "new_password1": NEW, "new_password2": NEW}
        answers.append(visitor.post(path, data).status_code)

    def take_the_account():
        actor, stored = User.objects.get(pk=editor.pk), User.objects.get(pk=target.pk)
        shown_to_it.append(save_window(actor, stored, employee=None, username="nuevo"))

    if order == "persona-primero":
        with worker(take_the_account) as second:
            with paused_before(second, is_password_update):
                change_own_password()
    else:
        with worker(change_own_password) as second:
            with transaction.atomic(), paused_before(second, is_audit_insert):
                take_the_account()

    assert second.error is None, repr(second.error)
    # Quien llegó tarde ve el error de siempre: la contraseña actual ya no es la suya.
    assert answers == [302 if order == "persona-primero" else 200]
    stored = User.objects.get(pk=target.pk)
    assert stored.check_password(shown_to_it[0])
    assert not stored.check_password(NEW)
    assert stored.username == "nuevo"
    assert visitor.get("/").status_code == 302  # su sesión ya no sirve
