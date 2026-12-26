"""El permiso para administrar cuentas en la intranet (spec 006, FR-026 y FR-028; research R1).

Crea `users.manage` y se lo da al rol TI, reconocido por su clave. Si `sync_permissions` ya lo hizo,
no cambia nada. No toca otros roles, cuentas ni vínculos, y no registra auditoría, porque no la
ejecuta una persona. Los valores van escritos aquí, como en la 0002.

La reversa borra el permiso y todas sus asignaciones, también las que TI haya hecho a mano.
"""

from django.db import migrations

CODE = "users.manage"
DESCRIPTION = (
    "Crear y editar cuentas (usuario, empleado y roles), restablecer su contraseña, "
    "activarlas y desactivarlas en la intranet. Solo surte efecto con el rol TI"
)


def add_permission(apps, schema_editor):
    db = schema_editor.connection.alias
    permissions = apps.get_model("authz", "Permission").objects.using(db)
    permission, _ = permissions.get_or_create(code=CODE, defaults={"description": DESCRIPTION})
    role = apps.get_model("authz", "Role").objects.using(db).filter(system_key="it").first()
    if role:  # una BD vaciada no tiene a quién darlo
        apps.get_model("authz", "RolePermission").objects.using(db).get_or_create(
            role=role, permission=permission, defaults={"scope": "all"}
        )


def remove_permission(apps, schema_editor):
    """Las asignaciones se borran en cascada."""
    db = schema_editor.connection.alias
    apps.get_model("authz", "Permission").objects.using(db).filter(code=CODE).delete()


class Migration(migrations.Migration):
    dependencies = [("authz", "0004_directory_for_everyone")]

    operations = [migrations.RunPython(add_permission, remove_permission)]
