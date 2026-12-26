"""Ventana de reactivación y empleados dados de baja en el directorio (spec 005, US5). Lo que hace
el servicio ya lo prueba `test_deactivation.py`."""

import pytest
from django.contrib.auth import SESSION_KEY
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.tests.test_admin import change_data, change_url
from apps.audit.models import AuditLog
from apps.authz.models import Role
from apps.authz.services import set_user_roles
from apps.employees import services
from apps.employees.models import Employee
from apps.employees.tests.helpers import (
    HX,
    PASSWORD,
    account,
    assert_saved,
    card_names,
    denials,
    employee,
    filled,
    get_directory,
    icons,
    page_of,
    refreshers,
    stored,
    window,
)
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db

DONE = "Empleado reactivado."
ALREADY = "Este empleado ya estaba activo."
ACTIVE = "Este empleado ya está activo."
BACK = "Volverá al directorio de todos con los datos que tenía."
ACCOUNT = "Su cuenta seguirá desactivada hasta que TI la active."
LABEL = "Dado de baja"


@pytest.fixture
def rh(client):
    user = account("gestor", "RH")
    client.force_login(user)
    return user


@pytest.fixture
def ana(rh):
    """Dada de baja por la vía real, así que su cuenta queda desactivada."""
    person = employee("0100", first_name="Ana", last_name="López", user=account("alopez", "Jefe"))
    services.deactivate_employee(rh, person)
    AuditLog.objects.all().delete()
    person.refresh_from_db()
    return person


def url(person):
    return reverse("employees:reactivate", args=[person.pk])


def open_window(client, person):
    response = client.get(url(person), headers=HX)
    assert "no-store" in response["Cache-Control"]
    page = window(response)
    assert page.one("reactivate-modal")
    return page


def confirm(client, person, headers=HX):
    return client.post(url(person), headers=headers)


def state():
    return (
        list(Employee.objects.order_by("pk").values()),
        list(User.objects.order_by("pk").values("pk", "is_active", "password")),
        AuditLog.objects.count(),
    )


def consequences(page):
    return [item.text for item in page.one("consequences").by_tag("li")]


def can_log_in(identifier):
    """Entra por la pantalla de acceso, con un navegador nuevo."""
    visitor = Client()
    visitor.post(reverse("accounts:login"), {"username": identifier, "password": PASSWORD})
    return SESSION_KEY in visitor.session


# --- la tarjeta ---


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_deactivated_card_is_labelled_and_offers_edit_and_reactivate(client, ana, role):
    page = page_of(get_directory(client, account("otro", role), "?estado=bajas"))

    (card,) = page.all("employee-card")
    assert card.one("card-status").text == LABEL
    (options,) = card.by_tag("ul")
    edit, reactivate = options.by_tag("button")
    assert (edit.text, reactivate.text) == ("Editar", "Reactivar")
    assert icons(reactivate) == ["person_check"]
    assert reactivate.attrs == {
        **edit.attrs,
        "data-ui": "card-reactivate",
        "hx-get": f"/empleados/{ana.pk}/reactivar/",
    }
    assert page.all("card-deactivate") == []


def test_active_card_keeps_edit_and_deactivate_without_label(client, rh):
    employee("0001")

    (card,) = page_of(get_directory(client, rh)).all("employee-card")

    (options,) = card.by_tag("ul")
    assert [b.text for b in options.by_tag("button")] == ["Editar", "Dar de baja"]
    assert card.all("card-status") == card.all("card-reactivate") == []
    assert LABEL not in card.spoken


# --- la ventana ---


