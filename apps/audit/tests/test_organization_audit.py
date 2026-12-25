"""Auditoría de organización de punta a punta por la consola (spec 003, T312; SC-004).

Todo pasa por HTTP en `/admin/`: cada alta o edición deja exactamente un evento con los códigos
de `docs/PERMISOS.md` §10 (US7-1 a US7-5), guardar sin cambios no deja ninguno (US7-3) y lo
registrado no se puede agregar, modificar ni borrar desde la consola (US7-6).
"""

import datetime
import re

import pytest
from django.contrib.auth import get_user_model

from apps.audit.models import AuditLog
from apps.employees.models import Employee
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def ti():
    return User.objects.create_superuser("ti", "clave-Segura-123")


@pytest.fixture
def ti_client(client, ti):
    client.force_login(ti)
    return client


# --- Ayudantes: URLs y datos de los formularios de la consola ----------------


def add_url(model):
    return f"/admin/{model._meta.app_label}/{model._meta.model_name}/add/"


def change_url(obj):
    return f"/admin/{obj._meta.app_label}/{obj._meta.model_name}/{obj.pk}/change/"


def make_employee(number, first, last, **extra):
    return Employee.objects.create(
        employee_number=number,
        first_name=first,
        last_name=last,
        position="Analista",
        email=f"{first.lower()}.{number.lower()}@lopezcastro.com",
        phone="5551234567",
        birth_date=datetime.date(1990, 5, 17),
        hire_date=datetime.date(2020, 1, 6),
        **extra,
    )


