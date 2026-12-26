import datetime

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.audit.models import AuditLog
from apps.authz.authorize import AccessDenied, authorize
from apps.authz.models import Role
from apps.authz.services import set_user_roles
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


def test_editing_saves_every_field_of_the_model_except_the_link_and_the_status():
    """La edición guarda una lista fija: un campo nuevo que falte en ella se perdería sin aviso."""
    names = {field.name for field in Employee._meta.concrete_fields}
    assert set(services.EDITED_FIELDS) == names - {"id", "user", "is_active"}
    assert set(services.AUDITED_FIELDS) == set(services.EDITED_FIELDS) | {"is_active"}


# --- 005 FR-027: quién puede guardar ---


def account_with(username, *role_names):
    """Cuenta con el rol base y los indicados."""
    user = get_user_model().objects.create_user(username)
    set_user_roles(user, Role.objects.filter(name__in=role_names))
    return user


def snapshot():
    """Todo lo guardado de empleados y el número de registros de auditoría."""
    return list(Employee.objects.order_by("pk").values()), AuditLog.objects.count()


def assert_denied_create_and_edit(person, employee):
    before = snapshot()
    with pytest.raises(AccessDenied) as created:
        services.save_employee(
            person, new_employee(employee_number="E-0002", email="otra@lopezcastro.com")
        )
    edited = Employee.objects.get(pk=employee.pk)
    edited.position = "Directora"
    with pytest.raises(AccessDenied) as changed:
        services.save_employee(person, edited)
    assert (created.value.perm, changed.value.perm) == ("employees.manage", "employees.manage")
    assert snapshot() == before


@pytest.mark.parametrize("role_names", [(), ("Jefe",)], ids=["Empleado", "Jefe"])
def test_without_employees_manage_nothing_is_created_nor_edited(actor, role_names):
    employee = services.save_employee(actor, new_employee())
    assert_denied_create_and_edit(account_with("sin.permiso", *role_names), employee)


@pytest.mark.parametrize("role_name", ["RH", "TI"])
def test_rh_and_it_create_and_edit(role_name):
    person = account_with("con.permiso", role_name)
    employee = services.save_employee(person, new_employee())
    employee = Employee.objects.get(pk=employee.pk)
    employee.position = "Directora"
    services.save_employee(person, employee)
    assert Employee.objects.get(pk=employee.pk).position == "Directora"
    assert list(AuditLog.objects.order_by("pk").values_list("action", "user_id")) == [
        ("employees.create", person.pk),
        ("employees.update", person.pk),
    ]


def test_a_denied_edit_is_decided_over_the_stored_record(actor):
    """Si decidiera la instancia editada, bastaría con cambiarle el departamento para alcanzarla."""
    stored_dept = Department.objects.create(name="Sistemas")
    other_dept = Department.objects.create(name="Finanzas")
    employee = services.save_employee(actor, new_employee(department=stored_dept))
    edited = Employee.objects.get(pk=employee.pk)
    edited.department = other_dept

    with pytest.raises(AccessDenied) as denied:
        services.save_employee(account_with("sin.permiso"), edited)

    assert (denied.value.resource.pk, denied.value.resource.department_id) == (
        employee.pk,
        stored_dept.pk,
    )
    assert Employee.objects.get(pk=employee.pk).department == stored_dept


def lose_the_role(person):
    set_user_roles(get_user_model().objects.get(pk=person.pk), [])


def deactivate_the_account(person):
    get_user_model().objects.filter(pk=person.pk).update(is_active=False)


@pytest.mark.parametrize("revoke", [lose_the_role, deactivate_the_account])
def test_permissions_loaded_before_saving_are_not_trusted(actor, revoke):
    """La persona pierde su permiso con la ventana abierta."""
    employee = services.save_employee(actor, new_employee())
    person = account_with("rh.uno", "RH")
    assert authorize(person, "employees.manage")  # deja los permisos cargados en la instancia
    revoke(person)
    assert_denied_create_and_edit(person, employee)


# --- 005: la edición nunca cambia el estado ---


@pytest.mark.parametrize("active_when_read", [True, False], ids=["baja", "reactivación"])
def test_an_edit_with_old_data_keeps_the_current_status(actor, active_when_read):
    employee = services.save_employee(actor, new_employee(is_active=active_when_read))
    stale = Employee.objects.get(pk=employee.pk)
    Employee.objects.filter(pk=employee.pk).update(is_active=not active_when_read)
    stale.position = "Directora"

    services.save_employee(actor, stale)

    stored = Employee.objects.get(pk=employee.pk)
    assert (stored.is_active, stored.position) == (not active_when_read, "Directora")
    assert AuditLog.objects.get(action="employees.update").data == {
        "changes": {"position": {"old": "Analista", "new": "Directora"}}
    }


def test_two_people_editing_the_same_employee_keep_the_last_value_and_two_records(actor):
    other = account_with("rh.uno", "RH")
    employee = services.save_employee(actor, new_employee())
    first_form = Employee.objects.get(pk=employee.pk)
    second_form = Employee.objects.get(pk=employee.pk)
    first_form.position = "Líder"
    second_form.position = "Directora"

    services.save_employee(actor, first_form)
    services.save_employee(other, second_form)

    assert Employee.objects.get(pk=employee.pk).position == "Directora"
    entries = AuditLog.objects.filter(action="employees.update").order_by("pk")
    assert [(entry.user_id, entry.data["changes"]) for entry in entries] == [
        (actor.pk, {"position": {"old": "Analista", "new": "Líder"}}),
        (other.pk, {"position": {"old": "Líder", "new": "Directora"}}),
    ]


# --- 005 FR-013: choques de unicidad al guardar ---


@pytest.mark.parametrize("operation", ["alta", "edición"])
@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("employee_number", "E-0007", "Ya existe un empleado con ese número."),
        ("email", "nueva@lopezcastro.com", "Ese correo ya pertenece a otro empleado."),
    ],
)
def test_a_clash_at_save_time_is_an_error_of_its_field(actor, operation, field, value, message):
    if operation == "alta":
        employee = new_employee()
    else:
        saved = services.save_employee(actor, new_employee())
        employee = Employee.objects.get(pk=saved.pk)
        employee.position = "Directora"
    setattr(employee, field, value)
    employee.full_clean()  # el formulario validó antes de que entrara la otra fila
    new_employee(
        **{"employee_number": "E-0002", "email": "otra@lopezcastro.com", field: value}
    ).save()
    before = snapshot()

    with pytest.raises(ValidationError) as error:
        services.save_employee(actor, employee)

    assert error.value.message_dict == {field: [message]}
    assert snapshot() == before


def test_an_integrity_error_with_another_cause_is_raised_as_is(actor):
    with pytest.raises(IntegrityError):
        services.save_employee(actor, new_employee(department_id=999999))
    assert snapshot() == ([], 0)