def test_window_warns_of_the_consequences_and_changes_nothing(client, rh, ana):
    before = state()

    page = open_window(client, ana)

    assert page.one("modal-title").text == "Reactivar Empleado"
    assert page.one("modal-title").attrs["id"] == "modal-title"
    assert page.one("modal-description").text == "Revise las consecuencias antes de confirmar."
    assert icons(page.one("modal-header")) == ["person_check", "close"]
    assert page.one("confirm-question").text == "¿Reactivar a Ana López (E-0100)?"
    assert consequences(page) == [BACK, ACCOUNT]
    (form,) = page.by_tag("form")
    assert form.attrs["method"] == "post"
    assert form.attrs["hx-post"] == f"/empleados/{ana.pk}/reactivar/"
    assert form.attrs["hx-target"] == "#modal-content"
    assert form.attrs["hx-swap"] == "innerHTML"
    assert form.attrs["hx-sync"] == "this:drop"
    assert form.attrs["hx-disabled-elt"] == "find [data-ui='modal-submit']"
    assert "csrfmiddlewaretoken" in [n.attrs.get("name") for n in form.by_tag("input")]
    cancel, submit = page.one("modal-footer").by_tag("button")
    assert (cancel.text, cancel.attrs["type"]) == ("Cancelar", "button")
    assert cancel.attrs["class"] == "window__cancel"
    assert cancel.attrs["data-bs-dismiss"] == "modal"
    assert "autofocus" in cancel.attrs
    assert (submit.text, submit.attrs["type"]) == ("Reactivar", "submit")
    # El estilo del alta, no el de peligro.
    assert submit.attrs["class"] == "window__submit"
    assert page.all("block-reason") == []
    assert state() == before


def test_without_account_it_is_not_mentioned(client, rh):
    luis = employee("0200", first_name="Luis", is_active=False)

    page = open_window(client, luis)

    assert consequences(page) == [BACK]
    assert "cuenta" not in page.one("reactivate-modal").text


def test_window_of_somebody_already_active_only_explains(client, rh):
    luis = employee("0200", first_name="Luis", user=account("lprueba", "Jefe"))
    before = state()

    page = open_window(client, luis)

    assert page.one("modal-title").text == "Reactivar Empleado"
    assert page.one("modal-description").text == "No se puede reactivar a este empleado."
    assert page.one("block-reason").text == ACTIVE
    assert "Luis Prueba" in page.one("reactivate-modal").text
    assert page.by_tag("form") == []
    assert page.all("consequences") == page.all("confirm-question") == []
    assert [b.attrs["data-ui"] for b in page.by_tag("button")] == ["modal-close", "modal-cancel"]
    cancel = page.one("modal-cancel")
    assert cancel.text == "Cerrar"
    assert "autofocus" in cancel.attrs
    assert state() == before


# --- confirmar ---


def test_confirm_reactivates_with_the_same_data_and_updates_the_list(client, rh, ana):
    employee("0900", first_name="Otra", is_active=False)
    before = stored(ana)
    accounts = state()[1]
    page = page_of(client.get(reverse("employees:directory") + "?estado=bajas&mostrar=6"))
    assert card_names(page) == ["Ana López", "Otra Prueba"]
    (refresher,) = refreshers(page)

    assert_saved(confirm(client, ana), DONE)

    assert stored(ana) == {**before, "is_active": True}
    assert state()[1] == accounts
    (row,) = AuditLog.objects.all()
    assert (row.user, row.action, row.result) == (rh, "employees.reactivate", "ALLOW")
    # La lista se vuelve a pedir en el mismo estado.
    page = page_of(client.get(refresher.attrs["hx-get"], headers=HX))
    assert card_names(page) == ["Otra Prueba"]
    assert page.one("list-title").text == "Colaboradores Dados de Baja"
    assert page.one("directory-count").text == "1 empleado"


def test_confirming_again_informs_and_writes_nothing(client, rh, ana):
    assert_saved(confirm(client, ana), DONE)
    before = state()

    assert_saved(confirm(client, ana), ALREADY, level="warning")

    assert state() == before


def test_returns_to_everybody_and_logs_in_only_after_it_activates_the_account(client, rh, ana):
    reader = account("lector", "Empleado")
    user = ana.user
    password = User.objects.get(pk=user.pk).password
    assert card_names(page_of(get_directory(client, reader))) == []
    client.force_login(rh)

    assert_saved(confirm(client, ana), DONE)

    assert card_names(page_of(get_directory(client, reader))) == ["Ana López"]
    assert not can_log_in("alopez")

    client.force_login(account("sistemas", "TI"))
    user.refresh_from_db()
    response = client.post(change_url(user), change_data(client, user, is_active="on"))
    assert response.status_code == 302

    assert User.objects.get(pk=user.pk).password == password
    for identifier in ("alopez", ana.email):
        assert can_log_in(identifier)


