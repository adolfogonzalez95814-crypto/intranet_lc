from django.db import transaction

from apps.audit.services import audit_changes, audit_values, log_event

from .models import Branch, Department

DEPARTMENT_FIELDS = ("name", "receives_tickets")
BRANCH_FIELDS = ("name", "is_active")


def save_department(actor, department):
    """Guarda el departamento y su evento de auditoría juntos o ninguno (FR-029, FR-032).

    Alta → `departments.create` con los valores; edición → `departments.update` solo si cambió
    un campo auditado, con el valor anterior y el nuevo.
    """
    with transaction.atomic():
        if department.pk is None:
            department.save()
            log_event(
                actor,
                "departments.create",
                "department",
                department.pk,
                "ALLOW",
                {"values": audit_values(department, DEPARTMENT_FIELDS)},
            )
            return department
        stored = Department.objects.select_for_update().get(pk=department.pk)
        before = audit_values(stored, DEPARTMENT_FIELDS)
        department.save()
        changes = audit_changes(before, audit_values(department, DEPARTMENT_FIELDS))
        if changes:
            log_event(
                actor,
                "departments.update",
                "department",
                department.pk,
                "ALLOW",
                {"changes": changes},
            )
        return department


def save_branch(actor, branch):
    """Guarda la sucursal y su evento de auditoría juntos o ninguno (FR-029, FR-032).

    Alta → `branches.create` con los valores; edición → `branches.update` solo si cambió
    un campo auditado, con el valor anterior y el nuevo.
    """
    with transaction.atomic():
        if branch.pk is None:
            branch.save()
            log_event(
                actor,
                "branches.create",
                "branch",
                branch.pk,
                "ALLOW",
                {"values": audit_values(branch, BRANCH_FIELDS)},
            )
            return branch
        stored = Branch.objects.select_for_update().get(pk=branch.pk)
        before = audit_values(stored, BRANCH_FIELDS)
        branch.save()
        changes = audit_changes(before, audit_values(branch, BRANCH_FIELDS))
        if changes:
            log_event(
                actor,
                "branches.update",
                "branch",
                branch.pk,
                "ALLOW",
                {"changes": changes},
            )
        return branch
