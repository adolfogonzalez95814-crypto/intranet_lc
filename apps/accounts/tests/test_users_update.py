"""Edición de cuentas desde "Usuarios en sistema" (spec 006, US3; FR-012 a FR-037)."""

import logging

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.tests.users_helpers import (
    account,
    assert_password_not_leaked,
    assert_password_window,
    assert_saved,
    card_of,
    get_users,
    linked,
    window_data,
)
from apps.audit.models import AuditLog
from apps.authz.models import Permission, Role, RolePermission
from apps.authz.selectors import roles_of
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.employees.tests.helpers import (
    HX,
    PASSWORD,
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

CHANGED = (
    "Los datos de esta cuenta cambiaron mientras la editaba. No se guardó nada: "
    "revise los datos actuales y vuelva a intentarlo."
)
NOTICE = "Si lo cambia o lo quita, se generará una contraseña nueva."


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
        email="ana.1024@empresa.test",
    )


@pytest.fixture
def other_ana():
    return employee("1301", "Ana", "López", email="ana.1301@empresa.test")


def url(user):
    return reverse("users:update", args=[user.pk])


def open_window(client, user):
    return window(client.get(url(user), headers=HX))


def send(client, user, data):
    return client.post(url(user), data, headers=HX)


def save(client, user, **changes):
    """Abre la ventana y la guarda con esos cambios."""
    return send(client, user, window_data(open_window(client, user)) | changes)


def role(name):
    return Role.objects.get(name=name)


def ids(*names):
    return [str(role(name).pk) for name in names]


def role_names(user):
    return sorted(r.name for r in roles_of(user))


def person_of(user):
    return Employee.objects.filter(user=user).first()


def snapshot(user):
    """Todo lo que la edición puede cambiar."""
    stored = User.objects.get(pk=user.pk)
    return (
        stored.username,
        stored.first_name,
        stored.last_name,
        stored.password,
        stored.is_active,
        role_names(stored),
        person_of(stored),
    )


def records():
    return list(
        AuditLog.objects.filter(action__startswith="users.", result="ALLOW")
        .order_by("pk")
        .values_list("action", flat=True)
    )


def sign_in(identifier, password=PASSWORD):
    other = Client()
    other.post(reverse("accounts:login"), {"username": identifier, "password": password})
    return other


def is_in(other):
    return other.get(reverse("users:directory")).status_code != 302


def assert_rejected(response, user, before):
    """La ventana sigue abierta: sin cabeceras, sin cambios y sin registro."""
    assert response.status_code == 200
    for header in ("HX-Reswap", "HX-Trigger-After-Swap", "HX-Trigger", "HX-Redirect"):
        assert header not in response.headers
    assert snapshot(user) == before
    assert records() == []
    page = window(response)
    assert page.all("user-password") == []
    return page


def assert_denied(response, actor, user, before):
    assert response.status_code == 403
    assert snapshot(user) == before
    assert records() == []
    (row,) = denials()
    assert (row.user, row.action, row.entity, row.entity_id) == (
        actor,
        "users.manage",
        "user",
        str(user.pk),
    )


# --- el menú de la tarjeta ---


def test_address_of_the_edition(ana):
    assert url(ana) == f"/usuarios/{ana.pk}/editar/"


@pytest.mark.parametrize("query", ["", "?estado=desactivadas"])
def test_card_menu_offers_edit(client, ti, ana, query):
    if query:
        User.objects.filter(pk=ana.pk).update(is_active=False)

    page = page_of(client.get(reverse("users:directory") + query))

    node = card_of(page, "ana.lopez")
    button = node.one("card-menu")
    assert button.attrs == {
        "type": "button",
        "class": "employee-card__menu-button",
        "id": f"user-{ana.pk}-menu",
        "data-ui": "card-menu",
        "data-bs-toggle": "dropdown",
        "aria-expanded": "false",
        "aria-label": "Opciones de ana.lopez",
    }
    assert icons(button) == ["more_vert"]
    (menu,) = [n for n in node.walk() if n.attrs.get("class", "").startswith("dropdown-menu")]
    assert menu.attrs["aria-labelledby"] == f"user-{ana.pk}-menu"
    option, *others = menu.by_tag("button")
    # "Restablecer contraseña", solo en las activas (T627).
    assert [n.attrs["data-ui"] for n in others] == ([] if query else ["card-reset-password"])
    assert option.text == "Editar"
    assert icons(option) == ["edit"]
    assert option.attrs == {
        "type": "button",
        "class": "dropdown-item",
        "data-ui": "card-edit",
        "hx-get": url(ana),
        "hx-target": "#modal-content",
        "hx-swap": "innerHTML",
        "hx-select": "unset",
        "hx-select-oob": "unset",
        "hx-push-url": "false",
        "hx-sync": "this:drop",
    }


