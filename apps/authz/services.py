"""Escrituras de permisos y roles."""

import logging

from django.db import transaction

from apps.audit.services import log_event

from .models import Permission, Role, RolePermission, UserRole
from .permissions import PERMISSIONS, SCOPE_RANK

logger = logging.getLogger(__name__)


def log_denied(request, denied):
    """Deja en la auditoría una escritura denegada (FR-028), sin nada de lo que se envió.

    Si no se puede escribir, queda el error técnico: la petición sigue denegada.
    """
    if denied.resource is None:
        entity, entity_id = "endpoint", request.resolver_match.view_name
    else:
        entity, entity_id = denied.resource._meta.model_name, denied.resource.pk
    try:
        log_event(
            request.user,
            denied.perm,
            entity,
            str(entity_id)[:64],  # una ruta puede pasar del largo de la columna
            result="DENY",
            # `path` no lleva la cadena de consulta.
            data={"permission": denied.perm, "method": request.method, "path": request.path},
        )
    except Exception:
        logger.exception("No se pudo auditar la denegación de %s", denied.perm)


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


@transaction.atomic
def set_user_roles(user, roles):
    """Reemplaza los roles de la cuenta y deriva de ellos el acceso a la consola (FR-022).

    El rol base va siempre. Es la única escritura de `UserRole` fuera de las migraciones, para que
    el rol TI y las marcas `is_staff` e `is_superuser` no puedan separarse.
    """
    wanted = {Role.objects.get(system_key=Role.BASE), *roles}
    UserRole.objects.filter(user=user).delete()
    UserRole.objects.bulk_create(UserRole(user=user, role=role) for role in wanted)

    is_it = any(role.system_key == Role.IT for role in wanted)
    user._meta.model.objects.filter(pk=user.pk).update(is_staff=is_it, is_superuser=is_it)
    user.refresh_from_db(fields=["is_staff", "is_superuser"])
    if hasattr(user, "perms"):
        del user.perms  # los permisos ya cargados son los de antes
