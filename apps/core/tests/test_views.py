"""Página de inicio y layout base (FR-013, FR-014, FR-015, FR-020, FR-026, FR-027)."""

from html.parser import HTMLParser

import pytest
from django.urls import reverse

DATA_UI = {
    "topbar", "logo", "company", "sidebar", "user-block", "avatar", "user-name",
    "user-role", "nav", "nav-item", "logout", "content",
}  # fmt: skip


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.elements = []
        self.text = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.text.append(data)

    def by_ui(self, name):
        return [(t, a) for t, a in self.elements if a.get("data-ui") == name]

    @property
    def full_text(self):
        return " ".join(" ".join(self.text).split())


@pytest.fixture
def response(client, db):
    from django.contrib.auth import get_user_model

    client.force_login(get_user_model().objects.create_user("ana", "clave-Segura-123"))
    return client.get(reverse("core:home"))


@pytest.fixture
def page(response):
    return Page(response.content.decode())


def test_home_url_and_templates(response):
    assert reverse("core:home") == "/"
    assert response.status_code == 200
    names = [t.name for t in response.templates]
    assert "core/home.html" in names
    assert "base.html" in names


def test_html_attributes(page):
    html = next(a for t, a in page.elements if t == "html")
    assert html["lang"] == "es"
    assert html["data-theme"] == ""


def test_welcome_card_and_placeholders(page):
    text = page.full_text
    assert "Bienvenido a la Intranet LC" in text
    assert "Sin rol" in text  # la cuenta del fixture se crea sin roles
    assert "Rol del usuario" not in text
    assert "Home" in text
    assert "Empleados/Usuarios" not in text
    assert "Cerrar sesión" in text


def test_data_ui_attributes_present(page):
    present = {a["data-ui"] for _, a in page.elements if "data-ui" in a}
    assert DATA_UI <= present


def test_nav_items(page):
    items = page.by_ui("nav-item")
    ((tag, home),) = items
    assert tag == "a"
    assert home["aria-current"] == "page"
    assert home["href"] == "/"


def test_nav_items_with_the_employees_permission(client, db):
    from django.contrib.auth import get_user_model

    from apps.authz.services import set_user_roles

    user = get_user_model().objects.create_user("ana", "clave-Segura-123")
    set_user_roles(user, [])  # solo el rol base
    client.force_login(user)

    page = Page(client.get(reverse("core:home")).content.decode())

    (_, home), (tag, employees) = page.by_ui("nav-item")
    assert home["aria-current"] == "page"
    assert tag == "a"
    assert employees["href"] == reverse("employees:directory")
    assert "aria-current" not in employees
    assert "Empleados/Usuarios" in page.full_text


def test_logo_is_accessible_toggle_button(page):
    ((tag, attrs),) = page.by_ui("logo")
    assert tag == "button"
    assert attrs["aria-expanded"] in ("true", "false")
    ((_, sidebar),) = page.by_ui("sidebar")
    assert attrs["aria-controls"] == sidebar["id"]


def test_content_is_main(page):
    ((tag, _),) = page.by_ui("content")
    assert tag == "main"


def test_no_external_resources(page):
    for _, attrs in page.elements:
        for key in ("src", "href", "action"):
            value = attrs.get(key, "")
            assert not value.startswith(("http://", "https://", "//")), value


def test_local_assets_are_linked(page):
    links = [a.get("href", "") for t, a in page.elements if t == "link"]
    scripts = [a.get("src", "") for t, a in page.elements if t == "script"]
    for name in ("tokens.css", "bootstrap.min.css", "bootstrap-bridge.css", "app.css"):
        assert any(name in link for link in links), name
    assert any("app.js" in s for s in scripts)


def test_home_post_without_csrf_is_rejected(client):
    from django.test import Client

    assert Client(enforce_csrf_checks=True).post("/").status_code == 403
