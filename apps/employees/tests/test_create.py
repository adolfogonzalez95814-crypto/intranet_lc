"""Alta de empleados desde el directorio (spec 005, US2)."""

from datetime import date

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.authz.models import Role
from apps.authz.services import set_user_roles
from apps.employees import forms
from apps.employees.models import Employee
from apps.employees.tests.helpers import (
    Tree,
    account,
    card_names,
    employee,
    get_directory,
    page_of,
)
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db

TODAY = date(2026, 12, 24)
HX = {"HX-Request": "true"}
NAMES = [
    "employee-number",
    "position",
    "first-name",
    "last-name",
    "email",
    "phone",
    "birth-date",
    "hire-date",
    "department",
    "branch",
    "manager",
]


@pytest.fixture(autouse=True)
def frozen_today(monkeypatch):
    monkeypatch.setattr(timezone, "localdate", lambda *args, **kwargs: TODAY)


@pytest.fixture
def rh(client):
    user = account("gestor", "RH")
    client.force_login(user)
    return user


@pytest.fixture
def department():
    return Department.objects.create(name="Sistemas")


@pytest.fixture
def branch():
    return Branch.objects.create(name="Matriz")


@pytest.fixture
def valid(department, branch):
    return {
        "employee_number": "E-100",
        "position": "Analista",
        "first_name": "Luis",
        "last_name": "Pérez",
        "email": "luis.perez@lopezcastro.com",
        "phone": "555 123",
        **date_data("birth_date", 17, 5, 1990),
        **date_data("hire_date", 6, 1, 2020),
        "department": str(department.pk),
        "branch": str(branch.pk),
        "manager": "",
    }


def date_data(name, day, month, year):
    return {f"{name}_day": str(day), f"{name}_month": str(month), f"{name}_year": str(year)}


def url():
    return reverse("employees:create")


def open_window(client, **headers):
    return client.get(url(), headers={**HX, **headers})


def send(client, data, **headers):
    return client.post(url(), data, headers={**HX, **headers})


def window(response):
    assert response.status_code == 200
    content = response.content.decode()
    assert "<html" not in content
    return Tree(content).root


def by_id(page, id_):
    (node,) = [n for n in page.walk() if n.attrs.get("id") == id_]
    return node


def icons(node):
    return [
        " ".join(n.children).strip()
        for n in node.walk()
        if "material-symbols-outlined" in n.attrs.get("class", "")
    ]


def errors_by_field(page):
    """{id del contenedor de error: mensajes}."""
    result = {}
    for node in page.walk():
        if node.attrs.get("id", "").endswith("_error"):
            result[node.attrs["id"].removeprefix("id_").removesuffix("_error")] = [
                e.text for e in node.all("field-error")
            ]
    assert len(page.all("field-error")) == sum(map(len, result.values()))
    return result


def value_of(page, name):
    return by_id(page, f"id_{name}").attrs.get("value")


def chosen(page, id_):
    return [o.attrs["value"] for o in by_id(page, id_).by_tag("option") if "selected" in o.attrs]


def assert_rejected(response, employees=0):
    """La ventana sigue abierta: sin cabeceras, sin guardar y sin auditoría."""
    assert response.status_code == 200
    for header in ("HX-Reswap", "HX-Trigger-After-Swap", "HX-Trigger", "HX-Redirect"):
        assert header not in response.headers
    assert Employee.objects.count() == employees
    assert not AuditLog.objects.filter(action="employees.create").exists()


# --- el botón y la ventana ---


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_new_employee_button_for_who_manages(client, role):
    page = page_of(get_directory(client, account("gestor", role)))

    button = page.one("filters").one("employee-new")
    assert button.tag == "button"
    assert button.text == "+ Nuevo Empleado"
    assert icons(button) == ["person_add"]
    assert button.attrs == {
        "type": "button",
        "class": "directory__new",
        "id": "employee-new",
        "data-ui": "employee-new",
        "hx-get": "/empleados/nuevo/",
        "hx-target": "#modal-content",
        "hx-swap": "innerHTML",
        "hx-select": "unset",
        "hx-select-oob": "unset",
        "hx-push-url": "false",
        "hx-sync": "this:drop",
    }


