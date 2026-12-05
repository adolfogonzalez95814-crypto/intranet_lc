import zoneinfo

import pytest
from django.conf import settings
from django.utils import timezone

pytestmark = pytest.mark.django_db


def test_timezone_is_mexico_city():
    assert settings.TIME_ZONE == "America/Mexico_City"
    assert settings.USE_TZ is True
    assert timezone.get_current_timezone() == zoneinfo.ZoneInfo("America/Mexico_City")


def test_language_is_spanish():
    assert settings.LANGUAGE_CODE == "es-mx"


def test_admin_login_is_in_spanish(client):
    html = client.get("/admin/login/").content.decode()
    assert "Correo" in html or "correo" in html
    assert "Contraseña" in html
    assert "Iniciar sesión" in html
    assert "Username" not in html and "Password" not in html
