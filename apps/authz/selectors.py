"""Lecturas de roles para la consola."""

from .models import Role, UserRole


def assignable_roles():
    """Roles que TI puede marcar: todos menos el base, que toda cuenta lleva siempre."""
    return Role.objects.exclude(system_key=Role.BASE).order_by("name")


def roles_of(user):
    return Role.objects.filter(user_roles__user=user).order_by("name")


def has_it_role(user):
    """Por `system_key`: ni el nombre del rol ni las marcas de consola deciden."""
    return UserRole.objects.filter(user=user, role__system_key=Role.IT).exists()
