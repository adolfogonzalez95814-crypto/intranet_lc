from django.core.management.base import BaseCommand

from apps.authz.permissions import PERMISSIONS
from apps.authz.services import sync_catalog


class Command(BaseCommand):
    help = "Iguala los permisos de la BD al catálogo y da al rol TI todos (en cada despliegue)."

    def handle(self, *args, **options):
        retired = ", ".join(sync_catalog()) or "ninguno"
        self.stdout.write(f"Permisos en el catálogo: {len(PERMISSIONS)}. Retirados: {retired}.")
