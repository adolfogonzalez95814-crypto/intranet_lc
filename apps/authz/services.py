"""Escrituras de permisos y roles."""

from django.db import transaction

from .models import Permission, Role, RolePermission
from .permissions import PERMISSIONS, SCOPE_RANK


@transaction.atomic
def sync_catalog():
    """Deja la BD igual al catálogo y da al rol TI todos los permisos (FR-004).

    No toca los demás roles, salvo que pierden los permisos retirados. Devuelve los códigos que
    retiró.
    """
    retired = Permission.objects.exclude(code__in=PERMISSIONS)
    retired_codes = list(retired.values_list("code", flat=True))
    retired.delete()

    it_role = Role.objects.get(system_key=Role.IT)
    for code, perm in PERMISSIONS.items():
        permission, _ = Permission.objects.update_or_create(
            code=code, defaults={"description": perm.description}
        )
        RolePermission.objects.update_or_create(
            role=it_role,
            permission=permission,
            defaults={"scope": max(perm.scopes, key=SCOPE_RANK.get)},
        )
    return retired_codes
