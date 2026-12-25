"""Edición de empleados desde el directorio (spec 005, US3)."""

from datetime import date

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.authz.models import Role
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.employees.tests.helpers import (
    HX,
    PASSWORD,
    account,
    by_id,
    card_names,
    chosen,
    date_data,
    denials,
    employee,
    errors_by_field,
    get_directory,
    icons,
    page_of,
    refreshers,
    value_of,
    window,
)
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db

TODAY = date(2026, 12, 25)


@pytest.fixture(autouse=True)
def frozen_today(monkeypatch):
    monkeypatch.setattr(timezone, "localdate", lambda *args, **kwargs: TODAY)


@pytest.fixture
def rh(client):
    user = account("gestor", "RH")
    client.force_login(user)
    return user


@pytest.fixture
def ana():
    return employee(
        "0100",
        first_name="Ana",
        last_name="López",
        position="Analista",
        email="ana@lopezcastro.com",
        phone="555 100",
        birth_date=date(1990, 5, 17),
        hire_date=date(2020, 1, 6),
        department=Department.objects.create(name="Sistemas"),
        branch=Branch.objects.create(name="Matriz"),
        manager=employee("0001", first_name="Tomás", last_name="Ruiz"),
    )


def url(person):
    return reverse("employees:update", args=[person.pk])


def open_window(client, person):
    return client.get(url(person), headers=HX)


def filled(page):
    """Lo que enviaría el navegador al guardar la ventana tal como se abrió."""
    data = {}
    form = page.one("employee-form")
    for node in form.by_tag("input"):
        if node.attrs["name"] != "csrfmiddlewaretoken":
            data[node.attrs["name"]] = node.attrs.get("value", "")
    for node in form.by_tag("select"):
        data[node.attrs["name"]] = "".join(chosen(form, node.attrs["id"]))
    return data


def send(client, person, **changes):
    """Abre la ventana de `person`, cambia lo indicado y la envía."""
    data = filled(window(open_window(client, person)))
    assert changes.keys() <= data.keys()
    return client.post(url(person), {**data, **changes}, headers=HX)


def stored(person):
    return Employee.objects.values().get(pk=person.pk)


def updates():
    return AuditLog.objects.filter(action="employees.update")


def assert_saved(response):
    assert response.status_code == 200
    assert response["HX-Reswap"] == "none"
    assert response["HX-Trigger-After-Swap"] == "employees-changed, modal-close"
    assert " ".join(response.content.decode().split()) == (
        '<div id="messages" class="messages" data-ui="messages" role="status"'
        ' hx-swap-oob="innerHTML"> <div class="alert alert-success">Cambios guardados.</div>'
        " </div>"
    )


def assert_rejected(response, person, before):
    """La ventana sigue abierta: sin cabeceras, sin guardar y sin auditoría."""
    assert response.status_code == 200
    for header in ("HX-Reswap", "HX-Trigger-After-Swap", "HX-Trigger", "HX-Redirect"):
        assert header not in response.headers
    assert stored(person) == before
    assert not updates().exists()


# --- el menú de la tarjeta ---


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_every_card_has_its_menu_for_who_manages(client, ana, role):
    page = page_of(get_directory(client, account("gestor", role)))

    cards = page.all("employee-card")
    assert [card.one("card-name").text for card in cards] == ["Ana López", "Tomás Ruiz"]
    assert len(page.all("card-menu")) == len(page.all("card-edit")) == 2
    button = cards[0].one("card-menu")
    assert button.attrs == {
        "type": "button",
        "class": "employee-card__menu-button",
        "id": f"employee-{ana.pk}-menu",
        "data-ui": "card-menu",
        "data-bs-toggle": "dropdown",
        "aria-expanded": "false",
        "aria-label": "Opciones de Ana López",
    }
    assert icons(button) == ["more_vert"]
    (options,) = cards[0].by_tag("ul")
    # `app.js` devuelve el foco a este botón al cerrar la ventana.
    assert options.attrs["aria-labelledby"] == button.attrs["id"]
    edit = options.one("card-edit")
    assert edit.text == "Editar"
    assert icons(edit) == ["edit"]
    assert edit.attrs == {
        "type": "button",
        "class": "dropdown-item",
        "data-ui": "card-edit",
        "hx-get": f"/empleados/{ana.pk}/editar/",
        "hx-target": "#modal-content",
        "hx-swap": "innerHTML",
        "hx-select": "unset",
        "hx-select-oob": "unset",
        "hx-push-url": "false",
        "hx-sync": "this:drop",
    }


