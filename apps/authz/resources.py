"""Recursos protegidos: su campo dueño y su campo departamento (docs/PERMISOS.md §4).

`authorize()` y `scope_filter()` leen de aquí, para que el alcance signifique lo mismo en ambos.
"""

from dataclasses import dataclass

from django.db import models

from apps.accounts.models import User
from apps.documents.models import EquipmentType
from apps.employees.models import Employee


@dataclass(frozen=True)
class Resource:
    model: type[models.Model]
    owner_field: str | None  # `None`: no es de nadie; el alcance propio no lo alcanza
    department_field: str | None  # `None`: el recurso no tiene departamento


RESOURCES = {
    "employee": Resource(Employee, "user_id", "department_id"),
    "user": Resource(User, "pk", None),
    # Una plantilla vale para todos los empleados: solo la alcanza *todos* (research R3 de la 007).
    "equipment_type": Resource(EquipmentType, None, None),
}


def describe(record):
    """Dueño y departamento de un registro. Un tipo sin declarar es un error de programación."""
    for resource in RESOURCES.values():
        if isinstance(record, resource.model):
            owner, department = resource.owner_field, resource.department_field
            return (
                getattr(record, owner) if owner else None,
                getattr(record, department) if department else None,
            )
    raise TypeError(f"Recurso sin declarar: {type(record).__name__}")
