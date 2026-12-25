"""Ajustes de acceso y sesión (FR-009, FR-011)."""

from django.conf import settings

AUTH_MIDDLEWARE = "django.contrib.auth.middleware.AuthenticationMiddleware"
LOGIN_REQUIRED = "django.contrib.auth.middleware.LoginRequiredMiddleware"
PERMISSIONS = "apps.authz.middleware.PermissionsMiddleware"


def test_login_required_middleware_runs_right_after_authentication():
    middleware = list(settings.MIDDLEWARE)
    assert LOGIN_REQUIRED in middleware
    assert middleware.index(LOGIN_REQUIRED) == middleware.index(AUTH_MIDDLEWARE) + 1


def test_permissions_middleware_runs_right_after_login_required():
    middleware = list(settings.MIDDLEWARE)
    assert PERMISSIONS in middleware
    assert middleware.index(PERMISSIONS) == middleware.index(LOGIN_REQUIRED) + 1


def test_login_and_redirect_urls():
    assert settings.LOGIN_URL == "accounts:login"
    assert settings.LOGIN_REDIRECT_URL == "core:home"
    assert settings.LOGOUT_REDIRECT_URL == "accounts:login"


def test_session_lasts_at_most_nine_hours_and_ends_with_the_browser():
    assert settings.SESSION_COOKIE_AGE == 9 * 60 * 60 == 32400
    assert settings.SESSION_EXPIRE_AT_BROWSER_CLOSE is True