@pytest.mark.parametrize("role", ["Empleado", "Jefe"])
def test_cards_have_no_menu_without_manage(client, ana, role):
    page = page_of(get_directory(client, account("lector", role)))

    assert len(page.all("employee-card")) == 2
    assert page.all("card-menu") == page.all("card-edit") == []
    assert "Editar" not in page.spoken


# --- la ventana ---


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_window_is_the_one_for_new_employees_with_the_data_loaded(client, ana, role):
    client.force_login(account("gestor", role))

    response = open_window(client, ana)

    page = window(response)
    assert "no-store" in response["Cache-Control"]
    title = page.one("modal-title")
    assert (title.tag, title.attrs["id"], title.text) == ("h2", "modal-title", "Editar Empleado")
    assert page.one("modal-description").text == (
        "Actualice la información del colaborador en el sistema."
    )
    assert icons(page.one("modal-header")) == ["edit", "close"]
    assert page.one("modal-submit").text == "Guardar Cambios"
    assert page.one("employee-form").attrs["hx-post"] == f"/empleados/{ana.pk}/editar/"
    assert filled(page) == {
        "employee_number": "E-0100",
        "position": "Analista",
        "first_name": "Ana",
        "last_name": "López",
        "email": "ana@lopezcastro.com",
        "phone": "555 100",
        **date_data("birth_date", 17, 5, 1990),
        **date_data("hire_date", 6, 1, 2020),
        "department": str(ana.department_id),
        "branch": str(ana.branch_id),
        "manager": str(ana.manager_id),
    }
    assert page.all("field-error") == []
    # El aviso de que con ese correo se entra a la intranet (escenario 3).
    assert by_id(page, "id_email").attrs["aria-describedby"] == "id_email_helptext"

    new = window(client.get(reverse("employees:create"), headers=HX))
    assert [n.attrs["data-ui"] for n in page.walk() if "data-ui" in n.attrs] == [
        n.attrs["data-ui"] for n in new.walk() if "data-ui" in n.attrs
    ]
    assert [n.text for n in page.by_tag("label")] == [n.text for n in new.by_tag("label")]


@pytest.mark.parametrize("method", ["get", "post"])
def test_without_htmx_goes_to_the_directory_and_saves_nothing(client, rh, ana, method):
    before = stored(ana)
    data = {**filled(window(open_window(client, ana))), "phone": "999"}

    response = getattr(client, method)(url(ana), data if method == "post" else {})

    assert response.status_code == 302
    assert response["Location"] == reverse("employees:directory")
    assert stored(ana) == before
    assert not updates().exists()


@pytest.mark.parametrize("method", ["put", "delete"])
def test_other_methods_are_not_allowed(client, rh, ana, method):
    assert getattr(client, method)(url(ana), headers=HX).status_code == 405


@pytest.mark.parametrize("headers", [{}, HX])
@pytest.mark.parametrize("method", ["get", "post"])
def test_unknown_employee_is_not_found(client, rh, ana, method, headers):
    before = stored(ana)
    address = reverse("employees:update", args=[ana.pk + 1000])

    assert getattr(client, method)(address, headers=headers).status_code == 404

    assert stored(ana) == before
    assert not updates().exists()


# --- guardar ---


