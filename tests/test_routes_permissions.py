"""Ninguna escritura sin permiso fuera de /admin (FR-015, SC-007, research R10)."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory
from django.urls import URLResolver, get_resolver

from apps.authz.models import Role
from apps.authz.services import set_user_roles

# Actúan solo sobre la cuenta de quien las usa. No se agregan más.
OWN_ACCOUNT = {"accounts:login", "accounts:logout", "accounts:password_change"}
WRITE_METHODS = ("post", "put", "patch", "delete")


def routes(patterns=None, prefix="", namespace=""):
    """Todas las rutas fuera de /admin, también las que llevan parámetros."""
    for pattern in get_resolver().url_patterns if patterns is None else patterns:
        route = prefix + str(pattern.pattern)
        if isinstance(pattern, URLResolver):
            if pattern.namespace == "admin":
                continue
            inner = f"{namespace}{pattern.namespace}:" if pattern.namespace else namespace
            yield from routes(pattern.url_patterns, route, inner)
        else:
            yield "/" + route, f"{namespace}{pattern.name}", pattern.callback


def rejects_writes(view):
    """La vista contesta 405 a todo método de escritura, sin ejecutar nada."""
    for method in WRITE_METHODS:
        request = getattr(RequestFactory(), method)("/")
        request.user = AnonymousUser()
        try:
            response = view(request)
        except Exception:
            return False  # llegó a ejecutar la vista
        if response.status_code != 405:
            return False
    return True


def unprotected():
    return [
        route
        for route, name, view in routes()
        if not hasattr(view, "required_permission")
        and name not in OWN_ACCOUNT
        and not rejects_writes(view)
    ]


def test_the_walk_reaches_the_routes_of_the_intranet():
    found = {route for route, _, _ in routes()}
    assert {"/", "/salud/", "/cuenta/login/", "/cuenta/contrasena/", "/cuenta/logout/"} <= found
    assert not any(route.startswith("/admin") for route in found)


def test_the_exceptions_are_real_routes():
    assert OWN_ACCOUNT <= {name for _, name, _ in routes()}


def test_every_write_requires_a_permission():
    assert unprotected() == []


@pytest.mark.urls("tests.urls_unprotected_write")
def test_a_write_without_permission_is_detected():
    assert unprotected() == [
        "/admin/reportes/borrar/",
        "/sin-permiso/",
        "/sin-permiso/<int:pk>/",
        "/solo-borrar/",
    ]


@pytest.mark.urls("tests.urls_authz")
def test_views_with_require_perm_count_as_protected():
    # Las vistas de prueba que solo leen y no declaran nada quedan señaladas.
    assert unprotected() == ["/sin-permisos/", "/publica/", "/panel/", "/panel/<int:pk>/"]


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/", "/salud/", "/usuarios/"])
def test_read_only_pages_reject_post_and_keep_answering(client, django_user_model, path):
    user = django_user_model.objects.create_user("ana")
    # `/usuarios/` pide `users.view`, que es del rol TI.
    set_user_roles(user, [Role.objects.get(system_key=Role.IT)])
    client.force_login(user)
    assert client.post(path).status_code == 405
    assert client.get(path).status_code == 200
    assert client.head(path).status_code == 200
