"""Permisos efectivos de la persona, calculados en cada petición (docs/PERMISOS.md §9.3)."""

from apps.accounts.models import join_name
from apps.employees.models import Employee

from .models import Role
from .permissions import SCOPE_RANK


def load_access(user):
    """Deja en el usuario sus permisos, sus roles y su empleado, con dos consultas.

    Son `perms`, `is_it`, `role_label`, `employee_id`, `department_id` y `employee_name`.
    """
    perms, roles = {}, {}
    # Se parte de los roles para que uno sin permisos también salga en la etiqueta.
    rows = (
        Role.objects.filter(user_roles__user=user)
        .order_by("name")
        .values_list(
            "name",
            "system_key",
            "role_permissions__permission__code",
            "role_permissions__scope",
        )
    )
    for name, system_key, code, scope in rows:
        roles[name] = system_key
        # Un alcance desconocido, escrito sin pasar por `clean()`, no da nada.
        if scope in SCOPE_RANK and (
            code not in perms or SCOPE_RANK[scope] > SCOPE_RANK[perms[code]]
        ):
            perms[code] = scope
    employee = (
        Employee.objects.filter(user_id=user.pk)
        .values_list("pk", "department_id", "first_name", "last_name")
        .first()
    )
    user.employee_id, user.department_id = employee[:2] if employee else (None, None)
    # `None` sin empleado; lo lee `User.display_name` (006 FR-032).
    user.employee_name = join_name(*employee[2:]) if employee else None
    user.perms = perms
    # Por la clave, no por el nombre ni por las marcas de la consola. Solo lo mira una regla de §6.
    user.is_it = Role.IT in roles.values()
    user.role_label = role_label(roles)


def role_label(roles):
    """Lo que se lee bajo el nombre (FR-025); `authorize()` no lo mira.

    `roles` es `{nombre: system_key}`, en el orden en que se muestran.
    El rol base solo se muestra si es el único. Se reconoce por su clave, no por su nombre.
    """
    others = [name for name, system_key in roles.items() if system_key != Role.BASE]
    return " · ".join(others or roles) or "Sin rol"


def ensure_access(user):
    """Carga solo si nadie lo hizo ya: un servicio puede recibir un usuario recién leído."""
    if not hasattr(user, "perms"):
        load_access(user)