def test_department_and_manager_change_in_a_single_record(client, rh, ana):
    systems, boss = ana.department, ana.manager
    finance = Department.objects.create(name="Finanzas")
    rosa = employee("0002", first_name="Rosa", last_name="Vega")
    before = stored(ana)

    response = send(client, ana, department=str(finance.pk), manager=str(rosa.pk))

    assert_saved(response)
    assert stored(ana) == {**before, "department_id": finance.pk, "manager_id": rosa.pk}
    (row,) = AuditLog.objects.filter(action__startswith="employees.")
    assert (row.action, row.user, row.entity, row.entity_id, row.result) == (
        "employees.update",
        rh,
        "employee",
        str(ana.pk),
        "ALLOW",
    )
    assert row.data == {
        "changes": {
            "department": {
                "old": {"id": systems.pk, "label": "Sistemas"},
                "new": {"id": finance.pk, "label": "Finanzas"},
            },
            "manager": {
                "old": {"id": boss.pk, "label": str(boss)},
                "new": {"id": rosa.pk, "label": str(rosa)},
            },
        }
    }


def test_list_keeps_search_filters_and_page_after_saving(client, rh):
    branch = Branch.objects.create(name="Matriz")
    department = Department.objects.create(name="Sistemas")
    people = [
        employee(f"{n:04}", first_name=f"Persona{n}", branch=branch, department=department)
        for n in range(1, 9)
    ]
    query = f"?q=Persona&sucursal={branch.pk}&departamento={department.pk}&mostrar=6&pagina=2"
    page = page_of(client.get(reverse("employees:directory") + query))
    assert card_names(page) == ["Persona7 Prueba", "Persona8 Prueba"]
    (refresher,) = refreshers(page)

    assert_saved(send(client, people[7], position="Gerente", phone="777"))

    page = page_of(client.get(refresher.attrs["hx-get"], headers=HX))
    assert card_names(page) == ["Persona7 Prueba", "Persona8 Prueba"]
    card = page.all("employee-card")[1]
    assert card.one("card-position").text == "Gerente"
    assert card.one("card-phone").text == "777"
    assert page.one("filter-search").attrs["value"] == "Persona"
    assert chosen(page, "filter-branch") == [str(branch.pk)]
    assert chosen(page, "filter-department") == [str(department.pk)]
    assert chosen(page, "page-size") == ["6"]
    (current,) = [n for n in page.all("page-item") if n.attrs.get("aria-current") == "page"]
    assert current.text == "2"


def test_the_new_email_logs_in_and_the_old_one_does_not(client, rh, ana):
    user = User.objects.create_user("ana.lopez", password=PASSWORD)
    Employee.objects.filter(pk=ana.pk).update(user=user)
    assert client.login(username="ana@lopezcastro.com", password=PASSWORD)
    client.force_login(rh)

    assert_saved(send(client, ana, email=" Ana.Lopez@LopezCastro.com "))

    client.logout()
    assert not client.login(username="ana@lopezcastro.com", password=PASSWORD)
    assert client.login(username="ana.lopez@lopezcastro.com", password=PASSWORD)
    assert Employee.objects.get(pk=ana.pk).user == user


def test_saving_without_changes_closes_and_logs_nothing(client, rh, ana):
    before = stored(ana)

    assert_saved(send(client, ana))

    assert stored(ana) == before
    assert not updates().exists()


def test_inactive_branch_and_deactivated_manager_are_kept(client, rh, ana):
    Branch.objects.filter(pk=ana.branch_id).update(is_active=False)
    Employee.objects.filter(pk=ana.manager_id).update(is_active=False)
    before = stored(ana)

    page = window(open_window(client, ana))

    assert chosen(page, "id_branch") == [str(ana.branch_id)]
    (boss,) = [o for o in by_id(page, "id_manager").by_tag("option") if "selected" in o.attrs]
    assert boss.text == "Tomás Ruiz (E-0001) · Dado de baja"
    assert_saved(send(client, ana, phone="999"))
    assert stored(ana) == {**before, "phone": "999"}
    assert updates().get().data == {"changes": {"phone": {"old": "555 100", "new": "999"}}}


# --- errores ---


