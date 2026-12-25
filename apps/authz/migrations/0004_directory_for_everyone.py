"""El directorio es para todos (spec 005, FR-028 a FR-030; research R1).

El rol base pasa a ver a todos los empleados y deja de ver sus documentos. Cada dato cambia solo si
sigue con el valor que cargó la 0002: lo que TI ajustó a mano se respeta. No registra auditoría,
porque no la ejecuta una persona.

La reversa devuelve los valores de la 004 sin distinguir los ajustes de TI: sirve para deshacer un
despliegue, no para conservarlos.
"""

from django.db import migrations

OLD_DESCRIPTION = "Rol base de todas las cuentas: ve su propio registro y sus documentos"
NEW_DESCRIPTION = "Rol base de todas las cuentas: ve el directorio de empleados"


def _base_role(apps, db):
    """El rol base y sus permisos por código; `None` si la BD se vació."""
    Role = apps.get_model("authz", "Role")
    RolePermission = apps.get_model("authz", "RolePermission")
    role = Role.objects.using(db).filter(system_key="base").first()

    def grants(code):
        return RolePermission.objects.using(db).filter(role=role, permission__code=code)

    return role, grants


def _describe(apps, db, current, new):
    roles = apps.get_model("authz", "Role").objects.using(db)
    roles.filter(system_key="base", description=current).update(description=new)


def open_directory(apps, schema_editor):
    db = schema_editor.connection.alias
    _, grants = _base_role(apps, db)
    grants("employees.view").filter(scope="own").update(scope="all")
    grants("documents.view").filter(scope="own").delete()
    _describe(apps, db, OLD_DESCRIPTION, NEW_DESCRIPTION)


def close_directory(apps, schema_editor):
    db = schema_editor.connection.alias
    role, grants = _base_role(apps, db)
    grants("employees.view").filter(scope="all").update(scope="own")
    permissions = apps.get_model("authz", "Permission").objects.using(db)
    documents = permissions.filter(code="documents.view").first()
    if role and documents:
        apps.get_model("authz", "RolePermission").objects.using(db).get_or_create(
            role=role, permission=documents, defaults={"scope": "own"}
        )
    _describe(apps, db, NEW_DESCRIPTION, OLD_DESCRIPTION)


class Migration(migrations.Migration):
    dependencies = [("authz", "0003_assign_roles")]

    operations = [migrations.RunPython(open_directory, close_directory)]