def test_own_card_also_offers_edit(client, ti):
    page = page_of(client.get(reverse("users:directory")))

    assert card_of(page, "zzti").one("card-edit").attrs["hx-get"] == url(ti)


def test_users_view_alone_sees_no_menu(client, ana):
    RolePermission.objects.create(
        role=role("RH"), permission=Permission.objects.get(code="users.view"), scope="all"
    )

    page = page_of(get_users(client, account("rh", "RH")))

    assert page.all("card-menu") == page.all("card-edit") == []


# --- la ventana ---


def test_window_comes_with_the_data(client, ti, ana, other_ana):
    response = client.get(url(ana), headers=HX)

    page = window(response)
    assert "no-store" in response["Cache-Control"]
    header = page.one("modal-header")
    assert header.one("modal-title").text == "Editar Usuario"
    assert header.one("modal-description").text == "Actualice la cuenta de acceso."
    assert icons(header) == ["edit", "close"]
    form = page.one("user-form")
    assert form.attrs["hx-post"] == url(ana)
    assert form.attrs["hx-sync"] == "this:drop"
    assert page.one("modal-submit").text == "Guardar Cambios"
    assert value_of(page, "username") == "ana.lopez"
    assert chosen(page, "id_employee") == [str(person_of(ana).pk)]
    assert (value_of(page, "first_name"), value_of(page, "last_name")) == (None, None)
    data = window_data(page)
    assert data["roles"] == ids("Jefe")
    assert data["seen_state"]
    assert page.all("form-error") == []


def test_notice_next_to_the_employee(client, ti, ana):
    page = window(client.get(url(ana), headers=HX))

    notice = page.one("employee-notice")
    assert notice.text == NOTICE
    select = page.one("employee-input")
    assert notice.attrs["id"] in select.attrs["aria-describedby"].split()
    assert "disabled" not in select.attrs


def test_no_notice_without_employee(client, ti):
    page = open_window(client, account("proveedor", "Empleado"))

    assert page.all("employee-notice") == []


def test_own_window_shows_roles_and_employee_without_letting_change_them(client, ti, other_ana):
    Employee.objects.filter(pk=other_ana.pk).update(user=ti)

    page = open_window(client, ti)

    boxes = page.one("roles-input").by_tag("input")
    assert boxes and all("disabled" in box.attrs for box in boxes)
    assert [b.attrs["value"] for b in boxes if "checked" in b.attrs] == ids("TI")
    assert "disabled" in page.one("employee-input").attrs
    assert chosen(page, "id_employee") == [str(other_ana.pk)]
    assert page.all("employee-notice") == []
    assert set(window_data(page)) == {"username", "first_name", "last_name", "seen_state"}


@pytest.mark.parametrize("method", ["get", "post"])
def test_without_htmx_goes_to_the_list_and_saves_nothing(client, ti, ana, method):
    before = snapshot(ana)

    response = getattr(client, method)(url(ana), {"username": "otro", "employee": "ninguno"})

    assert response.status_code == 302
    assert response["Location"] == reverse("users:directory")
    assert snapshot(ana) == before


@pytest.mark.parametrize("method", ["put", "delete"])
def test_other_methods_are_not_allowed(client, ti, ana, method):
    assert getattr(client, method)(url(ana), headers=HX).status_code == 405


@pytest.mark.parametrize("method", ["get", "post"])
def test_account_that_does_not_exist(client, ti, method):
    address = reverse("users:update", args=[999999])

    assert getattr(client, method)(address, headers=HX).status_code == 404


def test_manage_without_view_finds_no_account(client, ti, ana):
    """La cuenta se carga por lo que la persona puede ver, como en el directorio."""
    RolePermission.objects.filter(role=role("TI"), permission__code="users.view").delete()
    before = snapshot(ana)

    assert client.get(url(ana), headers=HX).status_code == 404
    assert send(client, ana, {"username": "otro", "employee": "ninguno"}).status_code == 404
    assert snapshot(ana) == before


# --- guardar ---


def test_new_role_is_on_the_card_and_applies_on_the_next_click(client, ti, ana):
    person = sign_in("ana.lopez")
    employees = reverse("employees:directory")
    assert page_of(person.get(employees)).all("employee-new") == []

    response = save(client, ana, roles=ids("Jefe", "RH"))

    assert_saved(response)
    assert role_names(ana) == ["Empleado", "Jefe", "RH"]
    assert records() == ["users.update"]
    card = card_of(page_of(client.get(reverse("users:directory"))), "ana.lopez")
    assert card.one("card-roles").text == "Jefe · RH"
    assert page_of(person.get(employees)).one("employee-new")

    assert_saved(save(client, ana, roles=ids("Jefe")))
    assert page_of(person.get(employees)).all("employee-new") == []


