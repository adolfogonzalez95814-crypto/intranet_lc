"""Baja de un empleado y corte de su acceso (spec 005, US4; FR-018 a FR-022, research R2 y R3), y
su reactivación, que no devuelve el acceso (US5; FR-023, FR-024)."""

import pytest
from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.authz.authorize import AccessDenied, authorize
from apps.authz.models import Role, UserRole
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.employees.services import (
    deactivate_employee,
    deactivation_block,
    reactivate_employee,
)
from apps.employees.tests.helpers import account, employee

pytestmark = pytest.mark.django_db

SELF = "No puedes darte de baja a ti mismo."
IT_ONLY = "Solo una persona de TI puede dar de baja a otra persona de TI."
OFF = {"changes": {"is_active": {"old": True, "new": False}}}
ON = {"changes": {"is_active": {"old": False, "new": True}}}


@pytest.fixture
def rh():
    return account("gestor", "RH")


@pytest.fixture
def ana():
    return employee("0100", first_name="Ana", last_name="López", user=account("alopez", "Jefe"))


def fresh(person):
    """Como la lee cada petición: sin nada cargado de antes."""
    return type(person).objects.get(pk=person.pk)


def snapshot():
    """Todo lo guardado de empleados, cuentas y roles, y la auditoría."""
    return (
        {row["id"]: row for row in Employee.objects.values()},
        {row["id"]: row for row in User.objects.values()},
        set(UserRole.objects.values_list("user_id", "role_id")),
        list(AuditLog.objects.order_by("pk").values("user_id", "action", "entity", "entity_id")),
    )


def records():
    return [
        (e.user_id, e.action, e.entity, e.entity_id, e.result, e.data)
        for e in AuditLog.objects.order_by("pk")
    ]


def assert_denied(actor, person, change=deactivate_employee):
    before = snapshot()
    with pytest.raises(AccessDenied) as denied:
        change(actor, person)
    assert (denied.value.perm, denied.value.resource) == ("employees.manage", person)
    assert snapshot() == before


# --- la baja ---


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_deactivates_the_employee_and_the_account_and_nothing_else(ana, role):
    actor = account("gestor", role)
    employee("0101", first_name="Luis", manager=ana, user=account("lperez"))
    employees, accounts, roles, _ = snapshot()

    assert deactivate_employee(actor, fresh(ana)) is True

    employees[ana.pk]["is_active"] = False
    accounts[ana.user_id]["is_active"] = False
    # Siguen los datos, el vínculo, los roles y los subordinados (FR-021, FR-022).
    assert snapshot()[:3] == (employees, accounts, roles)
    assert records() == [
        (actor.pk, "employees.deactivate", "employee", str(ana.pk), "ALLOW", OFF),
        (actor.pk, "users.update", "user", str(ana.user_id), "ALLOW", OFF),
    ]


def test_an_account_already_inactive_leaves_no_record(rh, ana):
    User.objects.filter(pk=ana.user_id).update(is_active=False)

    assert deactivate_employee(rh, fresh(ana)) is True

    assert (fresh(ana).is_active, fresh(ana.user).is_active) == (False, False)
    assert records() == [
        (rh.pk, "employees.deactivate", "employee", str(ana.pk), "ALLOW", OFF),
    ]


def test_without_account_only_the_employee_changes(rh):
    luis = employee("0101", first_name="Luis")
    accounts = snapshot()[1]

    assert deactivate_employee(rh, luis) is True

    assert fresh(luis).is_active is False
    assert snapshot()[1] == accounts
    assert records() == [
        (rh.pk, "employees.deactivate", "employee", str(luis.pk), "ALLOW", OFF),
    ]


def test_number_and_email_stay_taken(rh, ana):
    deactivate_employee(rh, ana)

    copy = Employee(employee_number=ana.employee_number, email=ana.email)
    with pytest.raises(ValidationError) as error:
        copy.validate_unique()

    assert error.value.message_dict == {
        "employee_number": ["Ya existe un empleado con ese número."],
        "email": ["Ese correo ya pertenece a otro empleado."],
    }


def test_repeating_it_writes_nothing(rh, ana):
    stale = fresh(ana)
    deactivate_employee(rh, fresh(ana))
    before = snapshot()

    assert deactivate_employee(rh, fresh(ana)) is False
    assert deactivate_employee(rh, stale) is False  # la ventana se abrió antes de la primera

    assert snapshot() == before


# --- quién no puede ---


@pytest.mark.parametrize("role", ["Empleado", "Jefe"])
def test_without_employees_manage_is_denied(ana, role):
    assert_denied(account("lector", role), ana)


@pytest.mark.parametrize("lost", ["rol", "cuenta"])
def test_a_permission_lost_after_the_request_began_is_denied(rh, ana, lost):
    assert authorize(rh, "employees.manage")  # deja los permisos cargados en la instancia
    if lost == "rol":
        set_user_roles(fresh(rh), [])
    else:
        User.objects.filter(pk=rh.pk).update(is_active=False)

    assert_denied(rh, ana)


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_nobody_deactivates_themselves(role):
    actor = account("gestor", role)
    own = employee("0101", first_name="Luis", user=actor)

    assert deactivation_block(actor, own) == SELF
    assert_denied(actor, own)


