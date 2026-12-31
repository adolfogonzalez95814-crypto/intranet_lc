"""Desactivar y activar desde "Usuarios en sistema" (spec 006, US5; FR-012, FR-023 a FR-030)."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.tests.users_helpers import account, assert_saved, card_of, linked
from apps.audit.models import AuditLog
from apps.authz.models import Role
from apps.authz.selectors import roles_of
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.employees.tests.helpers import (
    HX,
    PASSWORD,
    card_names,
    denials,
    icons,
    page_of,
    window,
)

pytestmark = pytest.mark.django_db

ALREADY_OFF = "Esta cuenta ya está desactivada."
ALREADY_ON = "Esta cuenta ya está activa."
ON_LEAVE = "El empleado de esta cuenta está dado de baja; reactívalo primero en el directorio."
ACTIONS = {
    "deactivate": {
        "modal": "deactivate-modal",
        "title": "Desactivar Usuario",
        "blocked": "No se puede desactivar esta cuenta.",
        "icon": "person_off",
        "button": "Desactivar",
        "class": "window__submit window__submit--danger",
    },
    "activate": {
        "modal": "activate-modal",
        "title": "Activar Usuario",
        "blocked": "No se puede activar esta cuenta.",
        "icon": "person_check",
        "button": "Activar",
        "class": "window__submit",
    },
}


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
        "Jefe",
        first_name="Ana",
        last_name="López",
        email="ana@empresa.test",
    )


def url(user, action):
    return reverse(f"users:{action}", args=[user.pk])


def open_window(client, user, action):
    return client.get(url(user, action), headers=HX)


def confirm(client, user, action):
    return client.post(url(user, action), headers=HX)


def switch_off(user):
    User.objects.filter(pk=user.pk).update(is_active=False)


def records():
    return list(AuditLog.objects.filter(action__startswith="users.", result="ALLOW").order_by("pk"))


def snapshot(user):
    """La cuenta, sus roles y su empleado."""
    return (
        User.objects.values().get(pk=user.pk),
        sorted(r.name for r in roles_of(user)),
        Employee.objects.filter(user=user).values().first(),
    )


def except_state(data):
    row, roles, person = data
    return {k: v for k, v in row.items() if k != "is_active"}, roles, person


def sign_in(identifier, password=PASSWORD):
    other = Client()
    other.post(reverse("accounts:login"), {"username": identifier, "password": password})
    return other


def is_in(other):
    return other.get(reverse("employees:directory")).status_code != 302


def assert_header(content, action, description):
    texts = ACTIONS[action]
    header = content.one("modal-header")
    assert header.one("modal-title").text == texts["title"]
    assert header.one("modal-title").attrs["id"] == "modal-title"
    assert header.one("modal-description").text == description
    assert icons(header) == [texts["icon"], "close"]


def assert_confirmation(response, user, action, question, consequences):
    texts = ACTIONS[action]
    page = window(response)
    assert "no-store" in response["Cache-Control"]
    content = page.one(texts["modal"])
    assert_header(content, action, "Revise las consecuencias antes de confirmar.")
    assert content.one("confirm-question").text == question
    assert [li.text for li in content.one("consequences").by_tag("li")] == consequences
    assert page.all("block-reason") == []
    (form,) = page.by_tag("form")
    assert form.attrs == {
        "class": "window__form",
        "method": "post",
        "hx-post": url(user, action),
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
    assert (submit.attrs["type"], submit.text) == ("submit", texts["button"])
    assert submit.attrs["class"] == texts["class"]
    assert icons(submit) == [texts["icon"]]


def assert_blocked(response, action, reason):
    """La ventana solo explica por qué no se puede y deja cerrar."""
    page = window(response)
    for header in ("HX-Reswap", "HX-Trigger-After-Swap", "HX-Trigger", "HX-Redirect"):
        assert header not in response.headers
    content = page.one(ACTIONS[action]["modal"])
    assert_header(content, action, ACTIONS[action]["blocked"])
    assert content.one("block-reason").text == reason
    assert page.all("consequences") == page.all("confirm-question") == []
    assert page.all("modal-submit") == [] and page.by_tag("form") == []
    (button,) = content.one("modal-footer").by_tag("button")
    assert button.text == "Cerrar"
    assert button.attrs["data-bs-dismiss"] == "modal" and "autofocus" in button.attrs


def assert_one_state_change(actor, user, old, new):
    (row,) = records()
    assert (row.user, row.action, row.entity_id) == (actor, "users.update", str(user.pk))
    assert row.data == {"changes": {"is_active": {"old": old, "new": new}}}


# --- el menú de la tarjeta ---


def test_addresses(ana):
    assert url(ana, "deactivate") == f"/usuarios/{ana.pk}/desactivar/"
    assert url(ana, "activate") == f"/usuarios/{ana.pk}/activar/"


@pytest.mark.parametrize(
    ("who", "active", "expected"),
    [
        ("ana.lopez", True, ["card-edit", "card-reset-password", "card-deactivate"]),
        ("ana.lopez", False, ["card-edit", "card-activate"]),
        ("zzti", True, ["card-edit"]),
    ],
)
def test_menu_of_each_state(client, ti, ana, who, active, expected):
    if not active:
        switch_off(ana)
    query = "" if active else "?estado=desactivadas"

    page = page_of(client.get(reverse("users:directory") + query))

    options = [n for n in card_of(page, who).walk() if n.attrs.get("class") == "dropdown-item"]
    assert [n.attrs["data-ui"] for n in options] == expected


@pytest.mark.parametrize(
    ("action", "active", "icon"),
    [("deactivate", True, "person_off"), ("activate", False, "person_check")],
)
def test_menu_option(client, ti, ana, action, active, icon):
    if not active:
        switch_off(ana)
    query = "" if active else "?estado=desactivadas"

    page = page_of(client.get(reverse("users:directory") + query))

    option = card_of(page, "ana.lopez").one(f"card-{action}")
    assert option.text == ACTIONS[action]["button"]
    assert icons(option) == [icon]
    assert option.attrs == {
        "type": "button",
        "class": "dropdown-item",
        "data-ui": f"card-{action}",
        "hx-get": url(ana, action),
        "hx-target": "#modal-content",
        "hx-swap": "innerHTML",
        "hx-select": "unset",
        "hx-select-oob": "unset",
        "hx-push-url": "false",
        "hx-sync": "this:drop",
    }


# --- las confirmaciones ---


def test_deactivation_asks_first(client, ti, ana):
    person = sign_in("ana.lopez")
    before = snapshot(ana)

    response = open_window(client, ana, "deactivate")

    assert_confirmation(
        response,
        ana,
        "deactivate",
        "¿Desactivar a ana.lopez (Ana López)?",
        [
            "La persona ya no podrá entrar a la intranet.",
            "Se cerrarán sus sesiones.",
            "Seguirá en el directorio de empleados.",
        ],
    )
    assert snapshot(ana) == before and records() == []
    assert is_in(person)


@pytest.mark.parametrize("with_employee", [False, True])
def test_directory_is_only_mentioned_with_an_active_employee(client, ti, with_employee):
    if with_employee:
        user = linked("ex", "0009", "Empleado", first_name="Eva", is_active=False)
        label = "ex (Eva Prueba)"
    else:
        user = account("proveedor", "Empleado")
        label = "proveedor"

    response = open_window(client, user, "deactivate")

    assert_confirmation(
        response,
        user,
        "deactivate",
        f"¿Desactivar a {label}?",
        ["La persona ya no podrá entrar a la intranet.", "Se cerrarán sus sesiones."],
    )


def test_activation_asks_first(client, ti, ana):
    switch_off(ana)
    before = snapshot(ana)

    response = open_window(client, ana, "activate")

    assert_confirmation(
        response,
        ana,
        "activate",
        "¿Activar a ana.lopez (Ana López)?",
        ["Entrará con su contraseña de siempre."],
    )
    assert snapshot(ana) == before and records() == []


# --- desactivar y activar ---


def test_deactivating_cuts_the_access_and_keeps_the_rest(client, ti, ana):
    person = sign_in("ana.lopez")
    assert is_in(person)
    before = snapshot(ana)

    response = confirm(client, ana, "deactivate")

    assert_saved(response, "Cuenta desactivada.")
    assert not is_in(person)
    assert not is_in(sign_in("ana.lopez"))
    assert not is_in(sign_in("ana@empresa.test"))
    assert snapshot(ana)[0]["is_active"] is False
    assert except_state(snapshot(ana)) == except_state(before)
    assert_one_state_change(ti, ana, True, False)
    directory = page_of(client.get(reverse("employees:directory")))
    assert "Ana López" in card_names(directory)


def test_activating_restores_the_password_but_no_old_session(client, ti, ana):
    old_session = sign_in("ana.lopez")
    confirm(client, ana, "deactivate")
    AuditLog.objects.all().delete()
    before = snapshot(ana)

    response = confirm(client, ana, "activate")

    assert_saved(response, "Cuenta activada.")
    # Antes de volver a entrar, que cambia el último acceso.
    assert except_state(snapshot(ana)) == except_state(before)
    assert_one_state_change(ti, ana, False, True)
    assert not is_in(old_session)
    assert is_in(sign_in("ana.lopez")) and is_in(sign_in("ana@empresa.test"))


def test_full_return_from_a_leave(client, ti, ana):
    rh = Client()
    rh.force_login(account("rh", "RH"))
    person = Employee.objects.get(user=ana)
    assert rh.post(reverse("employees:deactivate", args=[person.pk]), headers=HX).status_code == 200
    assert not is_in(sign_in("ana.lopez"))
    AuditLog.objects.all().delete()

    assert_blocked(open_window(client, ana, "activate"), "activate", ON_LEAVE)
    assert_blocked(confirm(client, ana, "activate"), "activate", ON_LEAVE)
    assert snapshot(ana)[0]["is_active"] is False
    assert records() == [] and not denials().exists()

    assert rh.post(reverse("employees:reactivate", args=[person.pk]), headers=HX).status_code == 200
    assert not is_in(sign_in("ana.lopez"))
    assert_saved(confirm(client, ana, "activate"), "Cuenta activada.")
    assert is_in(sign_in("ana.lopez"))


# --- el estado cambió entre medias ---


@pytest.mark.parametrize(
    ("action", "active", "message"),
    [("deactivate", False, ALREADY_OFF), ("activate", True, ALREADY_ON)],
)
def test_somebody_else_did_it_first(client, ti, ana, action, active, message):
    User.objects.filter(pk=ana.pk).update(is_active=not active)
    assert open_window(client, ana, action).status_code == 200
    User.objects.filter(pk=ana.pk).update(is_active=active)
    before = snapshot(ana)

    assert_blocked(open_window(client, ana, action), action, message)
    response = confirm(client, ana, action)

    assert_saved(response, message, level="warning")
    assert snapshot(ana) == before
    assert records() == [] and not denials().exists()


def test_already_active_wins_over_the_employee_on_leave(client, ti):
    user = linked("ex", "0009", "Empleado", is_active=False)

    assert_blocked(open_window(client, user, "activate"), "activate", ALREADY_ON)
    assert_saved(confirm(client, user, "activate"), ALREADY_ON, level="warning")


# --- la cuenta propia y los permisos ---


@pytest.mark.parametrize("headers", [{}, HX])
def test_own_account_cannot_be_deactivated(client, ti, headers):
    before = snapshot(ti)
    address = url(ti, "deactivate")

    assert client.get(address, headers=headers).status_code == 403
    assert not denials().exists()
    assert client.post(address, headers=headers).status_code == 403

    assert snapshot(ti) == before and records() == []
    (row,) = denials()
    assert (row.user, row.action, row.entity, row.entity_id) == (
        ti,
        "users.manage",
        "user",
        str(ti.pk),
    )
    assert is_in(client)


def test_own_account_is_just_already_active(client, ti):
    assert_blocked(open_window(client, ti, "activate"), "activate", ALREADY_ON)
    assert records() == []


@pytest.mark.parametrize("headers", [{}, HX])
@pytest.mark.parametrize(("action", "active"), [("deactivate", True), ("activate", False)])
def test_rh_is_forbidden_and_only_the_write_is_audited(client, ana, action, active, headers):
    User.objects.filter(pk=ana.pk).update(is_active=active)
    user = account("rh", "RH")
    client.force_login(user)
    before = snapshot(ana)

    assert client.get(url(ana, action), headers=headers).status_code == 403
    assert not denials().exists()
    assert client.post(url(ana, action), headers=headers).status_code == 403

    assert snapshot(ana) == before and records() == []
    (row,) = denials()
    assert (row.user, row.action) == (user, "users.manage")


@pytest.mark.parametrize(("action", "active"), [("deactivate", True), ("activate", False)])
def test_role_lost_with_the_window_open(client, ti, ana, action, active):
    User.objects.filter(pk=ana.pk).update(is_active=active)
    assert open_window(client, ana, action).status_code == 200
    set_user_roles(ti, [Role.objects.get(name="Empleado")])
    before = snapshot(ana)

    assert confirm(client, ana, action).status_code == 403

    assert snapshot(ana) == before and records() == []
    assert denials().get().action == "users.manage"


@pytest.mark.parametrize("action", ["deactivate", "activate"])
@pytest.mark.parametrize("method", ["get", "post"])
def test_without_htmx_goes_to_the_list_and_changes_nothing(client, ti, ana, action, method):
    User.objects.filter(pk=ana.pk).update(is_active=action == "deactivate")
    before = snapshot(ana)

    response = getattr(client, method)(url(ana, action))

    assert response.status_code == 302
    assert response["Location"] == reverse("users:directory")
    assert snapshot(ana) == before and records() == []


@pytest.mark.parametrize("action", ["deactivate", "activate"])
def test_other_methods_and_missing_accounts(client, ti, ana, action):
    for method in ("put", "delete"):
        assert getattr(client, method)(url(ana, action), headers=HX).status_code == 405
    missing = User(pk=999999)
    assert open_window(client, missing, action).status_code == 404
    assert confirm(client, missing, action).status_code == 404
