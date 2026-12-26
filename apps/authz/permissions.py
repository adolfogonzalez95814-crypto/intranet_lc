"""Catálogo de permisos: única fuente de verdad (docs/PERMISOS.md §3).

`sync_permissions` llena la BD a partir de aquí. Un código que no esté en este archivo no existe
para `authorize()`.
"""

from dataclasses import dataclass

OWN = "own"
DEPARTMENT = "department"
ALL = "all"

# De menor a mayor: con varios roles gana el alcance más amplio (docs/PERMISOS.md §4).
SCOPE_RANK = {OWN: 1, DEPARTMENT: 2, ALL: 3}


@dataclass(frozen=True)
class Perm:
    description: str
    scopes: tuple[str, ...]


PERMISSIONS: dict[str, Perm] = {
    "employees.view": Perm("Ver empleados", (OWN, DEPARTMENT, ALL)),
    "employees.manage": Perm(
        "Crear, editar y dar de baja empleados; cambiar departamento, sucursal y jefe", (ALL,)
    ),
    "documents.view": Perm("Ver documentos de empleados", (OWN, DEPARTMENT, ALL)),
    "documents.manage": Perm("Subir y borrar documentos de empleados", (DEPARTMENT, ALL)),
    "module.rh.access": Perm("Acceso al módulo de Recursos Humanos", (ALL,)),
    "users.view": Perm("Ver el catálogo de cuentas de acceso en la intranet", (ALL,)),
    # TI lee esta descripción en la consola al asignarlo (B6).
    "users.manage": Perm(
        "Crear y editar cuentas (usuario, empleado y roles), restablecer su contraseña, "
        "activarlas y desactivarlas en la intranet. Solo surte efecto con el rol TI",
        (ALL,),
    ),
}
