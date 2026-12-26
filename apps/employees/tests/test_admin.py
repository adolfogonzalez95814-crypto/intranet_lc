import datetime
import re

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.employees.models import Employee
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db

LIST = "/admin/employees/employee/"
ADD = "/admin/employees/employee/add/"


def change_url(employee):
    return f"/admin/employees/employee/{employee.pk}/change/"


@pytest.fixture
def ti_client(client):
    user = get_user_model().objects.create_superuser("ti", "clave-Segura-123")
    client.force_login(user)
    return client


def make_employee(number="E-0001", first="Ana", last="López", email=None, **extra):
    data = {
        "employee_number": number,
        "first_name": first,
        "last_name": last,
        "position": "Analista",
        "email": email or f"{first.lower()}.{number.lower()}@lopezcastro.com",
        "phone": "5551234567",
        "birth_date": datetime.date(1990, 5, 17),
        "hire_date": datetime.date(2020, 1, 6),
    }
    data.update(extra)
    return Employee.objects.create(**data)


def form_data(employee=None, **extra):
    """Datos del formulario de la consola; parte del empleado si se da."""
    data = {
        "employee_number": "E-0001",
        "first_name": "Ana",
        "last_name": "López",
        "position": "Analista",
        "email": "ana.lopez@lopezcastro.com",
        "phone": "5551234567",
        "birth_date": "1990-05-17",
        "hire_date": "2020-01-06",
        "department": "",
        "branch": "",
        "manager": "",
    }
    if employee is not None:
        data.update(
            {
                "employee_number": employee.employee_number,
                "first_name": employee.first_name,
                "last_name": employee.last_name,
                "position": employee.position,
                "email": employee.email,
                "phone": employee.phone,
                "birth_date": employee.birth_date.isoformat(),
                "hire_date": employee.hire_date.isoformat(),
                "department": employee.department_id or "",
                "branch": employee.branch_id or "",
                "manager": employee.manager_id or "",
            }
        )
    data.update(extra)
    return data


# --- US3-1: alta desde la consola ---


def test_create_employee_is_saved_active_without_user_and_audited(ti_client):
    dept = Department.objects.create(name="Sistemas")
    branch = Branch.objects.create(name="Matriz")
    response = ti_client.post(ADD, form_data(department=dept.pk, branch=branch.pk), follow=True)
    assert response.status_code == 200
    employee = Employee.objects.get()
    assert (employee.employee_number, employee.department, employee.branch) == (
        "E-0001",
        dept,
        branch,
    )
    assert employee.is_active is True and employee.user is None
    assert AuditLog.objects.filter(action="employees.create").count() == 1


# --- US3-2/3/4: número y correo repetidos ---


def test_duplicate_number_is_rejected(ti_client):
    make_employee(number="E-0001", email="ana@lopezcastro.com")
    response = ti_client.post(
        ADD, form_data(employee_number=" E-0001 ", email="otro@lopezcastro.com")
    )
    assert response.status_code == 200
    assert "Ya existe un empleado con ese número." in response.content.decode()
    assert Employee.objects.count() == 1
    assert not AuditLog.objects.filter(action="employees.create").exists()


def test_duplicate_email_ignoring_case_and_spaces_is_rejected(ti_client):
    make_employee(number="E-0001", email="Ana.Lopez@lopezcastro.com")
    response = ti_client.post(
        ADD, form_data(employee_number="E-0002", email="ana.lopez@lopezcastro.com ")
    )
    assert "Ese correo ya pertenece a otro empleado." in response.content.decode()
    assert Employee.objects.count() == 1


def test_changing_email_to_another_employees_is_rejected_and_nothing_changes(ti_client):
    make_employee(number="E-0001", email="ana.lopez@lopezcastro.com")
    luis = make_employee(number="E-0002", first="Luis", email="luis@lopezcastro.com")
    response = ti_client.post(change_url(luis), form_data(luis, email="ana.lopez@lopezcastro.com"))
    assert "Ese correo ya pertenece a otro empleado." in response.content.decode()
    assert Employee.objects.get(pk=luis.pk).email == "luis@lopezcastro.com"
    assert not AuditLog.objects.filter(action="employees.update").exists()


