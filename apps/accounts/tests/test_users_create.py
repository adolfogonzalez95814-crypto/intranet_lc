"""Alta de cuentas desde "Usuarios en sistema" (spec 006, US2; FR-012 a FR-030)."""

import logging

import pytest
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse

from apps.accounts import services
from apps.accounts.forms import AccountForm
from apps.accounts.models import User
from apps.accounts.tests.users_helpers import (
    account,
    assert_password_not_leaked,
    assert_password_window,
    get_users,
    linked,
)
from apps.audit.models import AuditLog
from apps.authz.models import Permission, Role, RolePermission
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.employees.tests.helpers import (
    HX,
    by_id,
    chosen,
    denials,
    employee,
    errors_by_field,
    icons,
    page_of,
    value_of,
    window,
)

pytestmark = pytest.mark.django_db

IT_NOTICE = "Da acceso total, también a la consola."


@pytest.fixture
def ti(client):
    user = account("zzti", "TI")
    client.force_login(user)
    return user


@pytest.fixture
def ana():
    return employee("1024", "Ana", "López", email="ana.lopez@empresa.test")


def url():
    return reverse("users:create")


def open_window(client, **headers):
    return client.get(url(), headers={**HX, **headers})


def send(client, data):
    return client.post(url(), data, headers=HX)


def role(name):
    return Role.objects.get(name=name)


def form_data(person=None, *roles, **changes):
    return {
        "username": "ana.lopez",
        "employee": str(person.pk) if person else "ninguno",
        "first_name": "",
        "last_name": "",
        "roles": [str(role(name).pk) for name in roles],
        **changes,
    }


def created():
    return AuditLog.objects.filter(action="users.create")


def assert_rejected(response, users):
    """La ventana sigue abierta: sin cabeceras, sin cuenta nueva y sin auditoría."""
    assert response.status_code == 200
    for header in ("HX-Reswap", "HX-Trigger-After-Swap", "HX-Trigger", "HX-Redirect"):
        assert header not in response.headers
    assert User.objects.count() == users
    assert not created().exists()
    page = window(response)
    assert page.all("user-password") == []
    return page


def sign_in(identifier, password):
    other = Client()
    response = other.post(
        reverse("accounts:login"), {"username": identifier, "password": password}, follow=True
    )
    return other, response


# --- el botón y la ventana ---


def test_address_of_the_new_account():
    assert url() == "/usuarios/nuevo/"


def test_new_user_button_for_who_manages(client, ti):
    page = page_of(client.get(reverse("users:directory")))

    button = page.one("filters").one("user-new")
    assert button.tag == "button"
    assert button.text == "+ Nuevo Usuario"
    assert icons(button) == ["person_add"]
    assert button.attrs == {
        "type": "button",
        "class": "directory__new",
        "id": "user-new",
        "data-ui": "user-new",
        "hx-get": "/usuarios/nuevo/",
        "hx-target": "#modal-content",
        "hx-swap": "innerHTML",
        "hx-select": "unset",
        "hx-select-oob": "unset",
        "hx-push-url": "false",
        "hx-sync": "this:drop",
    }


def test_users_view_alone_sees_no_button_and_does_not_ask_again(client):
    RolePermission.objects.create(
        role=role("RH"), permission=Permission.objects.get(code="users.view"), scope="all"
    )

    page = page_of(get_users(client, account("rh", "RH")))

    assert page.all("user-new") == []
    assert "Nuevo Usuario" not in page.text
    assert [n for n in page.walk() if "users-changed" in n.attrs.get("hx-trigger", "")] == []


@pytest.mark.parametrize("headers", [{}, HX])
@pytest.mark.parametrize("query", ["?q=a&estado=desactivadas&mostrar=6&pagina=1", "?q=nadie"])
def test_list_asks_again_with_the_current_address(client, ti, query, headers):
    page = page_of(client.get(reverse("users:directory") + query, headers=headers))

    (element,) = [
        n
        for n in by_id(page, "user-list").walk()
        if "users-changed" in n.attrs.get("hx-trigger", "")
    ]
    expected = query if "pagina" in query else f"{query}&mostrar=12&pagina=1"
    assert element.attrs == {
        "hidden": None,
        "hx-get": f"/usuarios/{expected}",
        "hx-trigger": "users-changed from:body",
        "hx-push-url": "false",
    }


