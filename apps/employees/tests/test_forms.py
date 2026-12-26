from datetime import date

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone, translation

from apps.employees.forms import EmployeeAdminForm, EmployeeForm
from apps.employees.tests.helpers import Tree, employee
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db

TODAY = date(2026, 3, 10)
ORDER = [
    "employee_number",
    "position",
    "first_name",
    "last_name",
    "email",
    "phone",
    "birth_date",
    "hire_date",
    "department",
    "branch",
    "manager",
]


@pytest.fixture(autouse=True)
def frozen_today(monkeypatch):
    monkeypatch.setattr(timezone, "localdate", lambda *args, **kwargs: TODAY)


@pytest.fixture
def department():
    return Department.objects.create(name="Sistemas")


@pytest.fixture
def branch():
    return Branch.objects.create(name="Matriz")


@pytest.fixture
def valid(department, branch):
    return {
        "employee_number": "1024",
        "position": "Analista",
        "first_name": "Ana",
        "last_name": "López",
        "email": "ana@lopezcastro.com",
        "phone": "5551234567",
        **date_data("birth_date", 17, 5, 1990),
        **date_data("hire_date", 6, 1, 2020),
        "department": str(department.pk),
        "branch": str(branch.pk),
        "manager": "",
    }


def date_data(name, day, month, year):
    return {f"{name}_day": str(day), f"{name}_month": str(month), f"{name}_year": str(year)}


def html(form, name):
    return Tree(str(form[name])).root


def options(form, name):
    """(valor, texto, elegida) de una lista; en las fechas, `name` es `birth_date_year`, etc."""
    field = name.removesuffix("_day").removesuffix("_month").removesuffix("_year")
    (select,) = [n for n in html(form, field).by_tag("select") if n.attrs["name"] == name]
    return [(o.attrs["value"], o.text, "selected" in o.attrs) for o in select.by_tag("option")]


def texts(form, name):
    return [text for _, text, _ in options(form, name)]


def chosen(form, name):
    return [value for value, _, selected in options(form, name) if selected]


def test_fields_come_in_the_order_of_the_window():
    assert list(EmployeeForm().fields) == ORDER


def test_every_control_carries_its_data_ui_name():
    form = EmployeeForm()

    for name in ORDER:
        ui = f"{name.replace('_', '-')}-input"
        assert len(html(form, name).all(ui)) == 1, name


