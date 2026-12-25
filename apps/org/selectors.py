from django.db.models import Q

from .models import Branch, Department


def all_departments():
    """Departamentos para los filtros del directorio."""
    return Department.objects.order_by("name")


def all_branches():
    """Sucursales para los filtros, inactivas incluidas: todavía pueden tener empleados."""
    return Branch.objects.order_by("name")


def assignable_branches(current=None):
    """Sucursales que se ofrecen al asignar: las activas y, al editar, la que ya tiene."""
    condition = Q(is_active=True)
    if current is not None and current.pk is not None:
        condition |= Q(pk=current.pk)
    return Branch.objects.filter(condition)
