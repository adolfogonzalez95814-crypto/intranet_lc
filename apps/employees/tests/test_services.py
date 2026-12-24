import datetime

import pytest
from django.contrib.auth import get_user_model

from apps.audit.models import AuditLog
from apps.employees import services
from apps.employees.models import Employee
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db


@pytest.fixture
def actor():
    return get_user_model().objects.create_superuser("ti", "clave-Segura-123")


def new_employee(**extra):
    data = {
        "employee_number": "E-0001",
        "first_name": "Ana",
        "last_name": "López",
        "position": "Analista",
        "email": "ana@lopezcastro.com",
        "phone": "5551234567",
        "birth_date": datetime.date(1990, 5, 17),
        "hire_date": datetime.date(2020, 1, 6),
    }
    data.update(extra)
    return Employee(**data)


def test_create_logs_all_fields_except_user(actor):
    dept = Department.objects.create(name="Sistemas")
    branch = Branch.objects.create(name="Matriz")
    employee = services.save_employee(actor, new_employee(department=dept, branch=branch))
    entry = AuditLog.objects.get(action="employees.create")
    assert (entry.entity, entry.entity_id, entry.user, entry.result) == (
        "employee",
        str(employee.pk),
        actor,
        "ALLOW",
    )
    assert entry.data == {
        "values": {
            "employee_number": "E-0001",
            "first_name": "Ana",
            "last_name": "López",
            "position": "Analista",
            "email": "ana@lopezcastro.com",
            "phone": "5551234567",
            "birth_date": "1990-05-17",
            "hire_date": "2020-01-06",
            "department": {"id": dept.pk, "label": "Sistemas"},
            "branch": {"id": branch.pk, "label": "Matriz"},
            "manager": None,
            "is_active": True,
        }
    }
    assert "user" not in entry.data["values"]


def test_changes_to_department_branch_manager_and_email_keep_old_and_new(actor):
    old_dept = Department.objects.create(name="Sistemas")
    new_dept = Department.objects.create(name="Finanzas")
    boss = services.save_employee(
        actor, new_employee(employee_number="E-0009", email="jefa@lopezcastro.com")
    )
    employee = services.save_employee(actor, new_employee(department=old_dept))
    employee = Employee.objects.get(pk=employee.pk)
    employee.department = new_dept
    employee.manager = boss
    employee.email = "ana.nueva@lopezcastro.com"
    services.save_employee(actor, employee)
    changes = AuditLog.objects.get(action="employees.update").data["changes"]
    assert changes == {
        "department": {
            "old": {"id": old_dept.pk, "label": "Sistemas"},
            "new": {"id": new_dept.pk, "label": "Finanzas"},
        },
        "manager": {"old": None, "new": {"id": boss.pk, "label": str(boss)}},
        "email": {"old": "ana@lopezcastro.com", "new": "ana.nueva@lopezcastro.com"},
    }


def test_only_changed_fields_are_logged(actor):
    employee = services.save_employee(actor, new_employee())
    employee = Employee.objects.get(pk=employee.pk)
    employee.phone = "5559999999"
    services.save_employee(actor, employee)
    assert AuditLog.objects.get(action="employees.update").data == {
        "changes": {"phone": {"old": "5551234567", "new": "5559999999"}}
    }


def test_saving_without_changes_logs_nothing(actor):
    employee = services.save_employee(actor, new_employee())
    services.save_employee(actor, Employee.objects.get(pk=employee.pk))
    assert not AuditLog.objects.filter(action="employees.update").exists()


def test_user_link_is_not_audited_here(actor):
    employee = services.save_employee(actor, new_employee())
    employee = Employee.objects.get(pk=employee.pk)
    employee.user = actor
    services.save_employee(actor, employee)
    assert not AuditLog.objects.filter(action="employees.update").exists()


def test_if_logging_fails_nothing_is_saved(actor, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("audit down")

    monkeypatch.setattr(services, "log_event", boom)
    with pytest.raises(RuntimeError):
        services.save_employee(actor, new_employee())
    assert Employee.objects.count() == 0


def test_if_logging_fails_an_edit_is_rolled_back(actor, monkeypatch):
    employee = services.save_employee(actor, new_employee())
    monkeypatch.setattr(
        services, "log_event", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x"))
    )
    employee = Employee.objects.get(pk=employee.pk)
    employee.position = "Directora"
    with pytest.raises(RuntimeError):
        services.save_employee(actor, employee)
    assert Employee.objects.get(pk=employee.pk).position == "Analista"


@pytest.mark.parametrize("linked_before", [True, False], ids=["retirado", "puesto"])
def test_an_old_form_does_not_change_the_account_link(actor, linked_before):
    """004 T418: el vínculo decide lo que ve una persona y solo lo cambia la cuenta."""
    account = get_user_model().objects.create_user("ana")
    employee = services.save_employee(actor, new_employee())
    Employee.objects.filter(pk=employee.pk).update(user=account if linked_before else None)
    stale = Employee.objects.get(pk=employee.pk)
    current = None if linked_before else account
    Employee.objects.filter(pk=employee.pk).update(user=current)
    stale.position = "Directora"

    services.save_employee(actor, stale)

    stored = Employee.objects.get(pk=employee.pk)
    assert (stored.user, stored.position) == (current, "Directora")


def test_editing_saves_every_field_of_the_model_except_the_account_link():
    """La edición guarda una lista fija: un campo nuevo que falte en ella se perdería sin aviso."""
    names = {field.name for field in Employee._meta.concrete_fields}
    assert set(services.AUDITED_FIELDS) == names - {"id", "user"}
