import datetime

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.employees import selectors
from apps.employees.models import Employee
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db

_counter = iter(range(1, 10_000))


def make(**extra):
    n = next(_counter)
    data = {
        "employee_number": f"E-{n:04d}",
        "first_name": "Ana",
        "last_name": "López",
        "position": "Analista",
        "email": f"persona{n}@lopezcastro.com",
        "phone": "5551234567",
        "birth_date": datetime.date(1990, 5, 17),
        "hire_date": datetime.date(2020, 1, 6),
    }
    data.update(extra)
    return Employee(**data)


def created(**extra):
    employee = make(**extra)
    employee.save()
    return employee


def errors_of(employee):
    with pytest.raises(ValidationError) as exc:
        employee.full_clean()
    return exc.value.message_dict


def test_employee_with_all_fields_is_saved_active_and_without_user():
    dept = Department.objects.create(name="Sistemas")
    branch = Branch.objects.create(name="Matriz")
    employee = created(employee_number="E-0001", department=dept, branch=branch)
    employee.full_clean()
    employee.refresh_from_db()
    assert employee.is_active is True and employee.user is None
    assert (employee.department, employee.branch, employee.manager) == (dept, branch, None)


def test_department_branch_and_manager_are_optional():
    make().full_clean()


def test_required_fields():
    errors = errors_of(Employee())
    for field in (
        "employee_number",
        "first_name",
        "last_name",
        "position",
        "email",
        "phone",
        "birth_date",
        "hire_date",
    ):
        assert field in errors


def test_number_is_stripped_and_unique_with_spanish_message():
    created(employee_number="E-0001")
    assert created(employee_number=" E-0002 ").employee_number == "E-0002"
    assert errors_of(make(employee_number="E-0001"))["employee_number"] == [
        "Ya existe un empleado con ese número."
    ]


def test_email_is_normalized_and_duplicates_are_rejected_ignoring_case_and_spaces():
    created(email="Ana.Lopez@lopezcastro.com")
    assert Employee.objects.get().email == "ana.lopez@lopezcastro.com"
    assert errors_of(make(email="ana.lopez@lopezcastro.com "))["email"] == [
        "Ese correo ya pertenece a otro empleado."
    ]


def test_changing_email_to_one_of_another_employee_is_rejected_and_nothing_changes():
    created(email="ana.lopez@lopezcastro.com")
    luis = created(email="luis@lopezcastro.com")
    luis.email = "ana.lopez@lopezcastro.com"
    assert errors_of(luis)["email"] == ["Ese correo ya pertenece a otro empleado."]
    assert Employee.objects.get(pk=luis.pk).email == "luis@lopezcastro.com"


def test_database_keeps_number_and_email_unique():
    created(employee_number="E-0001", email="a@x.com")
    with pytest.raises(IntegrityError), transaction.atomic():
        created(employee_number="E-0001", email="b@x.com")
    with pytest.raises(IntegrityError), transaction.atomic():
        created(employee_number="E-0002", email="a@x.com")


def test_employee_cannot_be_own_manager():
    ana = created()
    ana.manager = ana
    assert "manager" in errors_of(ana)


def test_manager_cycles_are_rejected():
    ana = created()
    luis = created(manager=ana)
    ana.manager = luis
    assert "manager" in errors_of(ana)


def test_longer_cycles_are_rejected_and_valid_chains_are_accepted():
    a = created()
    b = created(manager=a)
    c = created(manager=b)
    a.manager = c
    assert "manager" in errors_of(a)
    d = created()
    d.manager = c
    d.full_clean()


def test_manager_chain_ids_walks_up_to_the_top():
    a = created()
    b = created(manager=a)
    c = created(manager=b)
    assert selectors.manager_chain_ids(c) == [c.pk, b.pk, a.pk]
    assert selectors.manager_chain_ids(None) == []


