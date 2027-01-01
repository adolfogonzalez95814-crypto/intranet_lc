"""Fixtures de toda la suite."""

import pytest


@pytest.fixture(autouse=True)
def private_files(settings, tmp_path):
    """Ninguna prueba escribe en la carpeta real de archivos (research R6)."""
    folder = tmp_path / "archivos"
    settings.PRIVATE_MEDIA_ROOT = str(folder)
    return folder