def test_saving_without_changes_leaves_no_record(client, ti, ana):
    before = snapshot(ana)

    assert_saved(save(client, ana))
    assert_saved(save(client, ti))

    assert snapshot(ana) == before
    assert records() == []


def test_deactivated_employee_and_account_stay_as_they_were(client, ti, ana):
    Employee.objects.filter(user=ana).update(is_active=False)
    User.objects.filter(pk=ana.pk).update(is_active=False)
    before = snapshot(ana)

    assert_saved(save(client, ana))

    assert snapshot(ana) == before
    assert records() == []


def test_another_employee_gets_a_new_password(client, ti, ana, other_ana):
    previous = sign_in("ana.lopez")
    assert is_in(previous)

    response = save(client, ana, employee=str(other_ana.pk))

    password = assert_password_window(response, "Contraseña nueva", "ana.lopez")
    assert person_of(ana) == other_ana
    assert records() == ["users.update", "users.reset_password"]
    assert not is_in(previous)
    assert not is_in(sign_in("ana.lopez"))
    assert not is_in(sign_in("ana.1024@empresa.test"))
    assert not is_in(sign_in("ana.1024@empresa.test", password))
    assert is_in(sign_in("ana.1301@empresa.test", password))


def test_change_in_two_steps_through_no_employee(client, ti, ana, other_ana):
    previous = sign_in("ana.lopez")

    first = assert_password_window(
        save(client, ana, employee="ninguno"), "Contraseña nueva", "ana.lopez"
    )
    assert person_of(ana) is None
    assert not is_in(previous) and not is_in(sign_in("ana.lopez"))

    assert_saved(save(client, ana, employee=str(other_ana.pk)))
    assert is_in(sign_in("ana.1301@empresa.test", first))
    assert records() == ["users.update", "users.reset_password", "users.update"]


def test_first_link_keeps_password_and_session(client, ti, other_ana):
    loose = account("proveedor", "Empleado", first_name="Pedro", last_name="Externo")
    person = sign_in("proveedor")

    assert_saved(save(client, loose, employee=str(other_ana.pk)))

    assert person_of(loose) == other_ana
    assert is_in(person) and is_in(sign_in("ana.1301@empresa.test"))
    assert records() == ["users.update"]


def test_names_of_an_account_without_employee(client, ti):
    loose = account("proveedor", "Empleado", first_name="Pedro", last_name="Externo")

    assert_saved(save(client, loose, first_name="Pablo"))

    assert snapshot(loose)[1:3] == ("Pablo", "Externo")


def test_removing_the_employee_offers_the_stored_name(client, ti, ana):
    User.objects.filter(pk=ana.pk).update(first_name="Anita", last_name="Vieja")
    page = open_window(client, ana)
    assert (value_of(page, "first_name"), value_of(page, "last_name")) == ("Anita", "Vieja")

    save(client, ana, employee="ninguno")

    assert snapshot(ana)[1:3] == ("Anita", "Vieja")


def test_password_is_nowhere_else(client, ti, ana, other_ana, caplog):
    caplog.set_level(logging.DEBUG)
    data = window_data(open_window(client, ana)) | {"employee": str(other_ana.pk)}

    response = send(client, ana, data)

    password = assert_password_window(response, "Contraseña nueva", "ana.lopez")
    again = send(client, ana, data)
    assert_password_not_leaked(
        password,
        client,
        caplog,
        responses=[
            client.get(url(ana), headers=HX),
            again,
            client.get(reverse("users:directory")),
        ],
    )
    assert records() == ["users.update", "users.reset_password"]


# --- errores ---


def test_errors_keep_the_window_open_with_what_was_typed(client, ti, ana):
    account("beto", "Empleado")
    before = snapshot(ana)

    response = save(client, ana, username="Beto", roles=ids("RH"))

    page = assert_rejected(response, ana, before)
    assert errors_by_field(page) == {
        "username": ["Ya existe un usuario con ese nombre de usuario."]
    }
    assert value_of(page, "username") == "Beto"
    assert window_data(page)["roles"] == ids("RH")
    assert page.one("modal-title").text == "Editar Usuario"
    assert by_id(page, "id_username").attrs["aria-invalid"] == "true"


@pytest.mark.parametrize(
    ("happened", "message"),
    [
        ("taken", "Ese empleado ya tiene usuario."),
        ("deactivated", "Ese empleado está dado de baja; reactívalo primero en el directorio."),
    ],
)
def test_chosen_employee_stops_being_free(client, ti, ana, other_ana, happened, message):
    data = window_data(open_window(client, ana)) | {"employee": str(other_ana.pk)}
    if happened == "taken":
        Employee.objects.filter(pk=other_ana.pk).update(user=account("otra", "Empleado"))
    else:
        Employee.objects.filter(pk=other_ana.pk).update(is_active=False)
    before = snapshot(ana)

    page = assert_rejected(send(client, ana, data), ana, before)

    assert errors_by_field(page) == {"employee": [message]}