# --- editar a un dado de baja ---


def test_editing_is_audited_and_does_not_reactivate(client, rh, ana):
    # La ventana exige departamento y sucursal para guardar.
    Employee.objects.filter(pk=ana.pk).update(
        department=Department.objects.create(name="Sistemas"),
        branch=Branch.objects.create(name="Matriz"),
    )
    accounts = state()[1]
    address = reverse("employees:update", args=[ana.pk])
    data = filled(window(client.get(address, headers=HX)))

    response = client.post(address, {**data, "phone": "999"}, headers=HX)

    assert_saved(response, "Cambios guardados.")
    saved = Employee.objects.get(pk=ana.pk)
    assert (saved.phone, saved.is_active) == ("999", False)
    assert state()[1] == accounts
    (row,) = AuditLog.objects.all()
    assert (row.user, row.action, row.result) == (rh, "employees.update", "ALLOW")
    assert row.data == {"changes": {"phone": {"old": "555", "new": "999"}}}


# --- sin permiso ---


def assert_forbidden(client, actor, person, headers):
    before = state()[:2]

    assert confirm(client, person, headers).status_code == 403

    assert state()[:2] == before
    (row,) = AuditLog.objects.all()
    assert (row.user, row.action, row.result) == (actor, "employees.manage", "DENY")


@pytest.mark.parametrize("headers", [{}, HX])
@pytest.mark.parametrize("role", ["Empleado", "Jefe"])
def test_without_manage_is_forbidden_and_only_the_write_is_audited(client, ana, role, headers):
    actor = account("lector", role)
    client.force_login(actor)

    assert client.get(url(ana), headers=headers).status_code == 403
    assert not denials().exists()
    assert_forbidden(client, actor, ana, headers)


@pytest.mark.parametrize("headers", [{}, HX])
def test_role_lost_with_the_window_open(client, rh, ana, headers):
    open_window(client, ana)
    set_user_roles(rh, Role.objects.filter(name="Empleado"))
    AuditLog.objects.all().delete()

    assert_forbidden(client, rh, ana, headers)


def test_without_htmx_goes_to_the_directory_and_changes_nothing(client, rh, ana):
    before = state()

    for method in (client.get, client.post):
        response = method(url(ana))
        assert response.status_code == 302
        assert response["Location"] == reverse("employees:directory")

    assert state() == before


@pytest.mark.parametrize("headers", [{}, HX])
@pytest.mark.parametrize("method", ["get", "post"])
def test_unknown_employee_is_not_found(client, rh, ana, method, headers):
    before = state()
    address = reverse("employees:reactivate", args=[ana.pk + 1000])

    assert getattr(client, method)(address, headers=headers).status_code == 404
    assert state() == before


@pytest.mark.parametrize("method", ["put", "delete"])
def test_other_methods_are_not_allowed(client, rh, ana, method):
    assert getattr(client, method)(url(ana), headers=HX).status_code == 405


# --- las sesiones de antes de la baja (T532, FR-037) ---


def test_a_session_from_before_the_deactivation_does_not_come_back(client, rh):
    """Baja por error, deshecha el mismo día con el navegador de Ana todavía abierto."""
    user = account("alopez", "Jefe")
    person = employee("0100", first_name="Ana", last_name="López", user=user)
    visitor, colleague = Client(), Client()
    visitor.force_login(user)
    colleague.force_login(account("lector", "Empleado"))
    directory = reverse("employees:directory")
    assert visitor.get(directory).status_code == 200

    assert_saved(
        client.post(reverse("employees:deactivate", args=[person.pk]), headers=HX),
        "Empleado dado de baja.",
    )
    assert_saved(confirm(client, person), DONE)
    console = Client()
    console.force_login(account("sistemas", "TI"))
    user.refresh_from_db()
    response = console.post(change_url(user), change_data(console, user, is_active="on"))
    assert response.status_code == 302

    response = visitor.get(directory)
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("accounts:login"))
    assert colleague.get(directory).status_code == client.get(directory).status_code == 200
    assert can_log_in("alopez")
