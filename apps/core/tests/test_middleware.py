"""Sin sesión, HTMX abre la pantalla de acceso completa (US1 escenario 9, FR-019, R2 y R11)."""

from urllib.parse import parse_qs, urlsplit

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

pytestmark = pytest.mark.django_db

HTMX = {"HX-Request": "true"}
SCREEN = "/empleados/?q=ana+l%C3%B3pez&page=2"


def assert_opens_login(response, next_url):
    """204 y no 302: el navegador seguiría el 302 por dentro y pintaría el acceso en la lista."""
    assert response.status_code == 204
    assert response.content == b""
    assert "Location" not in response
    target = urlsplit(response["HX-Redirect"])
    assert (target.scheme, target.netloc, target.path) == ("", "", reverse("accounts:login"))
    assert parse_qs(target.query) == {"next": [next_url]}


@pytest.mark.parametrize("method", ["get", "post"])
def test_htmx_without_session_returns_to_the_screen_not_to_the_partial(client, method):
    headers = {**HTMX, "HX-Current-URL": f"http://testserver{SCREEN}"}

    response = getattr(client, method)(reverse("accounts:password_change"), headers=headers)

    assert_opens_login(response, SCREEN)


def test_htmx_without_session_never_uses_the_domain_of_the_header(client):
    headers = {**HTMX, "HX-Current-URL": "https://otro-sitio.example/empleados/?page=2#inicio"}

    response = client.get(reverse("core:home"), headers=headers)

    assert_opens_login(response, "/empleados/?page=2")


@pytest.mark.parametrize("extra", [{}, {"HX-Current-URL": ""}, {"HX-Current-URL": "http://[roto"}])
def test_htmx_without_a_usable_current_url_returns_to_the_requested_path(client, extra):
    response = client.get("/?x=1", headers={**HTMX, **extra})

    assert_opens_login(response, "/?x=1")


@pytest.mark.parametrize("method", ["get", "head", "post", "put", "patch", "delete", "options"])
@pytest.mark.parametrize(("path", "login"), [("/", "/cuenta/login/"), ("/admin/", "/admin/login/")])
def test_no_method_gets_past_the_login_with_htmx(client, method, path, login):
    """Cada superficie conserva su propia pantalla de acceso, como sin HTMX."""
    response = getattr(client, method)(path, headers=HTMX)

    assert response.status_code == 204
    assert response["HX-Redirect"] == f"{login}?next={path}"


@pytest.mark.parametrize("headers", [{}, {"HX-Current-URL": f"http://testserver{SCREEN}"}])
def test_without_htmx_the_redirect_is_the_same_as_always(client, headers):
    response = client.get("/?x=1", headers=headers)

    assert response.status_code == 302
    assert response["Location"] == f"{reverse('accounts:login')}?next=/%3Fx%3D1"
    assert "HX-Redirect" not in response


def test_public_pages_answer_htmx_without_session(client):
    response = client.get(reverse("accounts:login"), headers=HTMX)

    assert response.status_code == 200
    assert "HX-Redirect" not in response


def test_htmx_with_session_gets_the_page(client):
    client.force_login(get_user_model().objects.create_user("ana.lopez", "clave-Segura-123"))

    response = client.get(reverse("core:home"), headers=HTMX)

    assert response.status_code == 200
    assert "HX-Redirect" not in response


@pytest.mark.parametrize("htmx", [False, True])
def test_account_deactivated_with_an_open_session_goes_to_login_on_the_next_request(client, htmx):
    user = get_user_model().objects.create_user("ana.lopez", "clave-Segura-123")
    client.force_login(user)
    assert client.get(reverse("core:home")).status_code == 200

    user.is_active = False
    user.save(update_fields=["is_active"])
    response = client.get(reverse("core:home"), headers=HTMX if htmx else {})

    if htmx:
        assert_opens_login(response, "/")
        login_url = response["HX-Redirect"]
    else:
        assert response.status_code == 302
        login_url = response["Location"]
        assert login_url == f"{reverse('accounts:login')}?next=/"
    # El acceso se abre de verdad: no la devuelve al inicio como si siguiera dentro.
    login = client.get(login_url)
    assert login.status_code == 200
    assert 'data-ui="password-input"' in login.content.decode()