@pytest.mark.parametrize("role", ["Empleado", "Jefe"])
def test_new_employee_button_is_absent_without_manage(client, role):
    page = page_of(get_directory(client, account("lector", role)))

    assert page.all("employee-new") == []
    assert "Nuevo Empleado" not in page.text


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_window_header_form_and_footer(client, role):
    client.force_login(account("gestor", role))

    response = open_window(client)

    page = window(response)
    assert "no-store" in response["Cache-Control"]
    assert page.one("employee-modal").attrs["class"] == "window"
    header = page.one("modal-header")
    title = header.one("modal-title")
    assert (title.tag, title.attrs["id"], title.text) == ("h2", "modal-title", "Nuevo Empleado")
    assert header.one("modal-description").text == (
        "Ingrese la información requerida para dar de alta al colaborador en el sistema."
    )
    close = header.one("modal-close")
    assert close.attrs["type"] == "button"
    assert close.attrs["data-bs-dismiss"] == "modal"
    assert close.attrs["aria-label"] == "Cerrar ventana"
    assert icons(header) == ["person_add", "close"]

    form = page.one("employee-form")
    expected = {
        "id": "employee-form",
        "class": "window__form",
        "method": "post",
        "hx-post": "/empleados/nuevo/",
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
    assert submit.attrs["type"] == "submit"
    assert submit.text == "Registrar Empleado"
    assert icons(submit) == ["check"]


def test_window_fields_in_order_with_labels_asterisks_and_icons(client, rh):
    page = window(open_window(client))

    fields = page.one("form-fields")
    assert fields.attrs["class"] == "form-grid"
    (body,) = [n for n in page.walk() if n.attrs.get("class") == "window__body"]
    assert fields in body.children
    wrappers = [n for n in fields.children if not isinstance(n, str)]
    labels = [w.by_tag("label")[0] for w in wrappers]
    assert [n.attrs["data-ui"] for n in labels] == [f"{name}-label" for name in NAMES]
    assert [n.text.removesuffix(" *") for n in labels] == [
        "Número de empleado",
        "Puesto",
        "Nombre",
        "Apellidos",
        "Correo empresarial",
        "Teléfono empresarial",
        "Fecha de nacimiento",
        "Fecha de ingreso",
        "Departamento",
        "Sucursal",
        "Jefe directo",
    ]
    for wrapper, label, name in zip(wrappers, labels, NAMES, strict=True):
        assert len(wrapper.all(f"{name}-input")) == 1, name
        marks = [n for n in label.by_tag("span") if n.attrs.get("aria-hidden") == "true"]
        assert [m.text for m in marks] == ([] if name == "manager" else ["*"]), name
        wide = "form-field--wide" in wrapper.attrs["class"].split()
        assert wide == (name == "manager"), name
    # Solo los íconos del campo: las flechas de las listas de fecha son del widget común.
    own = [
        [
            " ".join(n.children).strip()
            for n in w.walk()
            if {"form-field__icon", "form-field__arrow"} & set(n.attrs.get("class", "").split())
        ]
        for w in wrappers
    ]
    assert own == [
        ["tag"],
        ["work"],
        ["person"],
        ["badge"],
        ["mail"],
        ["call"],
        [],
        [],
        ["corporate_fare", "expand_more"],
        ["location_on", "expand_more"],
        ["supervisor_account", "expand_more"],
    ]
    assert page.all("field-error") == []
    for name in ("employee_number", "first_name", "email"):
        assert value_of(page, name) is None


def test_window_accessibility_wiring(client, rh):
    page = window(send(client, {}))

    ids = [n.attrs["id"] for n in page.walk() if "id" in n.attrs]
    assert len(ids) == len(set(ids))
    for node in page.walk():
        for attr in ("aria-describedby", "aria-labelledby"):
            for id_ in node.attrs.get(attr, "").split():
                assert id_ in ids, (attr, id_)
    for label in page.by_tag("label"):
        assert label.attrs["for"] in ids
    email = by_id(page, "id_email")
    assert email.attrs["aria-describedby"] == "id_email_helptext id_email_error"
    assert email.attrs["aria-invalid"] == "true"
    for name in ("birth_date", "hire_date"):
        (group,) = [
            n
            for n in page.walk()
            if n.attrs.get("aria-labelledby") == f"id_{name}_label"
            and n.attrs.get("role") == "group"
        ]
        assert group.attrs["aria-describedby"] == f"id_{name}_error"


def test_window_has_no_photo_and_nothing_about_accounts_but_the_email_help(client, rh):
    page = window(open_window(client))

    text = page.spoken.lower()
    assert "foto" not in text
    assert page.all("photo") == [] and page.by_tag("img") == []
    help_text = "es el correo con el que la persona entra a la intranet."
    assert by_id(page, "id_email_helptext").text.lower() == help_text
    for word in ("cuenta", "usuario", "contraseña"):
        assert word not in text, word


@pytest.mark.parametrize("method", ["get", "post"])
def test_without_htmx_goes_to_the_directory_and_saves_nothing(client, rh, valid, method):
    response = getattr(client, method)(url(), valid if method == "post" else {})

    assert response.status_code == 302
    assert response["Location"] == reverse("employees:directory")
    assert not Employee.objects.exists()
    assert not AuditLog.objects.filter(action="employees.create").exists()


@pytest.mark.parametrize("method", ["put", "delete"])
def test_other_methods_are_not_allowed(client, rh, method):
    assert getattr(client, method)(url(), headers=HX).status_code == 405


# --- guardar ---


def test_valid_data_saves_and_tells_the_page(client, rh, valid):
    boss = employee("0001", first_name="Berta")
    users = User.objects.count()

    response = send(client, {**valid, "manager": str(boss.pk)})

    assert response.status_code == 200
    assert response["HX-Reswap"] == "none"
    assert response["HX-Trigger-After-Swap"] == "employees-changed, modal-close"
    assert "HX-Trigger" not in response.headers
    assert " ".join(response.content.decode().split()) == (
        '<div id="messages" class="messages" data-ui="messages" role="status"'
        ' hx-swap-oob="innerHTML"> <div class="alert alert-success">Empleado registrado.</div>'
        " </div>"
    )
    saved = Employee.objects.get(employee_number="E-100")
    assert saved.is_active and saved.user is None and saved.manager == boss
    assert User.objects.count() == users
    (row,) = AuditLog.objects.filter(action__startswith="employees.")
    assert (row.action, row.user, row.entity, row.entity_id, row.result) == (
        "employees.create",
        rh,
        "employee",
        str(saved.pk),
        "ALLOW",
    )
    assert row.data["values"]["employee_number"] == "E-100"
    assert row.data["values"]["email"] == "luis.perez@lopezcastro.com"
    assert row.data["values"]["birth_date"] == "1990-05-17"
    assert row.data["values"]["department"]["id"] == saved.department_id
    assert row.data["values"]["is_active"] is True

    client.force_login(account("lector", "Empleado"))
    page = page_of(client.get(reverse("employees:directory")))
    assert "Luis Pérez" in card_names(page)


def test_message_is_not_repeated_on_the_next_page(client, rh, valid):
    send(client, valid)

    page = page_of(client.get(reverse("employees:directory")))

    live = page.one("messages")
    assert "hx-swap-oob" not in live.attrs
    assert live.text == ""


def test_future_hire_date_is_saved_and_visible_at_once(client, rh, valid):
    response = send(client, {**valid, **date_data("hire_date", 5, 1, 2027)})

    assert response["HX-Reswap"] == "none"
    assert Employee.objects.get().hire_date == date(2027, 1, 5)
    assert card_names(page_of(client.get(reverse("employees:directory")))) == ["Luis Pérez"]


# --- errores ---


def test_errors_keep_the_window_open_with_what_was_typed(client, rh, valid):
    response = send(client, {**valid, "email": "luis@", "department": ""})

    page = window(response)
    assert_rejected(response)
    assert errors_by_field(page) == {
        "email": ["Introduzca una dirección de correo electrónico válida."],
        "department": ["Este campo es obligatorio."],
    }
    assert value_of(page, "email") == "luis@"
    assert value_of(page, "first_name") == "Luis"
    assert value_of(page, "employee_number") == "E-100"
    assert chosen(page, "id_branch") == [valid["branch"]]
    assert chosen(page, "id_birth_date_year") == ["1990"]
    error = by_id(page, "id_email_error")
    assert icons(error) == ["error"]
    invalid = [n for n in page.walk() if "form-field--invalid" in n.attrs.get("class", "").split()]
    assert len(invalid) == 2
    assert page.one("modal-title").text == "Nuevo Empleado"


def test_repeated_number_and_email(client, rh, valid):
    employee("0001", email="luis.perez@lopezcastro.com")
    data = {**valid, "employee_number": " e-0001 ", "email": "  LUIS.Perez@LopezCastro.com "}

    response = send(client, data)

    assert_rejected(response, employees=1)
    assert errors_by_field(window(response)) == {
        "employee_number": ["Ya existe un empleado con ese número."],
        "email": ["Ese correo ya pertenece a otro empleado."],
    }


def test_clash_at_save_time_comes_back_under_its_field(client, rh, valid, monkeypatch):
    original = forms.EmployeeForm.is_valid

    def valid_then_somebody_else_saves(self):
        result = original(self)
        employee("0001", email=valid["email"])
        return result

    monkeypatch.setattr(forms.EmployeeForm, "is_valid", valid_then_somebody_else_saves)

    response = send(client, valid)

    assert_rejected(response, employees=1)
    page = window(response)
    assert errors_by_field(page) == {"email": ["Ese correo ya pertenece a otro empleado."]}
    assert value_of(page, "first_name") == "Luis"


def test_impossible_date_keeps_the_choice(client, rh, valid):
    response = send(client, {**valid, **date_data("birth_date", 31, 2, 1990)})

    assert_rejected(response)
    page = window(response)
    assert list(errors_by_field(page)) == ["birth_date"]
    parts = [chosen(page, f"id_birth_date_{part}") for part in ("day", "month", "year")]
    assert parts == [["31"], ["2"], ["1990"]]


def test_seventeen_years_old_at_hire(client, rh, valid):
    data = {**valid, **date_data("birth_date", 7, 1, 2002), **date_data("hire_date", 6, 1, 2020)}

    response = send(client, data)

    assert_rejected(response)
    assert errors_by_field(window(response)) == {
        "hire_date": ["La persona debe tener al menos 18 años en su fecha de ingreso."]
    }


def test_english_browser_gets_day_month_year_in_spanish(client, rh):
    page = window(open_window(client, **{"Accept-Language": "en"}))

    group = page.one("birth-date-input")
    assert [n.attrs["name"] for n in group.by_tag("select")] == [
        "birth_date_day",
        "birth_date_month",
        "birth_date_year",
    ]
    months = [o.text for o in by_id(page, "id_birth_date_month").by_tag("option")]
    assert months[:4] == ["Mes", "Enero", "Febrero", "Marzo"]


# --- permisos ---


def denials():
    return AuditLog.objects.filter(result="DENY")


@pytest.mark.parametrize("headers", [{}, HX])
@pytest.mark.parametrize("role", ["Empleado", "Jefe"])
def test_without_manage_is_forbidden_and_only_the_write_is_audited(client, valid, role, headers):
    user = account("lector", role)
    client.force_login(user)

    assert client.get(url(), headers=headers).status_code == 403
    assert not denials().exists()

    assert client.post(url(), valid, headers=headers).status_code == 403
    assert not Employee.objects.exists()
    (row,) = denials()
    assert (row.user, row.action) == (user, "employees.manage")


def test_role_lost_with_the_window_open(client, rh, valid):
    assert open_window(client).status_code == 200
    set_user_roles(rh, Role.objects.filter(name="Empleado"))

    response = send(client, valid)

    assert response.status_code == 403
    assert not Employee.objects.exists()
    assert not AuditLog.objects.filter(action="employees.create").exists()
    assert denials().get().action == "employees.manage"


# --- la lista se vuelve a pedir ---


def refreshers(page):
    return [n for n in page.walk() if "employees-changed" in n.attrs.get("hx-trigger", "")]


@pytest.mark.parametrize("headers", [{}, HX])
def test_list_asks_again_with_the_current_address(client, rh, department, branch, headers):
    for number in range(1, 9):
        employee(f"{number:04}", branch=branch, department=department)
    query = f"?q=Prueba&sucursal={branch.pk}&departamento={department.pk}&mostrar=6&pagina=2"

    page = page_of(client.get(reverse("employees:directory") + query, headers=headers))

    (element,) = refreshers(by_id(page, "employee-list"))
    address = (
        f"/empleados/?q=Prueba&sucursal={branch.pk}&departamento={department.pk}&mostrar=6&pagina=2"
    )
    assert element.attrs == {
        "hidden": None,
        "hx-get": address,
        "hx-trigger": "employees-changed from:body",
        "hx-push-url": "false",
    }


def test_empty_list_also_asks_again(client, rh):
    page = page_of(client.get(reverse("employees:directory") + "?q=nadie"))

    (element,) = refreshers(by_id(page, "employee-list"))
    assert element.attrs["hx-get"] == "/empleados/?q=nadie&mostrar=12&pagina=1"


def test_list_does_not_ask_again_without_manage(client):
    page = page_of(get_directory(client, account("lector", "Empleado")))

    assert refreshers(page) == []
