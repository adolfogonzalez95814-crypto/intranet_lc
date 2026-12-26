"""Base HTMX de la intranet: guiones, configuración, mensajes y errores (spec 005, R9 y R11)."""

import json
import re
from html import unescape
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.messages import constants
from django.contrib.messages.storage.base import Message
from django.template.loader import render_to_string
from django.test import Client
from django.urls import reverse

pytestmark = pytest.mark.django_db

PASSWORD = "clave-Segura-123"


@pytest.fixture
def ana(client):
    user = get_user_model().objects.create_user("ana.lopez", PASSWORD)
    client.force_login(user)
    return user


def scripts(html):
    return re.findall(r'<script src="[^"]*?(js/[\w.]+)"', html)


def messages_box(html):
    """El contenedor de mensajes de la página: etiqueta de apertura y contenido."""
    (box,) = re.findall(
        r'(<div[^>]*\bid="messages"[^>]*>)((?:\s*<div class="alert.*?</div>)*)\s*</div>', html, re.S
    )
    return box


def test_private_pages_load_the_libraries_before_the_own_script(client, ana):
    html = client.get(reverse("core:home")).content.decode()

    assert scripts(html) == ["js/htmx.min.js", "js/bootstrap.bundle.min.js", "js/app.js"]


def test_public_pages_load_neither_htmx_nor_bootstrap(client):
    login = client.get(reverse("accounts:login"))
    missing = client.get("/no-existe/")

    assert (login.status_code, missing.status_code) == (200, 404)
    assert scripts(login.content.decode()) == ["js/app.js"]
    assert scripts(missing.content.decode()) == ["js/app.js"]


def test_htmx_keeps_no_page_copies_and_shows_the_error_card(client, ana):
    html = client.get(reverse("core:home")).content.decode()

    (content,) = re.findall(r"<meta name=\"htmx-config\" content='([^']*)'>", html)
    assert json.loads(unescape(content)) == {
        "historyCacheSize": 0,
        "refreshOnHistoryMiss": True,
        "responseHandling": [
            {"code": "204", "swap": False},
            {"code": "[23]..", "swap": True},
            {
                "code": "[45]..",
                "swap": True,
                "error": True,
                "select": ".error-card",
                "swapOverride": "afterbegin",
                "ignoreTitle": True,
            },
        ],
    }


def test_messages_box_is_there_even_without_messages(client, ana):
    tag, content = messages_box(client.get(reverse("core:home")).content.decode())

    assert 'data-ui="messages"' in tag
    # Siempre presente y con papel de estado: el lector anuncia lo que HTMX ponga dentro.
    assert 'role="status"' in tag
    assert content.strip() == ""


def test_messages_box_goes_first_in_the_content_and_is_the_only_status(client, ana):
    html = client.get(reverse("core:home")).content.decode()
    tag, _ = messages_box(html)
    both = [Message(constants.SUCCESS, "Uno"), Message(constants.ERROR, "Dos")]
    filled = render_to_string("partials/_messages.html", {"messages": both})

    assert 'class="messages"' in tag  # la regla que lo deja a la vista al desplazarse
    assert html.index("content__inner") < html.index('id="messages"') < html.index("card-lc")
    assert filled.count('role="status"') == 1
    assert "Uno" in filled and "Dos" in filled


def test_message_after_saving_keeps_its_text_and_style(client, ana):
    new = "Otra-clave-Segura-456"
    response = client.post(
        reverse("accounts:password_change"),
        {"old_password": PASSWORD, "new_password1": new, "new_password2": new},
        follow=True,
    )

    _, content = messages_box(response.content.decode())
    (alert,) = re.findall(r'<div class="([^"]*)"[^>]*>([^<]*)</div>', content)
    assert alert == ("alert alert-success", str(next(iter(response.context["messages"]))))


@pytest.mark.parametrize(
    ("level", "style"),
    [
        (constants.SUCCESS, "alert-success"),
        (constants.INFO, "alert-success"),
        (constants.WARNING, "alert-warning"),
        (constants.ERROR, "alert-danger"),
    ],
)
def test_each_message_level_keeps_its_style(level, style):
    html = render_to_string(
        "partials/_messages.html", {"messages": [Message(level, "Texto <b>de prueba</b>")]}
    )

    _, content = messages_box(html)
    assert f'class="alert {style}"' in content
    assert "Texto &lt;b&gt;de prueba&lt;/b&gt;" in content


def test_messages_stay_in_sight_when_scrolling():
    css = (Path(settings.BASE_DIR) / "static/css/app.css").read_text(encoding="utf-8")

    (rule,) = re.findall(r"^\.messages \{(.*?)\}", css, re.S | re.M)
    assert "position: sticky" in rule
    assert "var(--topbar-height)" in rule


def test_private_pages_have_one_empty_window(client, ana):
    html = client.get(reverse("core:home")).content.decode()

    (window,) = re.findall(r'<div[^>]*\bid="modal"[^>]*>.*?(?=<script)', html, re.S)
    tag = window[: window.index(">") + 1]
    assert 'class="modal fade"' in tag
    assert 'data-bs-backdrop="static"' in tag  # un clic fuera no pierde lo escrito
    assert 'data-bs-keyboard="false"' not in tag  # Escape sí cierra
    assert 'tabindex="-1"' in tag
    assert 'aria-labelledby="modal-title"' in tag
    assert 'class="modal-dialog modal-dialog-centered modal-dialog-scrollable"' in window
    assert '<div class="modal-content" id="modal-content"></div>' in window
    # Fuera del contenido: así no hereda los atributos `hx-` de la pantalla.
    assert html.index("</main>") < html.index('id="modal"')


def test_public_pages_have_no_window(client):
    for path in (reverse("accounts:login"), "/no-existe/"):
        assert 'id="modal"' not in client.get(path).content.decode()


@pytest.mark.urls("apps.core.tests.urls_errors")
@pytest.mark.parametrize("headers", [{}, {"HX-Request": "true"}])
@pytest.mark.parametrize(
    ("path", "code"), [("/denegado/", 403), ("/no-existe/", 404), ("/falla/", 500)]
)
def test_error_pages_have_the_card_htmx_picks(path, code, headers):
    response = Client(raise_request_exception=False).get(path, headers=headers)

    assert response.status_code == code
    assert response.content.decode().count('<section class="error-card">') == 1