def test_nobody_is_their_own_manager(client, rh, ana):
    before = stored(ana)

    response = send(client, ana, manager=str(ana.pk))

    assert_rejected(response, ana, before)
    page = window(response)
    assert list(errors_by_field(page)) == ["manager"]
    assert page.one("modal-title").text == "Editar Empleado"
    assert page.one("modal-submit").text == "Guardar Cambios"
    assert page.one("employee-form").attrs["hx-post"] == f"/empleados/{ana.pk}/editar/"


def test_manager_cycle_is_rejected_under_its_field(client, rh, ana):
    luis = employee("0002", first_name="Luis", manager=ana)
    before = stored(ana)

    response = send(client, ana, manager=str(luis.pk), phone="999")

    assert_rejected(response, ana, before)
    page = window(response)
    assert errors_by_field(page) == {"manager": ["Ese jefe forma un ciclo de jefes."]}
    assert chosen(page, "id_manager") == [str(luis.pk)]
    assert value_of(page, "phone") == "999"


def test_number_and_email_of_somebody_else(client, rh, ana):
    before = stored(ana)

    response = send(client, ana, employee_number=" e-0001 ", email=" E0001@Empresa.test ")

    assert_rejected(response, ana, before)
    assert errors_by_field(window(response)) == {
        "employee_number": ["Ya existe un empleado con ese número."],
        "email": ["Ese correo ya pertenece a otro empleado."],
    }


def test_stored_date_out_of_range_is_shown_and_must_be_corrected(client, rh, ana):
    Employee.objects.filter(pk=ana.pk).update(birth_date=date(1910, 4, 2))
    before = stored(ana)

    page = window(open_window(client, ana))
    assert date_data("birth_date", 2, 4, 1910).items() <= filled(page).items()

    response = send(client, ana, phone="999")
    assert_rejected(response, ana, before)
    assert errors_by_field(window(response)) == {
        "birth_date": ["La fecha de nacimiento no puede ser de hace más de 100 años."]
    }

    assert_saved(send(client, ana, birth_date_year="1970"))
    assert stored(ana) == {**before, "birth_date": date(1970, 4, 2)}


def test_missing_department_and_branch_must_be_chosen(client, rh, ana):
    """Los dejó vacíos la consola (spec, casos borde)."""
    Employee.objects.filter(pk=ana.pk).update(department=None, branch=None)
    before = stored(ana)

    response = send(client, ana, phone="999")

    assert_rejected(response, ana, before)
    assert errors_by_field(window(response)) == {
        "department": ["Este campo es obligatorio."],
        "branch": ["Este campo es obligatorio."],
    }


# --- permisos ---


@pytest.mark.parametrize("headers", [{}, HX])
@pytest.mark.parametrize("role", ["Empleado", "Jefe"])
def test_without_manage_is_forbidden_and_only_the_write_is_audited(client, rh, ana, role, headers):
    data = {**filled(window(open_window(client, ana))), "phone": "999"}
    before = stored(ana)
    user = account("lector", role)
    client.force_login(user)

    assert client.get(url(ana), headers=headers).status_code == 403
    assert not denials().exists()

    assert client.post(url(ana), data, headers=headers).status_code == 403
    assert stored(ana) == before
    assert not updates().exists()
    (row,) = denials()
    assert (row.user, row.action) == (user, "employees.manage")


def test_without_manage_an_unknown_employee_is_also_forbidden(client, ana):
    """Primero el permiso: la respuesta no dice qué números existen."""
    client.force_login(account("lector", "Empleado"))

    address = reverse("employees:update", args=[ana.pk + 1000])
    assert client.get(address, headers=HX).status_code == 403


def test_role_lost_with_the_window_open(client, rh, ana):
    data = {**filled(window(open_window(client, ana))), "phone": "999"}
    before = stored(ana)
    set_user_roles(rh, Role.objects.filter(name="Empleado"))

    response = client.post(url(ana), data, headers=HX)

    assert response.status_code == 403
    assert stored(ana) == before
    assert not updates().exists()
    (row,) = denials()
    assert (row.user, row.action) == (rh, "employees.manage")
