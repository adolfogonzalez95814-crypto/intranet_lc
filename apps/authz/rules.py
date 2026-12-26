"""Reglas de dominio: lista cerrada (docs/PERMISOS.md §6).

Cada regla tiene dos caras, `matches` para un registro y `query` para un listado, y las dos son
obligatorias: así `authorize()` y `scope_filter()` no pueden contestar distinto.
"""

from collections.abc import Callable
from dataclasses import dataclass

from django.db.models import Q

from .resources import RESOURCES

# No se usa `Q()` para "todo": al unirlo con `|` a otra condición desaparece.
NOTHING = Q(pk__in=[])
EVERYTHING = Q(pk__isnull=False)


@dataclass(frozen=True)
class Rule:
    perm: str
    # `None`: vale para cualquier registro y también sin ninguno, como preguntan `@require_perm` y
    # `{% if_can %}` (research R2 de la 006).
    resource_type: str | None
    matches: Callable[..., bool]  # (user, record)
    query: Callable[..., Q]  # (user)

    def applies(self, user, perm, record):
        if perm != self.perm:
            return False
        if self.resource_type is not None and not isinstance(
            record, RESOURCES[self.resource_type].model
        ):
            return False
        return self.matches(user, record)

    def covers(self, perm, resource_type):
        """Si la regla actúa en un listado de ese permiso y ese recurso."""
        return perm == self.perm and self.resource_type in (None, resource_type)


def _is_direct_report(user, employee):
    return user.employee_id is not None and employee.manager_id == user.employee_id


def _direct_reports(user):
    # Sin empleado no se compara: `manager_id=None` traería a quienes no tienen jefe.
    if user.employee_id is None:
        return NOTHING
    return Q(manager_id=user.employee_id)


# C4: el jefe directo ve a sus subordinados directos.
DIRECT_MANAGER = Rule("employees.view", "employee", _is_direct_report, _direct_reports)

GRANT_RULES = [DIRECT_MANAGER]

# B6: solo quien tiene el rol TI administra cuentas, aunque otro rol reciba el permiso.
ONLY_IT_MANAGES_ACCOUNTS = Rule(
    "users.manage",
    None,
    lambda user, record: not user.is_it,
    lambda user: NOTHING if user.is_it else EVERYTHING,
)

BLOCK_RULES = [ONLY_IT_MANAGES_ACCOUNTS]  # B1 y B3 llegan con vacaciones y tickets
