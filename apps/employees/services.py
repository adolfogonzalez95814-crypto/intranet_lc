from django.db import transaction

from apps.audit.services import audit_changes, audit_values, log_event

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


def save_employee(actor, employee):
    """Guarda el empleado y su evento de auditoría juntos o ninguno (FR-030, FR-032).

    Alta → `employees.create` con los valores; edición → `employees.update` solo si cambió un
    campo auditado, con el valor anterior y el nuevo de cada uno.
    """
    with transaction.atomic():
        if employee.pk is None:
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
        before = audit_values(stored, AUDITED_FIELDS)
        employee.save()
        changes = audit_changes(before, audit_values(employee, AUDITED_FIELDS))
        if changes:
            log_event(
                actor, "employees.update", "employee", employee.pk, "ALLOW", {"changes": changes}
            )
        return employee