@pytest.mark.parametrize("what", ["username", "employee", "name", "roles", "state"])
def test_somebody_else_saved_first(client, ti, ana, what):
    data = window_data(open_window(client, ana)) | {"username": "mi.cambio"}
    stored = User.objects.filter(pk=ana.pk)
    if what == "username":
        stored.update(username="ana.otra")
    elif what == "employee":
        Employee.objects.filter(user=ana).update(user=None)
    elif what == "name":
        stored.update(first_name="Otra")
    elif what == "roles":
        set_user_roles(ana, [role("RH")])
    else:
        stored.update(is_active=False)
    before = snapshot(ana)

    response = send(client, ana, data)

    page = assert_rejected(response, ana, before)
    assert page.one("form-error").text == CHANGED
    assert page.all("field-error") == []
    assert value_of(page, "username") == "mi.cambio"
    # Reintentar sin volver a abrir sigue sin guardar.
    assert window_data(page)["seen_state"] == data["seen_state"]


@pytest.mark.parametrize("old_employee", ["free", "taken", "deactivated"])
def test_somebody_else_changed_the_employee_and_here_only_a_role(
    client, ti, ana, other_ana, old_employee
):
    previous = person_of(ana)
    data = window_data(open_window(client, ana)) | {"roles": ids("Jefe", "RH")}
    second = account("otrati", "TI")
    other = Client()
    other.force_login(second)
    password = assert_password_window(
        save(other, ana, employee=str(other_ana.pk)), "Contraseña nueva", "ana.lopez"
    )
    newcomer = sign_in("ana.lopez", password)
    if old_employee == "taken":
        Employee.objects.filter(pk=previous.pk).update(user=account("otra", "Empleado"))
    elif old_employee == "deactivated":
        Employee.objects.filter(pk=previous.pk).update(is_active=False)
    before = snapshot(ana)

    response = send(client, ana, data)

    assert response.status_code == 200
    page = window(response)
    assert page.one("form-error").text == CHANGED
    assert page.all("field-error") == []
    assert snapshot(ana) == before
    assert records() == ["users.update", "users.reset_password"]
    assert is_in(newcomer)


# --- la cuenta propia y los permisos ---


@pytest.mark.parametrize(
    "manipulation", ["more_roles", "fewer_roles", "no_employee", "another_employee"]
)
def test_manipulated_own_account_is_denied(client, ti, other_ana, manipulation):
    Employee.objects.filter(pk=other_ana.pk).update(user=ti)
    free = employee("2000")
    data = window_data(open_window(client, ti))
    data |= {
        "more_roles": {"roles": ids("TI", "RH")},
        "fewer_roles": {"roles": ids("Jefe")},
        "no_employee": {"employee": "ninguno"},
        "another_employee": {"employee": str(free.pk)},
    }[manipulation]
    before = snapshot(ti)

    assert_denied(send(client, ti, data), ti, ti, before)


def test_own_username_can_change(client, ti, other_ana):
    Employee.objects.filter(pk=other_ana.pk).update(user=ti)

    assert_saved(save(client, ti, username="nuevo.ti"))

    assert snapshot(ti)[0] == "nuevo.ti"
    assert role_names(ti) == ["Empleado", "TI"]
    assert person_of(ti) == other_ana
    assert client.get(reverse("users:directory")).status_code == 200


def test_own_account_links_its_first_employee(client, ti, other_ana):
    password = snapshot(ti)[3]

    assert_saved(save(client, ti, employee=str(other_ana.pk)))

    assert person_of(ti) == other_ana
    assert snapshot(ti)[3] == password
    assert client.get(reverse("users:directory")).status_code == 200


@pytest.mark.parametrize("headers", [{}, HX])
def test_rh_is_forbidden_and_only_the_write_is_audited(client, ana, headers):
    user = account("rh", "RH")
    client.force_login(user)
    before = snapshot(ana)

    assert client.get(url(ana), headers=headers).status_code == 403
    assert not denials().exists()

    response = client.post(url(ana), {"username": "x", "employee": "ninguno"}, headers=headers)

    assert response.status_code == 403
    assert snapshot(ana) == before
    assert records() == []
    (row,) = denials()
    assert (row.user, row.action) == (user, "users.manage")


def test_role_lost_with_the_window_open(client, ti, ana):
    data = window_data(open_window(client, ana)) | {"username": "otro"}
    set_user_roles(ti, [role("Empleado")])
    before = snapshot(ana)

    assert send(client, ana, data).status_code == 403

    assert snapshot(ana) == before
    assert records() == []
    assert denials().get().action == "users.manage"
