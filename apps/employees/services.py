from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from apps.audit.services import audit_changes, audit_values, log_event
from apps.authz.authorize import require

from .models import Employee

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
    registrado un instante antes sale como `ValidationError` de su campo (FR-013).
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
            stored = Employee.objects.select_for_update().get(pk=employee.pk)
            # Sobre lo guardado: la instancia editada ya puede traer otro departamento.
            require(account, "employees.manage", stored)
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
