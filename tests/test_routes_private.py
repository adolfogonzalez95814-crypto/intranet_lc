"""Todo es privado salvo el acceso y la salud (US2: FR-009, FR-010, FR-011, SC-002)."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.urls import URLPattern, URLResolver, get_resolver, reverse
from django.utils import timezone

from apps.core import views as core_views

LOGIN_URL = "/cuenta/login/"
ADMIN_LOGIN_URL = "/admin/login/"
PUBLIC = {"/cuenta/login/", "/salud/", "/admin/login/"}


def concrete_paths(patterns=None, prefix=""):
    """Rutas registradas sin parámetros (las que llevan `<...>` o regex se omiten)."""
    found = []
    for pattern in patterns if patterns is not None else get_resolver().url_patterns:
        route = prefix + str(pattern.pattern)
        if any(mark in route for mark in "<(^$"):
            continue
        if isinstance(pattern, URLResolver):
            found += concrete_paths(pattern.url_patterns, route)
        elif isinstance(pattern, URLPattern):
            found.append("/" + route)
    return sorted(set(found))


def test_route_walker_finds_the_known_routes():
    paths = concrete_paths()
    assert {"/", "/salud/", "/cuenta/login/", "/cuenta/logout/", "/admin/login/"} <= set(paths)


@pytest.mark.django_db
def test_every_registered_route_redirects_to_login_without_session(client):
    leaked = []
    for path in concrete_paths():
        if path in PUBLIC:
            continue
        response = client.get(path)
        # La consola /admin puede enviar a su acceso nativo (/admin/login/).
        logins = (LOGIN_URL, ADMIN_LOGIN_URL) if path.startswith("/admin/") else (LOGIN_URL,)
        if response.status_code != 302 or not response["Location"].startswith(logins):
            leaked.append((path, response.status_code, response.get("Location")))
    assert leaked == []


@pytest.mark.django_db
@pytest.mark.parametrize("path", sorted(PUBLIC))
def test_public_routes_answer_without_session(client, path):
    response = client.get(path)
    assert response.status_code == 200


def test_health_is_marked_public_with_the_native_mark_only():
    assert getattr(core_views.health, "login_required", True) is False
    assert not hasattr(core_views.health, "is_public")


@pytest.mark.django_db
@pytest.mark.urls("tests.urls_new_view")
def test_a_new_view_is_private_without_declaring_anything(client):
    response = client.get("/nueva/")

    assert response.status_code == 302
    assert response["Location"] == f"{LOGIN_URL}?next=/nueva/"


@pytest.mark.django_db
def test_home_is_private(client):
    response = client.get(reverse("core:home"))

    assert response.status_code == 302
    assert response["Location"] == f"{LOGIN_URL}?next=/"


@pytest.fixture
def logged_client(client):
    get_user_model().objects.create_user("ana@empresa.com", "clave-Segura-123")
    client.post(LOGIN_URL, {"username": "ana@empresa.com", "password": "clave-Segura-123"})
    return client


@pytest.mark.django_db
def test_session_lasts_nine_hours_and_dies_with_the_browser(logged_client):
    cookie = logged_client.cookies["sessionid"]

    assert logged_client.session.get_expiry_age() == 9 * 60 * 60
    assert cookie["max-age"] == ""
    assert cookie["expires"] == ""


@pytest.mark.django_db
def test_session_is_still_valid_just_before_nine_hours(logged_client):
    Session.objects.update(expire_date=timezone.now() + timedelta(minutes=1))

    assert logged_client.get("/").status_code == 200


@pytest.mark.django_db
def test_expired_session_is_sent_to_login(logged_client):
    Session.objects.update(expire_date=timezone.now() - timedelta(minutes=1))

    response = logged_client.get("/")

    assert response.status_code == 302
    assert response["Location"] == f"{LOGIN_URL}?next=/"
