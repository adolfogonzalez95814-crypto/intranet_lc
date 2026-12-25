"""Páginas de error 403, 404 y 500 (FR-016)."""

from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client, override_settings

URLCONF = "apps.core.tests.urls_errors"
pytestmark = [pytest.mark.django_db, pytest.mark.urls(URLCONF)]


def test_404_page(client):
    response = client.get("/no-existe/")
    html = response.content.decode()
    assert response.status_code == 404
    assert "Página no encontrada" in html
    assert "La página que buscas no existe o se movió." in html
    assert "base_public.html" in [t.name for t in response.templates]
    assert "Ir al inicio" in html and 'href="/"' in html
    assert 'data-ui="sidebar"' not in html


def test_403_permission_denied(client):
    response = client.get("/denegado/")
    html = response.content.decode()
    assert response.status_code == 403
    assert "Acceso denegado" in html
    assert "No tienes permiso para ver esta página." in html
    assert "base_public.html" in [t.name for t in response.templates]
    assert "Ir al inicio" in html


@pytest.mark.parametrize("headers", [{}, {"HX-Request": "true"}])
def test_403_csrf_failure(headers):
    """Con HTMX pasa al entrar de nuevo en otra pestaña: el formulario abierto queda sin token."""
    response = Client(enforce_csrf_checks=True).post("/", headers=headers)
    html = response.content.decode()
    assert response.status_code == 403
    assert html.count('<section class="error-card">') == 1
    assert "Acceso denegado" in html
    assert "base_public.html" in [t.name for t in response.templates]


@override_settings(DEBUG=False)
def test_500_is_standalone_and_uses_no_database(django_assert_num_queries):
    client = Client(raise_request_exception=False)
    with django_assert_num_queries(0):
        response = client.get("/falla/")
    html = response.content.decode()
    assert response.status_code == 500
    assert "Error del servidor" in html
    assert "Ocurrió un problema inesperado. Intenta de nuevo en unos minutos." in html
    assert "Ir al inicio" in html
    assert "app.css" in html and "tokens.css" in html


def test_500_template_does_not_inherit():
    source = (Path(settings.BASE_DIR) / "templates/errors/500.html").read_text(encoding="utf-8")
    assert "{% extends" not in source
    assert "{% include" not in source


@pytest.mark.parametrize(
    ("path", "code"), [("/denegado/", "403"), ("/no-existe/", "404"), ("/falla/", "500")]
)
@override_settings(DEBUG=False)
def test_error_pages_show_their_code(path, code):
    response = Client(raise_request_exception=False).get(path)
    assert f'data-ui="error-code">{code}<' in response.content.decode()


def test_hover_rule_excludes_active_sidebar_item():
    css = (Path(settings.BASE_DIR) / "static/css/app.css").read_text(encoding="utf-8")
    assert "a.sidebar__item[href]:not([aria-current]):hover" in css
