"""La regla B6 de punta a punta: administrar cuentas exige el rol TI (spec 006, T631).

`users.view` y `users.manage` se dan a RH desde la consola, como lo haría TI, y aun así RH solo
puede mirar (FR-012, FR-026, FR-027, FR-030; SC-004, SC-005; PERMISOS §6.1).
"""

import pytest
from django.contrib.auth import SESSION_KEY
from django.contrib.sessions.models import Session
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.tests.users_helpers import account, linked, usernames, window_data
from apps.audit.models import AuditLog
from apps.authz.models import Role, UserRole
from apps.authz.tests.test_admin import assert_saved, change_url, form_data, permissions
from apps.employees.models import Employee
from apps.employees.tests.helpers import HX, PASSWORD, denials, page_of, window

pytestmark = pytest.mark.django_db

ACTIONS = ["create", "update", "reset_password", "deactivate", "activate"]


def signed_in(user):
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def ti():
    return signed_in(account("zzti", "TI"))


@pytest.fixture
def targets():
    """Una cuenta activa con su sesión abierta y otra desactivada, las dos con empleado activo."""
    active = linked("ana.lopez", "1024", "Empleado", first_name="Ana")
    off = linked("beto", "0002", "Empleado", first_name="Beto")
    User.objects.filter(pk=off.pk).update(is_active=False)
    person = Client()
    person.post(reverse("accounts:login"), {"username": "ana.lopez", "password": PASSWORD})
    assert sessions(active)
    return {"active": active, "off": off}


def grant(ti, *codes):
    """Da los permisos a RH con el formulario del rol en `/admin`."""
    rh = Role.objects.get(name="RH")
    data = form_data(ti, rh, add=[(code, "all") for code in codes])
    assert_saved(ti.post(change_url(rh), data))
    assert {code: "all" for code in codes}.items() <= permissions(rh).items()


def request_of(action, targets, ti):
    """Dirección y datos de un envío que a TI le funciona."""
    if action == "create":
        role = Role.objects.get(name="Jefe")
        data = {"username": "nueva", "employee": "ninguno", "roles": [str(role.pk)]}
        return reverse("users:create"), data
    target = targets["off" if action == "activate" else "active"]
    address = reverse(f"users:{action}", args=[target.pk])
    if action != "update":
        return address, {}
    opened = window(ti.get(address, headers=HX))
    return address, window_data(opened) | {"username": "ana.nueva"}


def sessions(user):
    return sorted(
        s.pk for s in Session.objects.all() if s.get_decoded().get(SESSION_KEY) == str(user.pk)
    )


def snapshot(targets):
    """Cuentas con sus contraseñas, roles, vínculos y sesiones de las cuentas atacadas."""
    return (
        list(User.objects.order_by("pk").values()),
        list(UserRole.objects.order_by("pk").values_list("user", "role")),
        list(Employee.objects.order_by("pk").values_list("pk", "user")),
        {name: sessions(user) for name, user in targets.items()},
    )


def assert_denied_write(client, address, data, targets):
    """403, nada cambia y queda exactamente una negación."""
    before, records = snapshot(targets), AuditLog.objects.count()
    denied = list(denials().values_list("pk", flat=True))

    response = client.post(address, data, headers=HX)

    assert response.status_code == 403
    assert snapshot(targets) == before
    assert AuditLog.objects.count() == records + 1
    (row,) = denials().exclude(pk__in=denied)
    assert (row.action, row.data) == (
        "users.manage",
        {"permission": "users.manage", "method": "POST", "path": address},
    )


def has_users_tab(client):
    return bool(page_of(client.get(reverse("employees:directory"))).all("users-tab"))


# --- RH con users.view y users.manage dados en la consola ---


def test_rh_sees_the_list_without_any_way_to_manage(ti, targets):
    grant(ti, "users.view", "users.manage")
    rh = signed_in(account("rh", "RH"))

    page = page_of(rh.get(reverse("users:directory")))

    assert {"ana.lopez", "rh"} <= set(usernames(page))
    assert page.all("user-new") == page.all("card-menu") == []
    assert [n for n in page.walk() if "users-changed" in n.attrs.get("hx-trigger", "")] == []


@pytest.mark.parametrize("action", ACTIONS)
def test_rh_cannot_open_any_window_and_nothing_is_recorded(ti, targets, action):
    grant(ti, "users.view", "users.manage")
    rh = signed_in(account("rh", "RH"))
    address, _ = request_of(action, targets, ti)
    records = AuditLog.objects.count()

    assert rh.get(address, headers=HX).status_code == 403

    assert AuditLog.objects.count() == records


@pytest.mark.parametrize("action", ACTIONS)
def test_rh_write_is_denied_and_recorded(ti, targets, action):
    grant(ti, "users.view", "users.manage")
    rh = signed_in(account("rh", "RH"))

    assert_denied_write(rh, *request_of(action, targets, ti), targets)


@pytest.mark.parametrize("action", ACTIONS)
def test_the_same_write_works_for_it(ti, targets, action):
    """Los 403 de arriba son por B6, no porque los datos estén mal."""
    address, data = request_of(action, targets, ti)
    before = snapshot(targets)

    response = ti.post(address, data, headers=HX)

    assert response.status_code == 200
    assert "users-changed" in response["HX-Trigger-After-Swap"]
    assert snapshot(targets) != before
    assert not denials().exists()


def test_manage_without_view_gives_neither_list_nor_tab(ti):
    grant(ti, "users.manage")
    rh = signed_in(account("rh", "RH"))

    assert rh.get(reverse("users:directory")).status_code == 403
    assert not has_users_tab(rh)


def test_somebody_with_rh_and_it_manages_accounts(ti, targets):
    """B6 mira el rol TI, no por qué rol llegó el permiso."""
    grant(ti, "users.view", "users.manage")
    both = signed_in(account("dos", "RH", "TI"))

    page = page_of(both.get(reverse("users:directory")))

    assert page.one("user-new")
    assert page.all("card-menu")
    address, data = request_of("create", targets, ti)
    assert both.post(address, data, headers=HX).status_code == 200
    assert User.objects.filter(username="nueva").exists()


# --- los roles iniciales (SC-004, SC-005) ---


@pytest.mark.parametrize("role", ["RH", "Jefe", "Empleado"])
def test_initial_roles_get_nothing(ti, targets, role):
    client = signed_in(account("otra", role))

    assert client.get(reverse("users:directory")).status_code == 403
    assert not has_users_tab(client)
    for action in ACTIONS:
        assert_denied_write(client, *request_of(action, targets, ti), targets)