def test_only_it_deactivates_somebody_from_it(rh):
    # Decide la clave del rol, no su nombre ni las marcas de la consola.
    Role.objects.filter(system_key=Role.IT).update(name="Sistemas")
    User.objects.filter(pk=rh.pk).update(is_staff=True, is_superuser=True)
    person, other = account("tomas", "Sistemas"), account("rosa", "Sistemas")
    tomas = employee("0101", first_name="Tomás", user=person)

    assert deactivation_block(fresh(rh), tomas) == IT_ONLY
    assert_denied(fresh(rh), tomas)

    assert deactivation_block(other, tomas) is None
    assert deactivate_employee(other, tomas) is True
    assert (fresh(tomas).is_active, fresh(person).is_active) == (False, False)


def test_who_manages_can_deactivate_anybody_else(rh, ana):
    assert deactivation_block(rh, ana) is None
    # Sin cuenta no es "uno mismo", aunque quien actúa tampoco tenga empleado.
    assert deactivation_block(rh, employee("0101")) is None


def test_the_it_role_is_the_one_stored_when_confirming(rh, ana):
    """TI le dio el rol a Ana con la ventana de su baja ya abierta."""
    opened = fresh(ana)
    assert deactivation_block(rh, opened) is None
    set_user_roles(fresh(ana.user), Role.objects.filter(system_key=Role.IT))

    assert_denied(rh, opened)


# --- la cuenta o la auditoría fallan a mitad ---


@pytest.mark.parametrize("change", ["vinculada", "cambiada", "retirada"])
def test_an_account_linked_after_reading_asks_to_try_again(rh, change):
    """Se bloqueó otra cuenta: seguir dejaría activa la verdadera."""
    first, second = account("primera"), account("segunda")
    before_link, after_link = {
        "vinculada": (None, first),
        "cambiada": (first, second),
        "retirada": (first, None),
    }[change]
    opened = employee("0101", user=before_link)
    Employee.objects.filter(pk=opened.pk).update(user=after_link)
    before = snapshot()

    with pytest.raises(ValidationError) as error:
        deactivate_employee(rh, opened)

    assert error.value.messages == [
        "La cuenta de este empleado acaba de cambiar. No se guardó nada: vuelva a intentarlo."
    ]
    assert snapshot() == before


@pytest.mark.parametrize("failing", ["employees.deactivate", "users.update"])
def test_if_any_record_fails_nothing_changes(rh, ana, monkeypatch, failing):
    save = AuditLog.save

    def boom(self, *args, **kwargs):
        if self.action == failing:
            raise RuntimeError("auditoría caída")
        return save(self, *args, **kwargs)

    monkeypatch.setattr(AuditLog, "save", boom)
    before = snapshot()

    with pytest.raises(RuntimeError):
        deactivate_employee(rh, ana)

    assert snapshot() == before


# --- la reactivación (T526) ---


@pytest.fixture
def gone(ana):
    """Ana como queda tras una baja: ella y su cuenta."""
    Employee.objects.filter(pk=ana.pk).update(is_active=False)
    User.objects.filter(pk=ana.user_id).update(is_active=False)
    return fresh(ana)


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_reactivates_the_employee_and_nothing_else(gone, role):
    actor = account("gestor", role)
    employee("0101", first_name="Luis", manager=gone, user=account("lperez"))
    employees, accounts, roles, _ = snapshot()
    # La ventana pudo abrirse antes de otra edición: lo que trae no se guarda.
    gone.phone = "000"

    assert reactivate_employee(actor, gone) is True

    employees[gone.pk]["is_active"] = True
    assert accounts[gone.user_id]["is_active"] is False  # la activa TI en /admin (FR-024)
    assert snapshot()[:3] == (employees, accounts, roles)
    assert records() == [
        (actor.pk, "employees.reactivate", "employee", str(gone.pk), "ALLOW", ON),
    ]


def test_reactivates_somebody_without_account(rh):
    luis = employee("0101", first_name="Luis", is_active=False)

    assert reactivate_employee(rh, luis) is True

    assert fresh(luis).is_active is True
    assert records() == [
        (rh.pk, "employees.reactivate", "employee", str(luis.pk), "ALLOW", ON),
    ]


def test_repeating_the_reactivation_writes_nothing(rh, gone):
    stale = fresh(gone)
    reactivate_employee(rh, fresh(gone))
    before = snapshot()

    assert reactivate_employee(rh, fresh(gone)) is False
    assert reactivate_employee(rh, stale) is False  # la ventana se abrió antes de la primera

    assert snapshot() == before


@pytest.mark.parametrize("role", ["Empleado", "Jefe"])
def test_reactivating_without_employees_manage_is_denied(gone, role):
    assert_denied(account("lector", role), gone, reactivate_employee)


@pytest.mark.parametrize("lost", ["rol", "cuenta"])
def test_reactivating_after_losing_the_permission_is_denied(rh, gone, lost):
    assert authorize(rh, "employees.manage")  # deja los permisos cargados en la instancia
    if lost == "rol":
        set_user_roles(fresh(rh), [])
    else:
        User.objects.filter(pk=rh.pk).update(is_active=False)

    assert_denied(rh, gone, reactivate_employee)


def test_if_the_record_fails_the_employee_stays_out(rh, gone, monkeypatch):
    def boom(self, *args, **kwargs):
        raise RuntimeError("auditoría caída")

    monkeypatch.setattr(AuditLog, "save", boom)
    before = snapshot()

    with pytest.raises(RuntimeError):
        reactivate_employee(rh, gone)

    assert snapshot() == before