def employee_data(employee):
    return {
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


def user_data(client, user, **extra):
    html = client.get(change_url(user)).content.decode()
    data = {
        "access_state": re.search(r'name="access_state" value="([^"]*)"', html).group(1),
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "is_active": "on",
        "employee": getattr(getattr(user, "employee", None), "pk", ""),
        "last_login_0": "",
        "last_login_1": "",
        "date_joined_0": user.date_joined.strftime("%Y-%m-%d"),
        "date_joined_1": user.date_joined.strftime("%H:%M:%S"),
    }
    data.update(extra)
    return data


def ref(obj):
    """Una FK tal como queda en `data` (data-model.md § Auditoría)."""
    return None if obj is None else {"id": obj.pk, "label": str(obj)}


def post_ok(client, url, data):
    """Envía el formulario, exige que se haya guardado (302) y devuelve los eventos nuevos."""
    previous = list(AuditLog.objects.values_list("pk", flat=True))
    response = client.post(url, data)
    # Un formulario con errores responde 200: no debe pasar por "sin eventos".
    assert response.status_code == 302, response.context["errors"]
    return list(AuditLog.objects.exclude(pk__in=previous))


def assert_one_event(events, actor, action, entity, obj, data):
    assert [(e.action, e.entity, e.entity_id, e.user, e.result, e.data) for e in events] == [
        (action, entity, str(obj.pk), actor, "ALLOW", data)
    ]
    assert events[0].created_at is not None


# --- Departamento y sucursal -------------------------------------------------


@pytest.mark.parametrize(
    ("model", "entity", "prefix", "payload", "values", "edit", "changes"),
    [
        (
            Department,
            "department",
            "departments",
            {"name": "Sistemas"},
            {"name": "Sistemas", "receives_tickets": False},
            {"name": "Finanzas", "receives_tickets": "on"},
            {
                "name": {"old": "Sistemas", "new": "Finanzas"},
                "receives_tickets": {"old": False, "new": True},
            },
        ),
        (
            Branch,
            "branch",
            "branches",
            {"name": "Matriz", "is_active": "on"},
            {"name": "Matriz", "is_active": True},
            {"name": "Norte"},  # sin `is_active`: la casilla queda desmarcada
            {
                "name": {"old": "Matriz", "new": "Norte"},
                "is_active": {"old": True, "new": False},
            },
        ),
    ],
    ids=["departamento", "sucursal"],
)
def test_org_create_edit_and_resave(
    ti_client, ti, model, entity, prefix, payload, values, edit, changes
):
    """US7-1, US7-3 y SC-004: alta, edición y guardado sin cambios."""
    events = post_ok(ti_client, add_url(model), payload)
    obj = model.objects.get()
    assert_one_event(events, ti, f"{prefix}.create", entity, obj, {"values": values})

    events = post_ok(ti_client, change_url(obj), edit)
    assert_one_event(events, ti, f"{prefix}.update", entity, obj, {"changes": changes})

    assert post_ok(ti_client, change_url(obj), edit) == []


# --- Empleado ----------------------------------------------------------------


def test_employee_create_edit_and_resave(ti_client, ti):
    """US7-2, US7-3 y SC-004: departamento, sucursal, jefe y correo con anterior y nuevo."""
    sistemas = Department.objects.create(name="Sistemas")
    finanzas = Department.objects.create(name="Finanzas")
    matriz = Branch.objects.create(name="Matriz")
    norte = Branch.objects.create(name="Norte")
    ana = make_employee("E-0001", "Ana", "López")
    pedro = make_employee("E-0002", "Pedro", "Ruiz")
    values = {
        "employee_number": "E-0003",
        "first_name": "Luis",
        "last_name": "Pérez",
        "position": "Analista",
        "email": "luis.perez@lopezcastro.com",
        "phone": "5551234567",
        "birth_date": "1990-05-17",
        "hire_date": "2020-01-06",
    }
    payload = {**values, "department": sistemas.pk, "branch": matriz.pk, "manager": ana.pk}

    events = post_ok(ti_client, add_url(Employee), payload)
    luis = Employee.objects.get(employee_number="E-0003")
    expected = {
        **values,
        "department": ref(sistemas),
        "branch": ref(matriz),
        "manager": ref(ana),
        "is_active": True,
    }
    assert_one_event(events, ti, "employees.create", "employee", luis, {"values": expected})

    edit = employee_data(luis) | {
        "department": finanzas.pk,
        "branch": norte.pk,
        "manager": pedro.pk,
        "email": "l.perez@lopezcastro.com",
    }
    events = post_ok(ti_client, change_url(luis), edit)
    changes = {
        "department": {"old": ref(sistemas), "new": ref(finanzas)},
        "branch": {"old": ref(matriz), "new": ref(norte)},
        "manager": {"old": ref(ana), "new": ref(pedro)},
        "email": {"old": "luis.perez@lopezcastro.com", "new": "l.perez@lopezcastro.com"},
    }
    assert_one_event(events, ti, "employees.update", "employee", luis, {"changes": changes})

    luis.refresh_from_db()
    assert post_ok(ti_client, change_url(luis), employee_data(luis)) == []


# --- Usuario -----------------------------------------------------------------


@pytest.mark.parametrize("linked", [True, False], ids=["con-empleado", "sin-empleado"])
def test_user_create_and_resave(ti_client, ti, linked):
    """US7-3, US7-4 y SC-004: un solo evento por el alta, con o sin vínculo."""
    luis = make_employee("E-0001", "Luis", "Pérez") if linked else None
    payload = {
        "username": "lperez",
        "employee": luis.pk if linked else "",
        "first_name": "",
        "last_name": "",
    }

    events = post_ok(ti_client, add_url(User), payload)
    user = User.objects.get(username="lperez")
    values = {"username": "lperez", "employee": ref(luis), "roles": ["Empleado"]}
    assert_one_event(events, ti, "users.create", "user", user, {"values": values})

    assert post_ok(ti_client, change_url(user), user_data(ti_client, user)) == []


@pytest.mark.parametrize(
    ("before", "after", "username"),
    [
        ("luis", "luis", "luis.perez"),
        (None, "luis", "lperez"),
        ("luis", "ana", "lperez"),
        ("luis", None, "lperez"),
        ("luis", "ana", "luis.perez"),
    ],
    ids=["nombre", "vinculo", "cambio", "retiro", "nombre-y-cambio"],
)
def test_user_edit(ti_client, ti, before, after, username):
    """US7-5 y SC-004: un solo evento con solo lo que cambió; `null` = sin empleado."""
    employees = {
        "ana": make_employee("E-0001", "Ana", "López"),
        "luis": make_employee("E-0002", "Luis", "Pérez"),
        None: None,
    }
    user = User.objects.create_user("lperez", "clave-Segura-123")
    old, new = employees[before], employees[after]
    if old:
        old.user = user
        old.save()

    data = user_data(ti_client, user, username=username, employee=new.pk if new else "")
    events = post_ok(ti_client, change_url(user), data)

    changes = {}
    if username != "lperez":
        changes["username"] = {"old": "lperez", "new": username}
    if old != new:
        changes["employee"] = {"old": ref(old), "new": ref(new)}
    assert_one_event(events, ti, "users.update", "user", user, {"changes": changes})

    user = User.objects.get(pk=user.pk)
    assert post_ok(ti_client, change_url(user), user_data(ti_client, user)) == []


# --- Solo lectura ------------------------------------------------------------


def test_console_events_cannot_be_added_changed_or_deleted(ti_client):
    """US7-6: ni siquiera TI altera lo que dejaron sus propias operaciones."""
    post_ok(ti_client, add_url(Department), {"name": "Sistemas"})
    entry = AuditLog.objects.get()
    snapshot = list(AuditLog.objects.values())
    listing = "/admin/audit/auditlog/"
    forged = {"action": "departments.update", "entity": "department", "result": "ALLOW"}

    assert ti_client.post(add_url(AuditLog), forged).status_code == 403
    assert ti_client.post(change_url(entry), forged).status_code == 403
    assert ti_client.post(f"{listing}{entry.pk}/delete/", {"post": "yes"}).status_code == 403
    # La acción de borrado en lote no existe: se envía igual y no surte efecto.
    ti_client.post(
        listing, {"action": "delete_selected", "_selected_action": [entry.pk], "post": "yes"}
    )

    assert list(AuditLog.objects.values()) == snapshot
