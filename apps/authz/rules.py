"""Reglas de dominio: lista cerrada (docs/PERMISOS.md §6).

Cada regla tiene dos caras, `matches` para un registro y `query` para un listado, y las dos son
obligatorias: así `authorize()` y `scope_filter()` no pueden contestar distinto.
"""

from collections.abc import Callable
from dataclasses import dataclass

from django.db.models import Q

from .resources import RESOURCES


@dataclass(frozen=True)
class Rule:
    perm: str
    resource_type: str
    matches: Callable[..., bool]  # (user, record)
    query: Callable[..., Q]  # (user)

    def applies(self, user, perm, record):
        model = RESOURCES[self.resource_type].model
        return perm == self.perm and isinstance(record, model) and self.matches(user, record)


def _is_direct_report(user, employee):
    return user.employee_id is not None and employee.manager_id == user.employee_id


def _direct_reports(user):
    # Sin empleado no se compara: `manager_id=None` traería a quienes no tienen jefe.
    if user.employee_id is None:
        return Q(pk__in=[])
    return Q(manager_id=user.employee_id)


# C4: el jefe directo ve a sus subordinados directos.
DIRECT_MANAGER = Rule("employees.view", "employee", _is_direct_report, _direct_reports)

GRANT_RULES = [DIRECT_MANAGER]
BLOCK_RULES: list[Rule] = []  # B1 y B3 llegan con vacaciones y tickets
