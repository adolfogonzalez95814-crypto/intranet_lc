"""Recursos protegidos: su campo dueño y su campo departamento (docs/PERMISOS.md §4).

`authorize()` y `scope_filter()` leen de aquí, para que el alcance signifique lo mismo en ambos.
"""

from dataclasses import dataclass

from django.db import models

from apps.employees.models import Employee


@dataclass(frozen=True)
class Resource:
    model: type[models.Model]
    owner_field: str
    department_field: str


RESOURCES = {"employee": Resource(Employee, "user_id", "department_id")}


def describe(record):
    """Dueño y departamento de un registro. Un tipo sin declarar es un error de programación."""
    for resource in RESOURCES.values():
        if isinstance(record, resource.model):
            return getattr(record, resource.owner_field), getattr(record, resource.department_field)
    raise TypeError(f"Recurso sin declarar: {type(record).__name__}")
