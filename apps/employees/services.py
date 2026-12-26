from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.accounts.services import deactivate_account, lock_accounts
from apps.audit.services import audit_changes, audit_values, log_event
from apps.authz.authorize import AccessDenied, require
from apps.authz.selectors import has_it_role

from .models import Employee
from .selectors import lock_employees

# El vínculo con el usuario no se audita aquí: lo audita `users.create/update` (FR-030).
AUDITED_FIELDS = (
    "employee_number",
    "first_name",
    "last_name",
    "position",
    "email",
    "phone",
    "birth_date",
    "hire_date",
    "department",
    "branch",
    "manager",
    "is_active",
)
# Lo que escribe una edición. El estado queda fuera: solo lo cambian la baja y la reactivación, y
# un formulario con datos viejos no debe deshacerlas.
EDITED_FIELDS = tuple(field for field in AUDITED_FIELDS if field != "is_active")


def save_employee(actor, employee):
    """Guarda el empleado y su evento de auditoría juntos o ninguno (FR-030, FR-032).

    Alta → `employees.create` con los valores; edición → `employees.update` solo si cambió un
    campo, con el valor anterior y el nuevo de cada uno. La edición no escribe `user` (el vínculo
    decide lo que ve una persona y solo se cambia desde la cuenta) ni `is_active`.

    Exige `employees.manage` (005 FR-027) y, si no, lanza `AccessDenied`. Un número o correo
    registrado un instante antes, o un jefe que ahora formaría un ciclo, salen como
    `ValidationError` de su campo (FR-013).
    """
    try:
        with transaction.atomic():
            # Primero la cuenta y después el empleado, como `accounts.services.update_user`: la
            # auditoría bloquea la fila de quien actúa y en otro orden habría interbloqueo.
            # Se decide con esta lectura: `actor` puede traer permisos de antes del bloqueo.
            account = get_user_model().objects.select_for_update().get(pk=actor.pk)
            if employee.pk is None:
                require(account, "employees.manage", employee)
                employee.save()
                log_event(
                    actor,
                    "employees.create",
                    "employee",
                    employee.pk,
                    "ALLOW",
                    {"values": audit_values(employee, AUDITED_FIELDS)},
                )
                return employee
            # MySQL bloquea también al jefe al guardarlo: se piden los dos juntos, en orden.
            stored = lock_employees([employee.pk, employee.manager_id])[employee.pk]
            # Sobre lo guardado: la instancia editada ya puede traer otro departamento.
            require(account, "employees.manage", stored)
            # El formulario ya lo miró, pero otra persona pudo cambiar a ese jefe después.
            if employee.manager_id != stored.manager_id and (error := employee.manager_error()):
                raise ValidationError({"manager": error})
            before = audit_values(stored, EDITED_FIELDS)
            employee.save(update_fields=EDITED_FIELDS)
            changes = audit_changes(before, audit_values(employee, EDITED_FIELDS))
            if changes:
                log_event(
                    actor,
                    "employees.update",
                    "employee",
                    employee.pk,
                    "ALLOW",
                    {"changes": changes},
                )
            return employee
    except IntegrityError:
        # Ya fuera de la transacción deshecha, se ve la fila que ganó: su mensaje va bajo el
        # campo. Si el choque es por otra causa, sigue siendo el error original.
        employee.validate_unique()
        raise


def deactivation_block(actor, employee):
    """Por qué `actor` no puede dar de baja a `employee`, o `None` si puede (005 FR-020).

    Son las reglas B4 y B5 de `docs/PERMISOS.md` §6.1. Solo niegan: el permiso lo decide
    `authorize()`. La ventana las usa para explicarlo y el servicio para negarlo.
    """
    if employee.user_id is None:
        return None
    if employee.user_id == actor.pk:
        return "No puedes darte de baja a ti mismo."
    if has_it_role(employee.user) and not has_it_role(actor):
        return "Solo una persona de TI puede dar de baja a otra persona de TI."
    return None


def _save_state(actor, employee, active):
    """Guarda el estado, ya decidido y con la fila bloqueada, y su registro."""
    employee.is_active = active
    employee.save(update_fields=["is_active"])
    action = "employees.reactivate" if active else "employees.deactivate"
    changes = {"is_active": {"old": not active, "new": active}}
    log_event(actor, action, "employee", employee.pk, "ALLOW", {"changes": changes})


def deactivate_employee(actor, employee):
    """Da de baja al empleado y desactiva su cuenta, con sus registros: todo o nada (005 FR-019).

    Devuelve `False`, sin escribir, si ya estaba dado de baja. `AccessDenied` sin
    `employees.manage` o si lo impide `deactivation_block`. `ValidationError` si su cuenta cambió
    después de leer `employee`: la que se bloqueó no es la que habría que desactivar.

    Quitar a una persona de TI exige a otra de TI activa y bloqueada, así que nunca quedan sin
    ninguna, tampoco si dos se dan de baja a la vez (FR-020, SC-008).
    """
    with transaction.atomic():
        # Cuentas por id y después el empleado, como `save_employee` y `accounts.update_user`.
        locked = lock_accounts([actor.pk, employee.user_id])
        stored = Employee.objects.select_for_update().get(pk=employee.pk)
        if stored.user_id != employee.user_id:
            raise ValidationError(
                "La cuenta de este empleado acaba de cambiar. No se guardó nada: vuelva a "
                "intentarlo."
            )
        # Se decide con la cuenta recién leída: `actor` puede traer permisos de antes del bloqueo.
        account = locked[actor.pk]
        require(account, "employees.manage", stored)
        if deactivation_block(account, stored) is not None:
            raise AccessDenied("employees.manage", stored)
        if not stored.is_active:
            return False

        _save_state(actor, stored, active=False)
        target = locked.get(stored.user_id)
        if target is not None and target.is_active:
            deactivate_account(actor, target)
        return True


def reactivate_employee(actor, employee):
    """Devuelve al empleado al directorio, con su registro: ambos o ninguno (005 FR-024).

    No toca su cuenta: la activa TI en `/admin`. Devuelve `False`, sin escribir, si ya estaba
    activo. `AccessDenied` sin `employees.manage`.
    """
    with transaction.atomic():
        # Quien actúa y después el empleado, y se decide con lo recién leído, como en la baja.
        account = lock_accounts([actor.pk])[actor.pk]
        stored = Employee.objects.select_for_update().get(pk=employee.pk)
        require(account, "employees.manage", stored)
        if stored.is_active:
            return False
        _save_state(actor, stored, active=True)
        return True
