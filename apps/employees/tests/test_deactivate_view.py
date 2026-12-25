"""Ventana de baja de un empleado (spec 005, US4). Lo que hace el servicio ya lo prueba
`test_deactivation.py`."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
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
    chosen,
    denials,
    employee,
    get_directory,
    icons,
    page_of,
    refreshers,
    window,
)

pytestmark = pytest.mark.django_db

DONE = "Empleado dado de baja."
ALREADY = "Este empleado ya estaba dado de baja."
GONE = "Este empleado ya está dado de baja."
SELF = "No puedes darte de baja a ti mismo."
IT_ONLY = "Solo una persona de TI puede dar de baja a otra persona de TI."
CHANGED = "La cuenta de este empleado acaba de cambiar. No se guardó nada: vuelva a intentarlo."
HIDDEN = "Dejará de aparecer en el directorio general."
ACCOUNT = "Su cuenta se desactivará y ya no podrá entrar a la intranet."
ONE = (
    "1 persona tiene a este empleado como jefe directo. "
    "Conservará el vínculo hasta que se le asigne otro jefe."
)
THREE = (
    "3 personas tienen a este empleado como jefe directo. "
    "Conservarán el vínculo hasta que se les asigne otro jefe."
)
KEPT = "Sus datos no se borran."


@pytest.fixture
def rh(client):
    user = account("gestor", "RH")
    client.force_login(user)
    return user


@pytest.fixture
def ana():
    return employee("0100", first_name="Ana", last_name="López", user=account("alopez", "Jefe"))


def url(person):
    return reverse("employees:deactivate", args=[person.pk])


def open_window(client, person):
    response = client.get(url(person), headers=HX)
    assert "no-store" in response["Cache-Control"]
    page = window(response)
    assert page.one("deactivate-modal")
    return page


def confirm(client, person, headers=HX):
    return client.post(url(person), headers=headers)


def state():
    return (
        list(Employee.objects.order_by("pk").values()),
        list(User.objects.order_by("pk").values("pk", "is_active")),
        AuditLog.objects.count(),
    )


def consequences(page):
    return [item.text for item in page.one("consequences").by_tag("li")]


def assert_blocked(page, reason, name="Ana López"):
    """Solo explica y deja cerrar: sin formulario, sin consecuencias."""
    assert page.one("modal-title").text == "Dar de Baja Empleado"
    assert page.one("modal-description").text == "No se puede dar de baja a este empleado."
    assert page.one("block-reason").text == reason
    assert name in page.one("deactivate-modal").text
    assert page.by_tag("form") == []
    assert page.all("consequences") == page.all("confirm-question") == []
    assert page.all("modal-submit") == []
    assert [button.attrs["data-ui"] for button in page.by_tag("button")] == [
        "modal-close",
        "modal-cancel",
    ]
    cancel = page.one("modal-cancel")
    assert cancel.text == "Cerrar"
    assert "autofocus" in cancel.attrs
    assert cancel.attrs["data-bs-dismiss"] == "modal"


# --- el menú de la tarjeta ---


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_menu_offers_to_deactivate_after_editing(client, ana, role):
    page = page_of(get_directory(client, account("gestor", role)))

    (card,) = page.all("employee-card")
    (options,) = card.by_tag("ul")
    edit, deactivate = options.by_tag("button")
    assert deactivate.text == "Dar de baja"
    assert icons(deactivate) == ["person_off"]
    assert deactivate.attrs == {
        **edit.attrs,
        "data-ui": "card-deactivate",
        "hx-get": f"/empleados/{ana.pk}/baja/",
    }


@pytest.mark.parametrize("role", ["Empleado", "Jefe"])
def test_menu_is_not_offered_without_manage(client, ana, role):
    page = page_of(get_directory(client, account("lector", role)))

    assert page.all("card-deactivate") == []
    assert "Dar de baja" not in page.spoken


# --- la ventana ---


def test_window_warns_of_every_consequence_and_changes_nothing(client, rh, ana):
    for number in ("0101", "0102", "0103"):
        employee(number, manager=ana)
    employee("0104", manager=ana, is_active=False)
    before = state()

    page = open_window(client, ana)

    assert page.one("modal-title").text == "Dar de Baja Empleado"
    assert page.one("modal-title").attrs["id"] == "modal-title"
    assert page.one("modal-description").text == "Revise las consecuencias antes de confirmar."
    assert icons(page.one("modal-header")) == ["person_off", "close"]
    assert page.one("confirm-question").text == "¿Dar de baja a Ana López (E-0100)?"
    assert consequences(page) == [HIDDEN, ACCOUNT, THREE, KEPT]
    (form,) = page.by_tag("form")
    assert form.attrs["hx-post"] == f"/empleados/{ana.pk}/baja/"
    assert form.attrs["hx-target"] == "#modal-content"
    assert form.attrs["hx-swap"] == "innerHTML"
    assert form.attrs["hx-sync"] == "this:drop"
    assert form.attrs["hx-disabled-elt"] == "find [data-ui='modal-submit']"
    assert "csrfmiddlewaretoken" in [n.attrs.get("name") for n in form.by_tag("input")]
    cancel, submit = page.one("modal-footer").by_tag("button")
    assert (cancel.text, cancel.attrs["type"]) == ("Cancelar", "button")
    assert "autofocus" in cancel.attrs
    assert cancel.attrs["data-bs-dismiss"] == "modal"
    assert (submit.text, submit.attrs["type"]) == ("Dar de baja", "submit")
    assert "window__submit--danger" in submit.attrs["class"].split()
    assert "autofocus" not in submit.attrs
    assert icons(submit) == ["person_off"]
    assert page.all("block-reason") == []
    assert state() == before


def test_one_subordinate_and_no_account(client, rh):
    luis = employee("0200", first_name="Luis")
    employee("0201", manager=luis)

    page = open_window(client, luis)

    assert consequences(page) == [HIDDEN, ONE, KEPT]
    assert "cuenta" not in page.one("deactivate-modal").text


def test_an_inactive_account_is_not_mentioned(client, rh, ana):
    User.objects.filter(pk=ana.user_id).update(is_active=False)

    page = open_window(client, ana)

    assert consequences(page) == [HIDDEN, KEPT]
    assert "cuenta" not in page.one("deactivate-modal").text


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_nobody_deactivates_themselves(client, ana, role):
    actor = account("gestor", role)
    me = employee("0300", first_name="Rosa", last_name="Vega", user=actor)
    client.force_login(actor)

    assert_blocked(open_window(client, me), SELF, name="Rosa Vega")


def test_only_it_deactivates_it(client, rh):
    pepe = employee("0300", user=account("pti", "TI"))

    assert_blocked(open_window(client, pepe), IT_ONLY, name="Ana Prueba")

    client.force_login(account("otro", "TI"))
    page = open_window(client, pepe)
    assert page.all("block-reason") == []
    assert page.one("modal-submit").text == "Dar de baja"


def test_window_of_somebody_already_deactivated(client, rh, ana):
    Employee.objects.filter(pk=ana.pk).update(is_active=False)

    assert_blocked(open_window(client, ana), GONE)


# --- confirmar ---


def test_confirm_updates_list_and_total_keeping_search_filters_and_page(client, rh):
    people = [employee(f"{n:04}", first_name=f"Persona{n}") for n in range(1, 9)]
    employee("0900", first_name="Otra")
    query = "?q=Persona&mostrar=6&pagina=2"
    page = page_of(client.get(reverse("employees:directory") + query))
    assert card_names(page) == ["Persona7 Prueba", "Persona8 Prueba"]
    (refresher,) = refreshers(page)

    assert_saved(confirm(client, people[7]), DONE)

    page = page_of(client.get(refresher.attrs["hx-get"], headers=HX))
    assert card_names(page) == ["Persona7 Prueba"]
    assert page.one("directory-count").text == "8 empleados"
    assert page.one("filter-search").attrs["value"] == "Persona"
    assert chosen(page, "page-size") == ["6"]
    (current,) = [n for n in page.all("page-item") if n.attrs.get("aria-current") == "page"]
    assert current.text == "2"


def test_confirming_again_informs_and_writes_nothing(client, rh, ana):
    assert_saved(confirm(client, ana), DONE)
    before = state()

    assert_saved(confirm(client, ana), ALREADY, level="warning")

    assert state() == before


def test_account_changed_meanwhile_shows_the_window_again(client, rh, ana, monkeypatch):
    real = services.deactivate_employee

    def changed_first(actor, person):
        Employee.objects.filter(pk=person.pk).update(user=None, first_name="Anita")
        return real(actor, person)

    monkeypatch.setattr(services, "deactivate_employee", changed_first)

    response = confirm(client, ana)

    assert "HX-Trigger-After-Swap" not in response.headers
    assert "HX-Reswap" not in response.headers
    page = window(response)
    (alert,) = [n for n in page.walk() if n.attrs.get("role") == "alert"]
    assert alert.text == CHANGED
    # Con los datos recién leídos.
    assert page.one("confirm-question").text == "¿Dar de baja a Anita López (E-0100)?"
    assert consequences(page) == [HIDDEN, KEPT]
    assert Employee.objects.get(pk=ana.pk).is_active
    assert not AuditLog.objects.filter(action="employees.deactivate").exists()


# --- envíos sin permiso o bloqueados ---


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


@pytest.mark.parametrize("headers", [{}, HX])
@pytest.mark.parametrize("case", ["self", "it"])
def test_blocked_send_is_forbidden_and_audited(client, rh, case, headers):
    user = rh if case == "self" else account("pti", "TI")
    person = employee("0300", user=user)
    AuditLog.objects.all().delete()

    assert_forbidden(client, rh, person, headers)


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
    address = reverse("employees:deactivate", args=[ana.pk + 1000])

    assert getattr(client, method)(address, headers=headers).status_code == 404
    assert state() == before


@pytest.mark.parametrize("method", ["put", "delete"])
def test_other_methods_are_not_allowed(client, rh, ana, method):
    assert getattr(client, method)(url(ana), headers=HX).status_code == 405


# --- la persona dada de baja ---


@pytest.mark.parametrize("headers", [{}, HX])
def test_the_open_session_ends_and_cannot_log_in_again(client, rh, ana, headers):
    other = Client()
    directory = reverse("employees:directory")
    login = reverse("accounts:login")
    for identifier in ("alopez", ana.email):
        assert other.login(username=identifier, password=PASSWORD)
    assert other.get(directory).status_code == 200

    assert_saved(confirm(client, ana), DONE)

    response = other.get(directory, headers=headers)
    if headers:
        assert response.status_code == 204
        assert response["HX-Redirect"].startswith(login)
    else:
        assert response.status_code == 302
        assert response["Location"].startswith(login)
    for identifier in ("alopez", ana.email):
        assert not other.login(username=identifier, password=PASSWORD)


def test_the_person_is_no_longer_listed_for_an_employee_account(client, rh, ana):
    reader = account("lector", "Empleado")
    assert card_names(page_of(get_directory(client, reader))) == ["Ana López"]
    client.force_login(rh)

    assert_saved(confirm(client, ana), DONE)

    for query in ("", "?q=Ana+López", "?q=E-0100"):
        assert card_names(page_of(get_directory(client, reader, query))) == []
