"""Única función de decisión de acceso (docs/PERMISOS.md §5)."""

import logging

from django.core.exceptions import PermissionDenied

from . import rules
from .loader import ensure_access
from .permissions import ALL, DEPARTMENT, PERMISSIONS
from .resources import describe

logger = logging.getLogger(__name__)


class AccessDenied(PermissionDenied):
    """Denegación de la intranet: lleva qué se pidió, para poder registrarla (research R6)."""

    def __init__(self, perm, resource=None):
        super().__init__(perm)
        self.perm = perm
        self.resource = resource


def require(user, perm, resource=None):
    """Como `authorize()`, pero detiene la petición: responde la 403 de siempre."""
    if not authorize(user, perm, resource):
        raise AccessDenied(perm, resource)


def authorize(user, perm, resource=None):
    """Indica si `user` puede usar `perm`, en general o sobre un registro.

    El orden de los pasos es el de §5 y no se cambia. No mira las marcas de la consola ni los
    nombres de rol.
    """
    if user is None or not user.is_active:  # 1
        return False
    if perm not in PERMISSIONS:  # 2
        logger.error("Permiso fuera del catálogo: %s", perm)
        return False
    ensure_access(user)
    if any(rule.applies(user, perm, resource) for rule in rules.BLOCK_RULES):  # 3
        return False
    if any(rule.applies(user, perm, resource) for rule in rules.GRANT_RULES):  # 4
        return True
    scope = user.perms.get(perm)  # 5
    if scope is None:  # 6
        return False
    if resource is None:  # 7
        return True
    if scope == ALL:  # 8
        return True
    owner_id, department_id = describe(resource)
    if (
        scope == DEPARTMENT
        and user.department_id is not None
        and department_id == user.department_id
    ):  # 9
        return True
    # 10: aquí el alcance ya solo puede ser propio o departamento. Lo que no tiene dueño no es de
    # nadie, tampoco de un usuario sin guardar.
    if owner_id is not None and owner_id == user.pk:
        return True
    return False  # 11
