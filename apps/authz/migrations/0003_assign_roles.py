"""Roles de las cuentas que ya existían (spec 004, FR-018).

Todas reciben el rol base. El rol TI es la llave de la consola: solo lo reciben las cuentas activas
marcadas como personal y como superusuario, y las demás con alguna marca la pierden. No registra
auditoría, porque no la ejecuta una persona.

La reversa borra todas las asignaciones, también las que TI haya hecho después, y no devuelve las
marcas retiradas: no se guardan en ningún sitio y para recuperarlas está el respaldo previo.
"""

from django.db import migrations
from django.db.models import Q


def assign(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    Role = apps.get_model("authz", "Role")
    UserRole = apps.get_model("authz", "UserRole")

    def give(system_key, users):
        role = Role.objects.get(system_key=system_key)
        # Una BD de desarrollo puede traer asignaciones hechas antes de migrar.
        UserRole.objects.bulk_create(
            (UserRole(user_id=pk, role=role) for pk in users.values_list("pk", flat=True)),
            ignore_conflicts=True,
        )

    qualifies = Q(is_active=True, is_staff=True, is_superuser=True)
    it_users = User.objects.filter(qualifies)
    give("base", User.objects.all())
    # También se retira a quien lo tuviera de antes sin cumplir: el rol y las marcas van juntos.
    UserRole.objects.filter(role__system_key="it").exclude(user__in=it_users).delete()
    give("it", it_users)

    losing = User.objects.filter(Q(is_staff=True) | Q(is_superuser=True)).exclude(qualifies)
    usernames = sorted(losing.values_list("username", flat=True))
    losing.update(is_staff=False, is_superuser=False)
    messages = []
    if usernames:
        messages.append(f"Sin acceso a la consola: {', '.join(usernames)}")
    if User.objects.exists() and not it_users.exists():
        messages.append("Ninguna cuenta recibió el rol TI: cree una con createsuperuser.")
    if messages:
        # `migrate` deja su línea abierta ("Applying …"): se empieza en otra para que se lea.
        print("", *messages, sep="\n")


def unassign(apps, schema_editor):
    apps.get_model("authz", "UserRole").objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("authz", "0002_initial_roles")]

    operations = [migrations.RunPython(assign, unassign)]