def test_window_header_form_and_footer(client, ti):
    response = open_window(client)

    page = window(response)
    assert "no-store" in response["Cache-Control"]
    assert page.one("user-modal").attrs["class"] == "window"
    header = page.one("modal-header")
    assert header.one("modal-title").text == "Nuevo Usuario"
    assert header.one("modal-title").attrs["id"] == "modal-title"
    assert header.one("modal-description").text == (
        "Registre el acceso de una persona a la intranet."
    )
    assert icons(header) == ["person_add", "close"]
    assert header.one("modal-close").attrs["data-bs-dismiss"] == "modal"

    form = page.one("user-form")
    expected = {
        "id": "user-form",
        "class": "window__form",
        "method": "post",
        "hx-post": "/usuarios/nuevo/",
        "hx-target": "#modal-content",
        "hx-swap": "innerHTML",
        "hx-sync": "this:drop",
        "hx-disabled-elt": "find [data-ui='modal-submit']",
    }
    assert expected.items() <= form.attrs.items()
    assert "novalidate" in form.attrs
    assert [n for n in form.by_tag("input") if n.attrs.get("name") == "csrfmiddlewaretoken"]
    footer = form.one("modal-footer")
    cancel = footer.one("modal-cancel")
    assert (cancel.attrs["type"], cancel.attrs["data-bs-dismiss"]) == ("button", "modal")
    assert cancel.text == "Cancelar"
    submit = footer.one("modal-submit")
    assert (submit.attrs["type"], submit.text) == ("submit", "Registrar Usuario")


def test_window_fields_roles_and_it_notice(client, ti, ana):
    linked("beto", "0002", "Empleado")
    employee("0003", is_active=False)

    page = window(open_window(client))

    fields = page.one("form-fields")
    marked = [
        n.attrs["data-ui"] for n in fields.walk() if n.attrs.get("data-ui", "").endswith("-input")
    ]
    assert marked == [
        "username-input",
        "employee-input",
        "first-name-input",
        "last-name-input",
        "roles-input",
    ]
    assert "autofocus" in page.one("username-input").attrs
    select = page.one("employee-input")
    assert [(o.attrs["value"], o.text) for o in select.by_tag("option")] == [
        ("", "Seleccione un empleado…"),
        ("ninguno", "Sin empleado"),
        (str(ana.pk), "Ana López (E-1024)"),
    ]
    wide = [n for n in fields.walk() if "form-field--wide" in n.attrs.get("class", "").split()]
    assert any(n.all("employee-input") and not n.all("first-name-input") for n in wide)
    (names,) = [n for n in fields.walk() if "user-form__names" in n.attrs.get("class", "")]
    assert names.all("first-name-input") and names.all("last-name-input")

    roles = page.one("roles-input")
    assert roles.tag == "fieldset"
    assert roles.by_tag("legend")[0].text == "Roles"
    labels = roles.by_tag("label")
    offered = Role.objects.exclude(system_key=Role.BASE).order_by("name")
    assert [label.by_tag("input")[0].attrs["value"] for label in labels] == [
        str(r.pk) for r in offered
    ]
    assert all(label.by_tag("input")[0].attrs["type"] == "checkbox" for label in labels)
    notice = page.one("it-role-notice")
    assert notice.text == IT_NOTICE
    (it_label,) = [label for label in labels if notice in list(label.walk())]
    assert it_label.by_tag("input")[0].attrs["value"] == str(role("TI").pk)


def test_it_notice_follows_the_role_and_not_its_name(client, ti):
    Role.objects.filter(system_key=Role.IT).update(name="Sistemas")

    page = window(open_window(client))

    (label,) = [n for n in page.by_tag("label") if n.all("it-role-notice")]
    assert label.text == f"Sistemas {IT_NOTICE}"


@pytest.mark.parametrize("method", ["get", "post"])
def test_without_htmx_goes_to_the_list_and_saves_nothing(client, ti, method):
    response = getattr(client, method)(url(), form_data() if method == "post" else {})

    assert response.status_code == 302
    assert response["Location"] == reverse("users:directory")
    assert not created().exists()
    assert User.objects.count() == 1


@pytest.mark.parametrize("method", ["put", "delete"])
def test_other_methods_are_not_allowed(client, ti, method):
    assert getattr(client, method)(url(), headers=HX).status_code == 405


# --- guardar ---


def test_account_is_created_and_the_password_shown(client, ti, ana):
    response = send(client, form_data(ana, "Jefe"))

    password = assert_password_window(response, "Contraseña inicial", "ana.lopez")
    saved = User.objects.get(username="ana.lopez")
    assert Employee.objects.get(pk=ana.pk).user == saved
    assert sorted(r.role.name for r in saved.user_roles.all()) == ["Empleado", "Jefe"]
    assert saved.check_password(password) and saved.is_active
    (row,) = created()
    assert (row.user, row.entity, row.entity_id, row.result) == (ti, "user", str(saved.pk), "ALLOW")
    assert row.data["values"]["username"] == "ana.lopez"
    assert row.data["values"]["roles"] == ["Empleado", "Jefe"]


@pytest.mark.parametrize("identifier", ["ana.lopez", "ana.lopez@empresa.test"])
def test_the_person_signs_in_with_username_or_email(client, ti, ana, identifier):
    password = assert_password_window(
        send(client, form_data(ana, "Jefe")), "Contraseña inicial", "ana.lopez"
    )

    other, response = sign_in(identifier, password)

    page = page_of(response)
    assert other.session["_auth_user_id"] == str(User.objects.get(username="ana.lopez").pk)
    assert page.one("user-name").text == "Ana López"
    assert page.one("user-role").text == "Jefe"


