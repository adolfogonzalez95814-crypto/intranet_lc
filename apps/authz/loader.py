"""Permisos efectivos de la persona, calculados en cada petición (docs/PERMISOS.md §9.3)."""

from apps.employees.models import Employee

from .models import RolePermission
from .permissions import SCOPE_RANK


def load_access(user):
    """Deja en el usuario `perms`, `employee_id` y `department_id`, con dos consultas."""
    perms = {}
    # Un alcance desconocido, escrito sin pasar por `clean()`, no da nada.
    rows = RolePermission.objects.filter(
        role__user_roles__user=user, scope__in=SCOPE_RANK
    ).values_list("permission__code", "scope")
    for code, scope in rows:
        if code not in perms or SCOPE_RANK[scope] > SCOPE_RANK[perms[code]]:
            perms[code] = scope
    employee = Employee.objects.filter(user_id=user.pk).values_list("pk", "department_id").first()
    user.employee_id, user.department_id = employee or (None, None)
    user.perms = perms


def ensure_access(user):
    """Carga solo si nadie lo hizo ya: un servicio puede recibir un usuario recién leído."""
    if not hasattr(user, "perms"):
        load_access(user)
