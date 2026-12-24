"""Permisos y roles iniciales (spec 004, FR-001 y FR-003).

Los valores van escritos aquí y no se importan del catálogo, que cambia con el tiempo: esta
migración describe el punto de partida. Después manda `sync_permissions`.
"""

from django.db import migrations

PERMISSIONS = {
    "employees.view": "Ver empleados",
    "employees.manage": (
        "Crear, editar y dar de baja empleados; cambiar departamento, sucursal y jefe"
    ),
    "documents.view": "Ver documentos de empleados",
    "documents.manage": "Subir y borrar documentos de empleados",
    "module.rh.access": "Acceso al módulo de Recursos Humanos",
    "users.view": "Ver el catálogo de cuentas de acceso en la intranet",
}

# (nombre, clave de sistema, descripción, {permiso: alcance})
ROLES = [
    (
        "Empleado",
        "base",
        "Rol base de todas las cuentas: ve su propio registro y sus documentos",
        {"employees.view": "own", "documents.view": "own"},
    ),
    (
        "Jefe",
        None,
        "Ve a los empleados de su departamento",
        {"employees.view": "department"},
    ),
    (
        "RH",
        None,
        "Administra los empleados y los documentos de toda la empresa",
        {
            "employees.view": "all",
            "employees.manage": "all",
            "documents.view": "all",
            "documents.manage": "all",
            "module.rh.access": "all",
        },
    ),
    (
        "TI",
        "it",
        "Tiene todos los permisos y entra a la consola de administración",
        {
            "employees.view": "all",
            "employees.manage": "all",
            "documents.view": "all",
            "documents.manage": "all",
            "module.rh.access": "all",
            "users.view": "all",
        },
    ),
]


def load(apps, schema_editor):
    Permission = apps.get_model("authz", "Permission")
    Role = apps.get_model("authz", "Role")
    RolePermission = apps.get_model("authz", "RolePermission")

    permissions = {
        code: Permission.objects.create(code=code, description=description)
        for code, description in PERMISSIONS.items()
    }
    for name, system_key, description, scopes in ROLES:
        role = Role.objects.create(name=name, system_key=system_key, description=description)
        RolePermission.objects.bulk_create(
            RolePermission(role=role, permission=permissions[code], scope=scope)
            for code, scope in scopes.items()
        )


def unload(apps, schema_editor):
    """Deja las tablas vacías, como al crearlas, para poder volver a cargar."""
    for name in ("UserRole", "RolePermission", "Role", "Permission"):
        apps.get_model("authz", name).objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("authz", "0001_initial")]

    operations = [migrations.RunPython(load, unload)]
