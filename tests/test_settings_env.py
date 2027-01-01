"""Tests de la configuración por entorno (FR-002, FR-004, FR-005)."""

import importlib
import sys

import pytest
from django.core.exceptions import ImproperlyConfigured

PROD_REQUIRED = {
    "SECRET_KEY": "clave-de-prueba",
    "ALLOWED_HOSTS": "intranet.local,otro.local",
    "CSRF_TRUSTED_ORIGINS": "https://intranet.local,https://otro.local",
    "DB_NAME": "intranet",
    "DB_USER": "usuario",
    "DB_PASSWORD": "clave",
    "DB_HOST": "db.local",
}
DEV_REQUIRED = {"DB_NAME": "intranet", "DB_USER": "usuario", "DB_PASSWORD": "clave"}
ALL_VARS = [*PROD_REQUIRED, "DEBUG", "DB_PORT", "PRIVATE_MEDIA_ROOT"]


def load(module, monkeypatch, env):
    """Importa de nuevo un módulo de settings con exactamente `env` como entorno."""
    for name in ALL_VARS:
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    for name in ("config.settings.base", "config.settings.dev", "config.settings.prod"):
        sys.modules.pop(name, None)
    return importlib.import_module(module)


@pytest.mark.parametrize("missing", sorted(PROD_REQUIRED))
def test_prod_without_required_variable_names_it(monkeypatch, missing):
    env = {k: v for k, v in PROD_REQUIRED.items() if k != missing}
    with pytest.raises(ImproperlyConfigured, match=missing):
        load("config.settings.prod", monkeypatch, env)


def test_prod_settings(monkeypatch):
    s = load("config.settings.prod", monkeypatch, PROD_REQUIRED)
    assert s.DEBUG is False
    assert s.SESSION_COOKIE_SECURE is True
    assert s.CSRF_COOKIE_SECURE is True
    assert s.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")
    assert s.CSRF_TRUSTED_ORIGINS == ["https://intranet.local", "https://otro.local"]
    assert s.ALLOWED_HOSTS == ["intranet.local", "otro.local"]
    assert s.DATABASES["default"]["PORT"] == "3306"
    assert s.DATABASES["default"]["HOST"] == "db.local"


def test_prod_debug_env_cannot_enable_debug(monkeypatch):
    s = load("config.settings.prod", monkeypatch, {**PROD_REQUIRED, "DEBUG": "true"})
    assert s.DEBUG is False


def test_prod_csrf_origins_only_from_env(monkeypatch):
    s = load(
        "config.settings.prod",
        monkeypatch,
        {**PROD_REQUIRED, "CSRF_TRUSTED_ORIGINS": "https://a.local"},
    )
    assert s.CSRF_TRUSTED_ORIGINS == ["https://a.local"]


def test_db_port_from_env(monkeypatch):
    s = load("config.settings.prod", monkeypatch, {**PROD_REQUIRED, "DB_PORT": "3307"})
    assert s.DATABASES["default"]["PORT"] == "3307"


def test_private_files_folder_comes_from_env(monkeypatch, tmp_path):
    s = load("config.settings.prod", monkeypatch, PROD_REQUIRED)
    assert s.PRIVATE_MEDIA_ROOT == str(s.BASE_DIR / "private_media")
    env = {**PROD_REQUIRED, "PRIVATE_MEDIA_ROOT": str(tmp_path)}
    assert load("config.settings.prod", monkeypatch, env).PRIVATE_MEDIA_ROOT == str(tmp_path)


def test_dev_defaults(monkeypatch):
    s = load("config.settings.dev", monkeypatch, DEV_REQUIRED)
    assert s.DEBUG is True
    assert s.ALLOWED_HOSTS == ["localhost", "127.0.0.1"]
    assert s.DATABASES["default"]["HOST"] == "127.0.0.1"
    assert s.DATABASES["default"]["PORT"] == "3306"
    assert "insegura" in s.SECRET_KEY


@pytest.mark.parametrize("missing", sorted(DEV_REQUIRED))
def test_dev_requires_db_credentials(monkeypatch, missing):
    env = {k: v for k, v in DEV_REQUIRED.items() if k != missing}
    with pytest.raises(ImproperlyConfigured, match=missing):
        load("config.settings.dev", monkeypatch, env)


def test_mysql_connection_options(monkeypatch):
    s = load("config.settings.dev", monkeypatch, DEV_REQUIRED)
    db = s.DATABASES["default"]
    assert db["ENGINE"] == "django.db.backends.mysql"
    assert db["CONN_MAX_AGE"] == 60
    assert db["CONN_HEALTH_CHECKS"] is True
    assert db["OPTIONS"]["charset"] == "utf8mb4"
    init = db["OPTIONS"]["init_command"]
    for mode in (
        "STRICT_TRANS_TABLES",
        "NO_ZERO_IN_DATE",
        "NO_ZERO_DATE",
        "ERROR_FOR_DIVISION_BY_ZERO",
        "NO_ENGINE_SUBSTITUTION",
    ):
        assert mode in init
    assert "utf8mb4_0900_ai_ci" in init
    assert db["TEST"]["CHARSET"] == "utf8mb4"
    assert db["TEST"]["COLLATION"] == "utf8mb4_0900_ai_ci"
