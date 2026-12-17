from django.db.models import Q

from .models import Branch


def assignable_branches(current=None):
    """Sucursales que se ofrecen al asignar: las activas y, al editar, la que ya tiene."""
    condition = Q(is_active=True)
    if current is not None and current.pk is not None:
        condition |= Q(pk=current.pk)
    return Branch.objects.filter(condition)
