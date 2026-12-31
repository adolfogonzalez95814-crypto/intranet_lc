"""Restablecer contraseñas desde "Usuarios en sistema" (spec 006, US4; FR-012 a FR-030)."""

import logging

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.tests.users_helpers import (
    account,
    assert_password_not_leaked,
    assert_password_window,
    card_of,
    linked,
)
from apps.audit.models import AuditLog
from apps.authz.models import Role
from apps.authz.services import set_user_roles
from apps.employees.tests.helpers import HX, PASSWORD, denials, icons, page_of, window

pytestmark = pytest.mark.django_db

INACTIVE = "Esta cuenta está desactivada; actívela primero."


@pytest.fixture
def ti(client):
    user = account("zzti", "TI")
    client.force_login(user)
    return user


@pytest.fixture
def ana():
    return linked(
        "ana.lopez",
        "1024",
        "Empleado",
        first_name="Ana",
        last_name="López",
        email="ana@empresa.test",
    )


def url(user):
    return reverse("users:reset_password", args=[user.pk])


def open_window(client, user):
    return client.get(url(user), headers=HX)


def confirm(client, user):
    return client.post(url(user), headers=HX)


def records():
    return list(
        AuditLog.objects.filter(action__startswith="users.", result="ALLOW").values_list(
            "action", "entity_id", "user__username"
        )
    )


def stored(user):
    return User.objects.values().get(pk=user.pk)


def sign_in(identifier, password=PASSWORD):
    other = Client()
    other.post(reverse("accounts:login"), {"username": identifier, "password": password})
    return other


def is_in(other):
    return other.get(reverse("users:directory")).status_code != 302


def assert_blocked(response):
    """La ventana solo explica por qué no se puede y deja cerrar."""
    page = window(response)
    assert "no-store" in response["Cache-Control"]
    for header in ("HX-Reswap", "HX-Trigger-After-Swap", "HX-Trigger", "HX-Redirect"):
        assert header not in response.headers
    content = page.one("reset-password-modal")
    header = content.one("modal-header")
    assert header.one("modal-title").text == "Restablecer Contraseña"
    assert header.one("modal-description").text == (
        "No se puede restablecer la contraseña de esta cuenta."
    )
    assert content.one("block-reason").text == INACTIVE
    assert page.all("consequences") == page.all("confirm-question") == []
    assert page.all("modal-submit") == [] and page.by_tag("form") == []
    (button,) = content.one("modal-footer").by_tag("button")
    assert button.text == "Cerrar"
    assert button.attrs["data-bs-dismiss"] == "modal" and "autofocus" in button.attrs
    assert content.one("modal-close")


# --- el menú de la tarjeta ---


def test_address_of_the_reset(ana):
    assert url(ana) == f"/usuarios/{ana.pk}/contrasena/"


def test_card_menu_offers_reset_after_edit(client, ti, ana):
    page = page_of(client.get(reverse("users:directory")))

    menu = card_of(page, "ana.lopez")
    edit, reset, _ = [n for n in menu.walk() if n.attrs.get("class") == "dropdown-item"]
    assert edit.attrs["data-ui"] == "card-edit"
    assert reset.text == "Restablecer contraseña"
    assert icons(reset) == ["lock_reset"]
    assert reset.attrs == {
        "type": "button",
        "class": "dropdown-item",
        "data-ui": "card-reset-password",
        "hx-get": url(ana),
        "hx-target": "#modal-content",
        "hx-swap": "innerHTML",
        "hx-select": "unset",
        "hx-select-oob": "unset",
        "hx-push-url": "false",
        "hx-sync": "this:drop",
    }
    assert card_of(page, "zzti").all("card-reset-password") == []


def test_deactivated_account_does_not_offer_reset(client, ti, ana):
    User.objects.filter(pk=ana.pk).update(is_active=False)

    page = page_of(client.get(reverse("users:directory") + "?estado=desactivadas"))

    assert card_of(page, "ana.lopez").all("card-reset-password") == []


# --- la confirmación ---


def test_window_asks_before_changing_anything(client, ti, ana):
    person = sign_in("ana.lopez")
    before = stored(ana)

    response = open_window(client, ana)

    page = window(response)
    assert "no-store" in response["Cache-Control"]
    content = page.one("reset-password-modal")
    header = content.one("modal-header")
    assert header.one("modal-title").text == "Restablecer Contraseña"
    assert header.one("modal-title").attrs["id"] == "modal-title"
    assert header.one("modal-description").text == "Revise las consecuencias antes de confirmar."
    assert icons(header) == ["lock_reset", "close"]
    assert content.one("confirm-question").text == (
        "¿Restablecer la contraseña de ana.lopez (Ana López)?"
    )
    assert [li.text for li in content.one("consequences").by_tag("li")] == [
        "La contraseña actual dejará de servir.",
        "Se cerrarán sus sesiones.",
    ]
    (form,) = page.by_tag("form")
    assert form.attrs == {
        "class": "window__form",
        "method": "post",
        "hx-post": url(ana),
        "hx-target": "#modal-content",
        "hx-swap": "innerHTML",
        "hx-sync": "this:drop",
        "hx-disabled-elt": "find [data-ui='modal-submit']",
    }
    assert [n for n in form.by_tag("input") if n.attrs.get("name") == "csrfmiddlewaretoken"]
    cancel = form.one("modal-cancel")
    assert cancel.text == "Cancelar"
    assert (cancel.attrs["type"], cancel.attrs["data-bs-dismiss"]) == ("button", "modal")
    assert "autofocus" in cancel.attrs
    submit = form.one("modal-submit")
    assert (submit.attrs["type"], submit.text) == ("submit", "Restablecer")
    assert submit.attrs["class"] == "window__submit"
    assert icons(submit) == ["lock_reset"]
    assert stored(ana) == before
    assert records() == []
    assert is_in(person)