# --- 005 FR-014: los límites de fechas valen también aquí ---


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        (
            "hire_date",
            "2008-05-16",
            "La persona debe tener al menos 18 años en su fecha de ingreso.",
        ),
        (
            "hire_date",
            "2027-12-25",
            "La fecha de ingreso puede ser como máximo dentro de un año.",
        ),
        (
            "birth_date",
            "1926-12-23",
            "La fecha de nacimiento no puede ser de hace más de 100 años.",
        ),
    ],
)
def test_dates_out_of_limits_are_rejected(ti_client, monkeypatch, field, value, message):
    monkeypatch.setattr(timezone, "localdate", lambda *a, **k: datetime.date(2026, 12, 24))
    ana = make_employee()

    for url, data in ((ADD, form_data(employee_number="E-9")), (change_url(ana), form_data(ana))):
        response = ti_client.post(url, {**data, field: value})
        assert response.status_code == 200
        assert response.context["adminform"].form.errors == {field: [message]}

    assert list(Employee.objects.values_list("birth_date", "hire_date")) == [
        (datetime.date(1990, 5, 17), datetime.date(2020, 1, 6))
    ]
    assert not AuditLog.objects.filter(action__startswith="employees.").exists()


@pytest.mark.parametrize("field", ["birth_date", "hire_date"])
def test_a_missing_date_is_an_error_of_its_field(ti_client, field):
    response = ti_client.post(ADD, form_data(**{field: ""}))
    assert response.status_code == 200
    assert list(response.context["adminform"].form.errors) == [field]


def test_console_keeps_its_date_field(ti_client):
    html = ti_client.get(ADD).content.decode()
    for field in ("birth_date", "hire_date"):
        assert re.search(rf'<input type="text" name="{field}" class="vDateField"', html)


# --- US3-5/6: jefe directo ---


def test_employee_cannot_be_own_manager(ti_client):
    ana = make_employee()
    response = ti_client.post(change_url(ana), form_data(ana, manager=ana.pk))
    assert "Un empleado no puede ser su propio jefe directo." in response.content.decode()
    assert Employee.objects.get(pk=ana.pk).manager is None


def test_manager_cycle_is_rejected(ti_client):
    ana = make_employee()
    luis = make_employee(number="E-0002", first="Luis", manager=ana)
    response = ti_client.post(change_url(ana), form_data(ana, manager=luis.pk))
    assert "Ese jefe forma un ciclo de jefes." in response.content.decode()
    assert Employee.objects.get(pk=ana.pk).manager is None


def test_manager_uses_autocomplete(ti_client):
    ana = make_employee()
    html = ti_client.get(change_url(ana)).content.decode()
    assert "admin-autocomplete" in html


# --- US3-7: estado activo visible y de solo lectura (FR-013) ---


def test_active_state_is_shown_but_cannot_be_changed(ti_client):
    ana = make_employee()
    html = ti_client.get(change_url(ana)).content.decode()
    assert "Activo" in html
    assert 'name="is_active"' not in html
    ti_client.post(change_url(ana), form_data(ana, is_active=""), follow=True)
    ti_client.post(change_url(ana), form_data(ana, is_active="off"), follow=True)
    assert Employee.objects.get(pk=ana.pk).is_active is True
    assert not AuditLog.objects.filter(action="employees.update").exists()


def test_user_link_is_not_editable_here(ti_client):
    html = ti_client.get(ADD).content.decode()
    assert 'name="user"' not in html


# --- US3-8: búsqueda y filtros (FR-012) ---