def test_account_without_employee_keeps_its_name(client, ti):
    data = form_data(username="proveedor", first_name="Pedro", last_name="Externo")

    password = assert_password_window(send(client, data), "Contraseña inicial", "proveedor")

    saved = User.objects.get(username="proveedor")
    assert (saved.first_name, saved.last_name) == ("Pedro", "Externo")
    assert not Employee.objects.filter(user=saved).exists()
    _, response = sign_in("proveedor", password)
    assert page_of(response).one("user-name").text == "Pedro Externo"


def test_names_sent_with_an_employee_are_ignored(client, ti, ana):
    send(client, form_data(ana, first_name="Otro", last_name="Nombre"))

    saved = User.objects.get(username="ana.lopez")
    assert (saved.first_name, saved.last_name) == ("", "")


def test_password_is_nowhere_else(client, ti, ana, caplog):
    caplog.set_level(logging.DEBUG)

    response = send(client, form_data(ana, "Jefe"))

    password = assert_password_window(response, "Contraseña inicial", "ana.lopez")
    again = send(client, form_data(ana, "Jefe"))
    assert_password_not_leaked(
        password,
        client,
        caplog,
        responses=[open_window(client), again, client.get(reverse("users:directory"))],
    )
    assert created().count() == 1


# --- errores ---


def test_repeated_username_keeps_what_was_typed(client, ti, ana):
    account("ana.lopez", "Empleado")

    response = send(client, form_data(ana, "Jefe", username="ANA.LOPEZ"))

    page = assert_rejected(response, users=2)
    assert errors_by_field(page) == {
        "username": ["Ya existe un usuario con ese nombre de usuario."]
    }
    assert value_of(page, "username") == "ANA.LOPEZ"
    assert chosen(page, "id_employee") == [str(ana.pk)]
    checked = [
        n.attrs["value"] for n in page.one("roles-input").by_tag("input") if "checked" in n.attrs
    ]
    assert checked == [str(role("Jefe").pk)]
    assert icons(by_id(page, "id_username_error")) == ["error"]
    assert by_id(page, "id_username").attrs["aria-invalid"] == "true"
    assert Employee.objects.get(pk=ana.pk).user is None


def test_unchosen_employee(client, ti):
    response = send(client, {"username": "nueva", "first_name": "Eva"})

    page = assert_rejected(response, users=1)
    assert errors_by_field(page) == {"employee": ['Seleccione un empleado o "Sin empleado".']}
    assert value_of(page, "first_name") == "Eva"


def test_employee_deactivated_with_the_window_open(client, ti, ana):
    Employee.objects.filter(pk=ana.pk).update(is_active=False)

    page = assert_rejected(send(client, form_data(ana)), users=1)

    assert errors_by_field(page) == {
        "employee": ["Ese empleado está dado de baja; reactívalo primero en el directorio."]
    }


@pytest.mark.parametrize("clash", ["username", "employee"])
def test_clash_at_save_time_comes_back_under_its_field(client, ti, ana, monkeypatch, clash):
    original = AccountForm.is_valid

    def valid_then_somebody_else_saves(self):
        result = original(self)
        if clash == "username":
            account("ana.lopez", "Empleado")
        else:
            Employee.objects.filter(pk=ana.pk).update(user=account("otra", "Empleado"))
        return result

    monkeypatch.setattr(AccountForm, "is_valid", valid_then_somebody_else_saves)

    page = assert_rejected(send(client, form_data(ana)), users=2)

    messages = {
        "username": "Ya existe un usuario con ese nombre de usuario.",
        "employee": "Ese empleado ya tiene usuario.",
    }
    assert errors_by_field(page) == {clash: [messages[clash]]}


def test_general_error_goes_above_the_fields(client, ti, monkeypatch):
    def refuse(*args):
        raise ValidationError("No se pudo guardar.")

    monkeypatch.setattr(services, "create_account", refuse)

    page = assert_rejected(send(client, form_data()), users=1)

    assert page.one("form-error").text == "No se pudo guardar."
    assert page.all("field-error") == []


# --- permisos ---


@pytest.mark.parametrize("headers", [{}, HX])
def test_rh_is_forbidden_and_only_the_write_is_audited(client, ana, headers):
    user = account("rh", "RH")
    client.force_login(user)

    assert client.get(url(), headers=headers).status_code == 403
    assert not denials().exists()

    assert client.post(url(), form_data(ana), headers=headers).status_code == 403
    assert User.objects.count() == 1
    assert Employee.objects.get(pk=ana.pk).user is None
    assert not created().exists()
    (row,) = denials()
    assert (row.user, row.action) == (user, "users.manage")


def test_role_lost_with_the_window_open(client, ti):
    assert open_window(client).status_code == 200
    set_user_roles(ti, [role("Empleado")])

    assert send(client, form_data()).status_code == 403
    assert User.objects.count() == 1
    assert not created().exists()
    assert denials().get().action == "users.manage"