def test_inactive_branch_cannot_be_assigned_but_can_be_kept():
    closed = Branch.objects.create(name="Monterrey", is_active=False)
    assert "branch" in errors_of(make(branch=closed))
    employee = created(branch=Branch.objects.create(name="Matriz"))
    Employee.objects.filter(pk=employee.pk).update(branch=closed)
    employee = Employee.objects.get(pk=employee.pk)
    employee.position = "Jefa"
    employee.full_clean()  # conserva la sucursal que ya tenía
    employee.branch = Branch.objects.create(name="Cancún", is_active=False)
    assert "branch" in errors_of(employee)


def test_department_and_branch_with_employees_cannot_be_deleted():
    from django.db.models import ProtectedError

    dept = Department.objects.create(name="Sistemas")
    branch = Branch.objects.create(name="Matriz")
    created(department=dept, branch=branch)
    with pytest.raises(ProtectedError):
        dept.delete()
    with pytest.raises(ProtectedError):
        branch.delete()


def test_manager_is_unset_when_the_manager_is_deleted():
    ana = created()
    luis = created(manager=ana)
    Employee.objects.filter(pk=ana.pk).delete()
    luis.refresh_from_db()
    assert luis.manager is None


def test_meta_and_str():
    assert Employee._meta.db_table == "employees"
    assert Employee._meta.verbose_name == "empleado"
    assert Employee._meta.verbose_name_plural == "empleados"
    assert str(make(employee_number="E-0001")) == "López, Ana (E-0001)"
    created(last_name="Pérez", first_name="Zoe")
    created(last_name="López", first_name="Ana")
    assert [e.last_name for e in Employee.objects.all()] == ["López", "Pérez"]


# --- 005 FR-014: límites de fechas (research R6) ---

TOO_YOUNG = "La persona debe tener al menos 18 años en su fecha de ingreso."
TOO_FAR = "La fecha de ingreso puede ser como máximo dentro de un año."
TOO_OLD = "La fecha de nacimiento no puede ser de hace más de 100 años."
TODAY = datetime.date(2026, 12, 24)


@pytest.fixture
def today(monkeypatch):
    monkeypatch.setattr(timezone, "localdate", lambda *args, **kwargs: TODAY)


@pytest.mark.parametrize(
    ("birth", "hire"),
    [
        ((1926, 12, 24), (2020, 1, 6)),  # 100 años justos
        ((1990, 5, 17), (2027, 12, 24)),  # ingreso dentro de un año justo
        ((2002, 1, 6), (2020, 1, 6)),  # cumple 18 ese mismo día
        ((2004, 2, 29), (2022, 3, 1)),  # 29 de febrero: cumple el 1 de marzo
        ((2006, 2, 28), (2024, 2, 29)),
        ((1990, 5, 17), (2027, 1, 5)),  # ingreso futuro (US2 escenario 7)
    ],
)
def test_dates_on_the_exact_limits_are_accepted(today, birth, hire):
    make(birth_date=datetime.date(*birth), hire_date=datetime.date(*hire)).full_clean()


@pytest.mark.parametrize(
    ("birth", "hire", "errors"),
    [
        ((1926, 12, 23), (2020, 1, 6), {"birth_date": [TOO_OLD]}),
        ((1990, 5, 17), (2027, 12, 25), {"hire_date": [TOO_FAR]}),
        ((2002, 1, 7), (2020, 1, 6), {"hire_date": [TOO_YOUNG]}),  # tendrá 17
        ((2004, 2, 29), (2022, 2, 28), {"hire_date": [TOO_YOUNG]}),
        # Restar 18 años a un 29 de febrero daría el 1 de marzo y lo aceptaría con 17.
        ((2006, 3, 1), (2024, 2, 29), {"hire_date": [TOO_YOUNG]}),
        ((2027, 1, 1), (2020, 1, 6), {"hire_date": [TOO_YOUNG]}),  # nacimiento futuro
    ],
)
def test_dates_one_day_past_the_limits_are_rejected(today, birth, hire, errors):
    employee = make(birth_date=datetime.date(*birth), hire_date=datetime.date(*hire))
    assert errors_of(employee) == errors


@pytest.mark.parametrize("missing", ["birth_date", "hire_date"])
def test_a_missing_date_is_only_reported_as_missing(today, missing):
    assert list(errors_of(make(**{missing: None}))) == [missing]