@pytest.fixture
def staff():
    sistemas = Department.objects.create(name="Sistemas")
    finanzas = Department.objects.create(name="Finanzas")
    matriz = Branch.objects.create(name="Matriz")
    monterrey = Branch.objects.create(name="Monterrey")
    ana = make_employee(
        number="E-0001",
        first="Ana",
        last="López",
        email="ana.lopez@lopezcastro.com",
        department=sistemas,
        branch=matriz,
    )
    luis = make_employee(
        number="E-0002",
        first="Luis",
        last="Pérez",
        email="luis.perez@lopezcastro.com",
        department=finanzas,
        branch=monterrey,
        manager=ana,
    )
    marta = make_employee(
        number="E-0003",
        first="Marta",
        last="Ruiz",
        email="marta.ruiz@lopezcastro.com",
        department=sistemas,
        branch=monterrey,
        is_active=False,
    )
    return {
        "sistemas": sistemas,
        "finanzas": finanzas,
        "matriz": matriz,
        "monterrey": monterrey,
        "ana": ana,
        "luis": luis,
        "marta": marta,
    }


def listed(client, params):
    html = client.get(LIST, params).content.decode()
    return {
        name
        for name, number in (("Ana", "E-0001"), ("Luis", "E-0002"), ("Marta", "E-0003"))
        if change_url(Employee.objects.get(employee_number=number)) in html
    }


def test_list_shows_columns_of_fr_012(ti_client, staff):
    html = ti_client.get(LIST).content.decode()
    for text in (
        "E-0002",
        "Pérez",
        "luis.perez@lopezcastro.com",
        "Analista",
        "Finanzas",
        "Monterrey",
        "López, Ana (E-0001)",
    ):
        assert text in html
    for header in ("número de empleado", "correo empresarial", "jefe directo", "activo"):
        assert header in html.lower()
    assert "empleados" in html.lower()


@pytest.mark.parametrize(
    "query, expected",
    [("pérez", {"Luis"}), ("E-0003", {"Marta"}), ("ana.lopez@", {"Ana"}), ("ana", {"Ana"})],
)
def test_search_by_name_number_or_email(ti_client, staff, query, expected):
    assert listed(ti_client, {"q": query}) == expected


def test_filters_by_department_branch_and_active(ti_client, staff):
    assert listed(ti_client, {"department__id__exact": staff["sistemas"].pk}) == {"Ana", "Marta"}
    assert listed(ti_client, {"branch__id__exact": staff["monterrey"].pk}) == {"Luis", "Marta"}
    assert listed(ti_client, {"is_active__exact": "0"}) == {"Marta"}


def test_manager_filter_only_offers_employees_with_subordinates(ti_client, staff):
    html = ti_client.get(LIST).content.decode()
    assert "Por jefe directo" in html
    assert f"?manager={staff['ana'].pk}" in html
    assert f"?manager={staff['luis'].pk}" not in html
    assert f"?manager={staff['marta'].pk}" not in html
    assert listed(ti_client, {"manager": staff["ana"].pk}) == {"Luis"}


def test_list_query_count_is_bounded(ti_client, staff, django_assert_max_num_queries):
    boss = staff["ana"]
    for i in range(4, 24):
        make_employee(
            number=f"E-{i:04d}",
            first=f"Persona{i}",
            department=staff["finanzas"],
            branch=staff["matriz"],
            manager=boss,
        )
    with django_assert_max_num_queries(15):
        assert ti_client.get(LIST).status_code == 200


# --- FR-011: sin borrado ---


def test_employees_cannot_be_deleted_from_console(ti_client):
    ana = make_employee()
    delete_url = f"/admin/employees/employee/{ana.pk}/delete/"
    assert delete_url not in ti_client.get(change_url(ana)).content.decode()
    assert ti_client.get(delete_url).status_code == 403
    assert ti_client.post(delete_url, {"post": "yes"}).status_code == 403
    assert "delete_selected" not in ti_client.get(LIST).content.decode()
    ti_client.post(LIST, {"action": "delete_selected", "_selected_action": [ana.pk], "post": "yes"})
    assert Employee.objects.filter(pk=ana.pk).exists()


# --- US2-4 / FR-007: sucursales inactivas no se ofrecen ---


def test_inactive_branch_is_not_offered(ti_client):
    Branch.objects.create(name="Matriz")
    Branch.objects.create(name="Monterrey", is_active=False)
    html = ti_client.get(ADD).content.decode()
    assert "Matriz" in html and "Monterrey" not in html


