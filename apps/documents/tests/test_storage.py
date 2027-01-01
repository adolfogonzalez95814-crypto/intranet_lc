"""Almacenamiento privado: sin direcciones públicas (FR-039; research R6)."""

import os
import re
import stat
from pathlib import Path

import pytest
from django.conf import global_settings, settings
from django.contrib.staticfiles import finders
from django.core.files.base import ContentFile
from django.core.files.storage import storages

from apps.accounts.models import User


def stored():
    return storages["private"].save("documents/prueba.pdf", ContentFile(b"%PDF-1.4"))


def test_every_test_writes_to_its_own_temporary_folder(tmp_path):
    path = Path(storages["private"].path(stored()))
    assert path.is_relative_to(tmp_path)
    assert path.read_bytes() == b"%PDF-1.4"


def test_a_private_file_has_no_address():
    with pytest.raises(ValueError):
        storages["private"].url(stored())


@pytest.mark.django_db
def test_no_route_serves_the_folder(client):
    name = stored()
    client.force_login(User.objects.create_user("ana"))
    folder = Path(settings.PRIVATE_MEDIA_ROOT).name
    for prefix in ("", "media/", "static/", "expedientes/", f"{folder}/", "private_media/"):
        assert client.get(f"/{prefix}{name}").status_code == 404, prefix


@pytest.mark.django_db
def test_pages_still_load_their_static_files(client):
    # Definir STORAGES sustituye los valores de Django: los otros dos siguen igual.
    for alias in ("default", "staticfiles"):
        assert settings.STORAGES[alias] == global_settings.STORAGES[alias]
    page = client.get("/cuenta/login/").content.decode()
    addresses = re.findall(r'(?:href|src)="/static/([^"]+)"', page)
    assert addresses
    assert all(finders.find(address) for address in addresses)


@pytest.mark.skipif(os.name == "nt", reason="Windows no tiene estos permisos")
def test_only_the_application_reads_the_folder():
    path = Path(storages["private"].path(stored()))
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
