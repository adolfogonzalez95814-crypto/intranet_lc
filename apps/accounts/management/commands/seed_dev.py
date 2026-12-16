from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User

# Contraseñas solo de desarrollo; el comando se niega a correr con DEBUG apagado.
DEV_ACCOUNTS = (
    {"email": "ti@dev.local", "password": "Dev-Ti-1234", "is_staff": True, "is_superuser": True},
    {"email": "empleado@dev.local", "password": "Dev-Empleado-1234"},
)


class Command(BaseCommand):
    help = "Crea usuarios de prueba para desarrollo (solo con DEBUG activo)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "seed_dev solo se ejecuta con DEBUG activo; no se tocó ninguna cuenta."
            )
        for account in DEV_ACCOUNTS:
            data = dict(account)
            email, password = data.pop("email"), data.pop("password")
            if not User.objects.filter(email=email).exists():
                User.objects.create_user(email, password, **data)
                state = "creada"
            else:
                state = "ya existía"
            self.stdout.write(f"{email}  {password}  ({state})")
