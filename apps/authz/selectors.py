"""Lecturas de roles para la consola."""

from .models import Role, RolePermission, UserRole


def assignable_roles():
    """Roles que TI puede marcar: todos menos el base, que toda cuenta lleva siempre."""
    return Role.objects.exclude(system_key=Role.BASE).order_by("name")


def all_roles():
    """Roles para el filtro de cuentas, el base incluido."""
    return Role.objects.order_by("name")


def roles_of(user):
    return Role.objects.filter(user_roles__user=user).order_by("name")


def permissions_of(role, *, for_update=False):
    """Los permisos del rol como `{código: alcance}`, la forma que se guarda y se audita.

    Con `for_update` (dentro de una transacción) lee lo último confirmado, no una foto anterior.
    """
    rows = RolePermission.objects.filter(role=role)
    if for_update:
        rows = rows.select_for_update(of=("self",))
    return dict(rows.values_list("permission__code", "scope"))


def has_it_role(user, *, for_update=False):
    """Por `system_key`: ni el nombre del rol ni las marcas de consola deciden.

    Con `for_update` (dentro de una transacción) lee lo último confirmado y bloquea la asignación,
    no el rol, que comparten todas las cuentas.
    """
    rows = UserRole.objects.filter(user=user, role__system_key=Role.IT)
    if for_update:
        rows = rows.select_for_update(of=("self",))
    return bool(rows.values_list("pk", flat=True))