def test_labels():
    assert [field.label for field in EmployeeForm()] == [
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


def test_placeholders_focus_and_autocomplete():
    form = EmployeeForm()
    placeholders = {
        "employee_number": "1024",
        "position": "Puesto del empleado",
        "first_name": "Nombre del empleado",
        "last_name": "Apellidos del empleado",
        "email": "correo@empresa.com",
        "phone": "+00 000 000 000",
    }

    for name, placeholder in placeholders.items():
        (control,) = html(form, name).by_tag("input")
        assert control.attrs["placeholder"] == placeholder, name
        assert control.attrs["autocomplete"] == "off", name
        assert ("autofocus" in control.attrs) == (name == "employee_number"), name


def test_first_option_of_each_list():
    form = EmployeeForm()

    assert texts(form, "department")[0] == "Seleccione un departamento"
    assert texts(form, "branch")[0] == "Seleccione una sucursal"
    assert texts(form, "manager")[0] == "Sin jefe directo"


def test_email_help_says_it_is_the_login_email():
    assert EmployeeForm()["email"].help_text == (
        "Es el correo con el que la persona entra a la intranet."
    )


def test_everything_but_the_manager_is_required():
    form = EmployeeForm(data={})

    assert not form.is_valid()
    assert set(form.errors) == set(ORDER) - {"manager"}


def test_department_and_branch_stay_optional_in_the_console(valid):
    # La consola conserva su campo de fecha de una sola caja (FR-036).
    dates = {"birth_date": "1990-05-17", "hire_date": "2020-01-06"}

    form = EmployeeAdminForm(data={**valid, **dates, "department": "", "branch": ""})

    assert form.is_valid(), form.errors


def test_departments_are_offered_by_name():
    Department.objects.create(name="Ventas")
    Department.objects.create(name="Compras")

    assert texts(EmployeeForm(), "department")[1:] == ["Compras", "Ventas"]


def test_inactive_branch_is_neither_offered_nor_accepted_on_create(valid, branch):
    closed = Branch.objects.create(name="Cerrada", is_active=False)

    assert str(closed.pk) not in [value for value, _, _ in options(EmployeeForm(), "branch")]
    form = EmployeeForm(data={**valid, "branch": str(closed.pk)})
    assert not form.is_valid()
    assert list(form.errors) == ["branch"]


def test_edit_keeps_its_inactive_branch_but_not_other_ones(valid):
    own = Branch.objects.create(name="Cerrada", is_active=False)
    other = Branch.objects.create(name="Otra cerrada", is_active=False)
    person = employee(1, branch=own)

    form = EmployeeForm(instance=person)

    assert chosen(form, "branch") == [str(own.pk)]
    assert str(other.pk) not in [value for value, _, _ in options(form, "branch")]
    assert EmployeeForm(data={**valid, "branch": str(own.pk)}, instance=person).is_valid()
    assert not EmployeeForm(data={**valid, "branch": str(other.pk)}, instance=person).is_valid()


def test_managers_offered_are_the_active_ones_and_the_current_one():
    zoe = employee(1, "Zoe", "Ruiz")
    ana = employee(2, "Ana", "López", is_active=False)
    employee(3, "Beto", "Mora", is_active=False)
    person = employee(4, "Carla", "Díaz", manager=ana)

    form = EmployeeForm(instance=person)

    assert texts(form, "manager") == [
        "Sin jefe directo",
        "Ana López (E-2) · Dado de baja",
        "Zoe Ruiz (E-1)",
    ]
    assert chosen(form, "manager") == [str(ana.pk)]
    assert str(zoe.pk) in [value for value, _, _ in options(form, "manager")]


def test_deactivated_manager_is_rejected_when_posted_by_hand(valid):
    gone = employee(1, is_active=False)

    form = EmployeeForm(data={**valid, "manager": str(gone.pk)})

    assert not form.is_valid()
    assert list(form.errors) == ["manager"]


def test_nobody_is_their_own_manager(valid):
    person = employee(1)

    form = EmployeeForm(data={**valid, "manager": str(person.pk)}, instance=person)

    assert str(person.pk) not in [value for value, _, _ in options(form, "manager")]
    assert not form.is_valid()
    assert list(form.errors) == ["manager"]


def test_manager_cycle_is_rejected_under_manager(valid):
    boss = employee(1)
    subordinate = employee(2, manager=boss)

    form = EmployeeForm(data={**valid, "manager": str(subordinate.pk)}, instance=boss)

    assert not form.is_valid()
    assert form.errors == {"manager": ["Ese jefe forma un ciclo de jefes."]}


def test_year_lists_for_birth_and_hire():
    form = EmployeeForm()

    assert texts(form, "birth_date_year") == ["Año", *map(str, range(2009, 1925, -1))]
    assert texts(form, "hire_date_year") == ["Año", *map(str, range(2027, 1943, -1))]


def test_stored_date_outside_the_list_shows_and_must_be_corrected(valid):
    person = employee(1, birth_date=date(1910, 4, 2))

    form = EmployeeForm(instance=person)

    assert chosen(form, "birth_date_year") == ["1910"]
    resent = EmployeeForm(data={**valid, **date_data("birth_date", 2, 4, 1910)}, instance=person)
    assert not resent.is_valid()
    assert list(resent.errors) == ["birth_date"]
    person.refresh_from_db()
    assert EmployeeForm(data=valid, instance=person).is_valid()


def test_date_lists_go_day_month_year_in_spanish_whatever_the_language():
    with translation.override("en"):
        widget = html(EmployeeForm(), "birth_date")
        names = [select.attrs["name"] for select in widget.by_tag("select")]
        months = texts(EmployeeForm(), "birth_date_month")

    assert names == ["birth_date_day", "birth_date_month", "birth_date_year"]
    assert months[:4] == ["Mes", "Enero", "Febrero", "Marzo"]


def test_impossible_date_is_rejected_and_keeps_the_choice(valid):
    form = EmployeeForm(data={**valid, **date_data("birth_date", 31, 2, 1990)})

    assert not form.is_valid()
    assert list(form.errors) == ["birth_date"]
    assert chosen(form, "birth_date_day") == ["31"]
    assert chosen(form, "birth_date_month") == ["2"]
    assert chosen(form, "birth_date_year") == ["1990"]


def test_duplicated_number_and_email_have_their_messages(valid):
    employee(1, email="ana@lopezcastro.com")
    data = {**valid, "employee_number": "  e-1 ", "email": "  ANA@LopezCastro.com "}

    form = EmployeeForm(data=data)

    assert not form.is_valid()
    assert form.errors == {
        "employee_number": ["Ya existe un empleado con ese número."],
        "email": ["Ese correo ya pertenece a otro empleado."],
    }


@pytest.mark.parametrize("phone", ["ext. 12", "sin número", "+52 (55) 1234"])
def test_any_phone_text_is_accepted(valid, phone):
    assert EmployeeForm(data={**valid, "phone": phone}).is_valid()


def test_valid_data_fills_the_instance_without_user_or_status(valid, department, branch):
    boss = employee(1)
    data = {**valid, "manager": str(boss.pk), "user": "1", "is_active": ""}

    form = EmployeeForm(data=data)

    assert form.is_valid(), form.errors
    assert "user" not in form.fields and "is_active" not in form.fields
    person = form.instance
    assert (person.employee_number, person.position) == ("1024", "Analista")
    assert (person.first_name, person.last_name) == ("Ana", "López")
    assert (person.email, person.phone) == ("ana@lopezcastro.com", "5551234567")
    assert (person.birth_date, person.hire_date) == (date(1990, 5, 17), date(2020, 1, 6))
    assert (person.department, person.branch, person.manager) == (department, branch, boss)
    assert person.user is None and person.is_active is True


def test_queries_to_render_do_not_grow_with_the_managers(department, branch):
    def queries():
        with CaptureQueriesContext(connection) as context:
            str(EmployeeForm())
        return len(context)

    employee(1)
    with_one = queries()
    for number in range(2, 8):
        employee(number)

    assert queries() == with_one