def test_inactive_branch_cannot_be_posted(ti_client):
    monterrey = Branch.objects.create(name="Monterrey", is_active=False)
    ti_client.post(ADD, form_data(branch=monterrey.pk))
    assert Employee.objects.count() == 0


def test_employee_keeps_its_inactive_branch_when_edited(ti_client):
    monterrey = Branch.objects.create(name="Monterrey")
    Branch.objects.create(name="Cancún", is_active=False)
    ana = make_employee(branch=monterrey)
    monterrey.is_active = False
    monterrey.save()
    html = ti_client.get(change_url(ana)).content.decode()
    assert "Monterrey" in html and "Cancún" not in html
    ti_client.post(change_url(ana), form_data(ana, position="Líder"), follow=True)
    ana = Employee.objects.get(pk=ana.pk)
    assert (ana.position, ana.branch) == ("Líder", monterrey)


# --- US1-4 / FR-003 y US2-5 / FR-007: PROTECT ---


def test_department_with_employees_cannot_be_deleted(ti_client):
    dept = Department.objects.create(name="Sistemas")
    make_employee(department=dept)
    url = f"/admin/org/department/{dept.pk}/delete/"
    html = ti_client.get(url).content.decode()
    # La consola lo impide y señala a los empleados asignados.
    assert "tiene 1 empleado(s) asignado(s)" in html.lower()
    assert "no tiene permiso" not in html.lower()
    ti_client.post(url, {"post": "yes"})
    assert Department.objects.filter(pk=dept.pk).exists()


def test_branch_with_employees_cannot_be_deleted(ti_client):
    branch = Branch.objects.create(name="Matriz")
    make_employee(branch=branch)
    url = f"/admin/org/branch/{branch.pk}/delete/"
    html = ti_client.get(url).content.decode()
    # La consola lo impide y señala a los empleados asignados.
    assert "tiene 1 empleado(s) asignado(s)" in html.lower()
    assert "no tiene permiso" not in html.lower()
    ti_client.post(url, {"post": "yes"})
    assert Branch.objects.filter(pk=branch.pk).exists()


# --- acceso ---


def test_account_without_console_access_cannot_open_employees(client):
    user = get_user_model().objects.create_user("ana", "clave-Segura-123")
    client.force_login(user)
    for url in (LIST, ADD):
        assert client.get(url).status_code == 302
    client.post(ADD, form_data())
    assert Employee.objects.count() == 0


# --- T528: otra persona guarda antes, con el formulario ya validado (FR-013) ---


@pytest.mark.parametrize("form", ["alta", "edicion"])
def test_a_rejection_of_the_service_is_shown_and_saves_nothing(ti_client, monkeypatch, form):
    from django.contrib.admin.models import LogEntry

    from apps.employees import services

    save = services.save_employee
    ana = make_employee("E-0001")
    luis = make_employee("E-0002", first="Luis")

    def save_late(actor, employee):
        if form == "alta":
            make_employee("E-0003", first="Otra")
        else:
            Employee.objects.filter(pk=luis.pk).update(manager=ana)
        return save(actor, employee)

    monkeypatch.setattr(services, "save_employee", save_late)
    if form == "alta":
        url, expected = ADD, "Ya existe un empleado con ese número."
        data = form_data(employee_number="E-0003", email="nueva@lopezcastro.com")
    else:
        url, expected = change_url(ana), "Ese jefe forma un ciclo de jefes."
        data = form_data(ana, manager=luis.pk, position="Otro")

    response = ti_client.post(url, data, follow=True)

    assert response.redirect_chain == [(url, 302)]
    assert [str(message) for message in response.context["messages"]] == [expected]
    ana.refresh_from_db()
    assert (ana.manager_id, ana.position) == (None, "Analista")
    assert not Employee.objects.filter(email="nueva@lopezcastro.com").exists()
    assert not AuditLog.objects.exists()
    assert not LogEntry.objects.exists()