@pytest.mark.parametrize(
    ("names", "question"),
    [
        (("Pedro", "Externo"), "proveedor (Pedro Externo)"),
        (("", ""), "proveedor"),
    ],
)
def test_question_for_an_account_without_employee(client, ti, names, question):
    loose = account("proveedor", "Empleado", first_name=names[0], last_name=names[1])

    page = window(open_window(client, loose))

    assert page.one("confirm-question").text == f"¿Restablecer la contraseña de {question}?"
    password = assert_password_window(confirm(client, loose), "Contraseña nueva", "proveedor")
    assert is_in(sign_in("proveedor", password))


def test_question_does_not_mention_that_the_employee_is_deactivated(client, ti):
    gone = linked("ex", "0009", "Empleado", first_name="Eva", last_name="Ruiz", is_active=False)

    page = window(open_window(client, gone))

    assert page.one("confirm-question").text == "¿Restablecer la contraseña de ex (Eva Ruiz)?"


# --- restablecer ---


def test_confirming_shows_the_new_password_and_cuts_the_old_access(client, ti, ana):
    person = sign_in("ana.lopez")
    assert is_in(person)

    response = confirm(client, ana)

    password = assert_password_window(response, "Contraseña nueva", "ana.lopez")
    assert not is_in(person)
    assert not is_in(sign_in("ana.lopez"))
    assert not is_in(sign_in("ana@empresa.test"))
    assert is_in(sign_in("ana@empresa.test", password))
    assert records() == [("users.reset_password", str(ana.pk), "zzti")]


def test_a_second_reset_leaves_the_first_password_useless(client, ti, ana):
    first = assert_password_window(confirm(client, ana), "Contraseña nueva", "ana.lopez")
    person = sign_in("ana.lopez", first)

    second = assert_password_window(confirm(client, ana), "Contraseña nueva", "ana.lopez")

    assert first != second
    assert not is_in(person) and not is_in(sign_in("ana.lopez", first))
    assert is_in(sign_in("ana.lopez", second))


def test_the_window_shows_the_username_stored_now(client, ti, ana):
    assert open_window(client, ana).status_code == 200
    User.objects.filter(pk=ana.pk).update(username="ana.nueva")

    assert_password_window(confirm(client, ana), "Contraseña nueva", "ana.nueva")


def test_password_is_nowhere_else(client, ti, ana, caplog):
    caplog.set_level(logging.DEBUG)

    response = confirm(client, ana)

    password = assert_password_window(response, "Contraseña nueva", "ana.lopez")
    assert_password_not_leaked(
        password,
        client,
        caplog,
        responses=[open_window(client, ana), client.get(reverse("users:directory"))],
    )
    assert len(records()) == 1


# --- cuándo no se puede ---


@pytest.mark.parametrize("method", [open_window, confirm])
def test_deactivated_account(client, ti, ana, method):
    assert open_window(client, ana).status_code == 200
    User.objects.filter(pk=ana.pk).update(is_active=False)
    before = stored(ana)

    assert_blocked(method(client, ana))

    assert stored(ana) == before
    assert records() == []
    assert not denials().exists()


@pytest.mark.parametrize("headers", [{}, HX])
def test_own_account_is_denied(client, ti, headers):
    before = stored(ti)

    assert client.get(url(ti), headers=headers).status_code == 403
    assert not denials().exists()
    assert client.post(url(ti), headers=headers).status_code == 403

    assert stored(ti) == before
    assert records() == []
    (row,) = denials()
    assert (row.user, row.action, row.entity, row.entity_id) == (
        ti,
        "users.manage",
        "user",
        str(ti.pk),
    )
    assert client.get(reverse("users:directory")).status_code == 200


@pytest.mark.parametrize("headers", [{}, HX])
def test_rh_is_forbidden_and_only_the_write_is_audited(client, ana, headers):
    user = account("rh", "RH")
    client.force_login(user)
    before = stored(ana)

    assert client.get(url(ana), headers=headers).status_code == 403
    assert not denials().exists()
    assert client.post(url(ana), headers=headers).status_code == 403

    assert stored(ana) == before
    assert records() == []
    (row,) = denials()
    assert (row.user, row.action) == (user, "users.manage")


def test_role_lost_with_the_window_open(client, ti, ana):
    assert open_window(client, ana).status_code == 200
    set_user_roles(ti, [Role.objects.get(name="Empleado")])
    before = stored(ana)

    assert confirm(client, ana).status_code == 403

    assert stored(ana) == before
    assert records() == []
    assert denials().get().action == "users.manage"


@pytest.mark.parametrize("method", ["get", "post"])
def test_without_htmx_goes_to_the_list_and_changes_nothing(client, ti, ana, method):
    before = stored(ana)

    response = getattr(client, method)(url(ana))

    assert response.status_code == 302
    assert response["Location"] == reverse("users:directory")
    assert stored(ana) == before
    assert records() == []


@pytest.mark.parametrize("method", ["put", "delete"])
def test_other_methods_are_not_allowed(client, ti, ana, method):
    assert getattr(client, method)(url(ana), headers=HX).status_code == 405


@pytest.mark.parametrize("method", [open_window, confirm])
def test_account_that_does_not_exist(client, ti, method):
    assert method(client, User(pk=999999)).status_code == 404
