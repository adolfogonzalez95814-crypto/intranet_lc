from django.db.models import Q

from .models import Employee


def manager_chain_ids(employee):
    """Ids desde `employee` hacia arriba por jefe directo (él mismo primero).

    Se corta si se repite un id, así un ciclo ya guardado no cuelga el recorrido.
    """
    chain = []
    current_id = employee.pk if employee is not None else None
    while current_id is not None and current_id not in chain:
        chain.append(current_id)
        manager_ids = Employee.objects.filter(pk=current_id).values_list("manager_id", flat=True)
        current_id = manager_ids.first()
    return chain


def managers_with_subordinates():
    """Empleados que son jefe directo de al menos otro empleado."""
    return Employee.objects.filter(subordinates__isnull=False).distinct()


def linkable_employees(user=None):
    """Empleados que se pueden vincular a `user`: los que no tienen usuario y, al editar, el
    actual (FR-016, research R7). Ordenados por apellidos y nombre."""
    available = Q(user__isnull=True)
    if user is not None and user.pk is not None:
        available |= Q(user=user)
    return Employee.objects.filter(available).order_by("last_name", "first_name")
