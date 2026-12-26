"""Recursos protegidos: su campo dueño y su campo departamento (docs/PERMISOS.md §4).

`authorize()` y `scope_filter()` leen de aquí, para que el alcance signifique lo mismo en ambos.
"""

from dataclasses import dataclass

from django.db import models

from apps.accounts.models import User
from apps.employees.models import Employee


@dataclass(frozen=True)
class Resource:
    model: type[models.Model]
    owner_field: str
    department_field: str | None  # `None`: el recurso no tiene departamento


RESOURCES = {
    "employee": Resource(Employee, "user_id", "department_id"),
    "user": Resource(User, "pk", None),
}


def describe(record):
    """Dueño y departamento de un registro. Un tipo sin declarar es un error de programación."""
    for resource in RESOURCES.values():
        if isinstance(record, resource.model):
            field = resource.department_field
            department_id = getattr(record, field) if field else None
            return getattr(record, resource.owner_field), department_id
    raise TypeError(f"Recurso sin declarar: {type(record).__name__}")
