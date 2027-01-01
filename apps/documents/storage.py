"""Almacenamiento privado de expedientes (research R6): en disco y sin direcciones."""

import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage, storages


class PrivateStorage(FileSystemStorage):
    """Los archivos solo se entregan desde una vista que comprueba el permiso (FR-039).

    La carpeta se lee en cada uso: los campos de los modelos guardan esta instancia al arrancar,
    y así las pruebas pueden apuntarla a una carpeta temporal.
    """

    @property
    def base_location(self):
        return settings.PRIVATE_MEDIA_ROOT

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    def url(self, name):
        # Sin `base_url`, Django usaría `MEDIA_URL` y daría una dirección igualmente.
        raise ValueError("Los archivos privados no tienen dirección.")


def private_storage():
    """Para los campos de archivo: así la migración no fija la carpeta de un equipo."""
    return storages["private"]
