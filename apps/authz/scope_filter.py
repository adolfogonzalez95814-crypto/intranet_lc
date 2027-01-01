"""Traduce la decisión de `authorize()` a un `Q` para los listados (docs/PERMISOS.md §9.5)."""

import logging

from django.db.models import Q

from . import rules
from .loader import ensure_access
from .permissions import ALL, DEPARTMENT, OWN, PERMISSIONS
from .resources import RESOURCES
from .rules import EVERYTHING, NOTHING

logger = logging.getLogger(__name__)


def scope_filter(user, perm, resource_type):
    """Registros de `resource_type` sobre los que `user` puede usar `perm`."""
    if user is None or not user.is_active:
        return NOTHING
    if perm not in PERMISSIONS:
        logger.error("Permiso fuera del catálogo: %s", perm)
        return NOTHING
    ensure_access(user)
    resource = RESOURCES[resource_type]

    allowed = NOTHING
    scope = user.perms.get(perm)
    if scope == ALL:
        allowed = EVERYTHING
    else:
        # Sin campo de departamento (las cuentas), ese alcance no da más que el propio.
        if scope == DEPARTMENT and resource.department_field and user.department_id is not None:
            allowed |= Q(**{resource.department_field: user.department_id})
        # Un recurso sin dueño (los tipos de equipo) no tiene parte propia.
        if scope in (OWN, DEPARTMENT) and resource.owner_field:
            allowed |= Q(**{resource.owner_field: user.pk})

    # Mismo orden que `authorize`: las concesiones no dependen del alcance y el bloqueo gana.
    for rule in rules.GRANT_RULES:
        if rule.covers(perm, resource_type):
            allowed |= rule.query(user)
    for rule in rules.BLOCK_RULES:
        if rule.covers(perm, resource_type):
            allowed &= ~rule.query(user)
    return allowed
