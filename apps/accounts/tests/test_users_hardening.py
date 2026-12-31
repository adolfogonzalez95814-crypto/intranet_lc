"""Envíos manipulados, fallos del servidor y textos hostiles en las ventanas de "Usuarios en
sistema" (spec 006, revisión de T632; FR-018, FR-021, FR-027, FR-030)."""

import pytest
from django.contrib.auth import base_user
from django.template import base
from django.urls import reverse
from django.views.debug import ExceptionReporter

from apps.accounts import services
from apps.accounts.models import User
from apps.accounts.tests.users_helpers import account, linked, window_data
from apps.audit.models import AuditLog
from apps.authz.models import Role, RolePermission
from apps.employees.models import Employee
from apps.employees.tests.helpers import HX, denials, employee, window

pytestmark = pytest.mark.django_db

SECRET = "ZzSecretaZz99"


@pytest.fixture
def ti(client):
    user = account("zzti", "TI")
    client.force_login(user)
    return user


@pytest.fixture
def ana():
    return linked("ana.lopez", "1024", "Empleado")


def url(action, user):
    return reverse(f"users:{action}", args=[user.pk])


def edition(client, user):
    return window_data(window(client.get(url("update", user), headers=HX)))


def ids(*names):
    return [str(Role.objects.get(name=name).pk) for name in names]


def stored(user):
    return User.objects.values().get(pk=user.pk), list(user.user_roles.values_list("role", flat=1))


# --- la cuenta propia: lo que su ventana nunca enviaría se niega y se registra ---


@pytest.mark.parametrize("headers", [HX, {}])
@pytest.mark.parametrize(
    "case", ["valid_role", "base_role", "unknown_role", "with_error", "no_role", "taken", "unknown"]
)
def test_manipulated_own_account_is_denied_also_with_invalid_values(client, ti, ana, case, headers):
    own = employee("5000", user=ti)
    sent = {
        "valid_role": {"roles": ids("TI", "RH")},
        "base_role": {"roles": ids("TI", "Empleado")},
        "unknown_role": {"roles": [*ids("TI"), "999999"]},
        "with_error": {"roles": ids("TI", "RH"), "username": ""},
        "no_role": {"roles": [""]},
        "taken": {"employee": str(ana.employee.pk)},
        "unknown": {"employee": "999999"},
    }[case]
    data = edition(client, ti) | sent
    before = stored(ti)

    assert client.post(url("update", ti), data, headers=headers).status_code == 403

    assert stored(ti) == before
    assert Employee.objects.get(pk=own.pk).user == ti
    (row,) = denials()
    assert (row.user, row.action, row.entity_id) == (ti, "users.manage", str(ti.pk))
    assert not AuditLog.objects.filter(result="ALLOW").exists()


def test_own_values_sent_unchanged_are_not_a_manipulation(client, ti):
    own = employee("5000", user=ti)
    data = edition(client, ti) | {"roles": ids("TI"), "employee": str(own.pk)}

    assert client.post(url("update", ti), data, headers=HX).status_code == 200
    assert not denials().exists()


def test_old_window_of_the_own_account_is_not_a_manipulation(client, ti):
    """Se abrió sin empleado y otra persona de TI lo vinculó entre medias."""
    data = edition(client, ti)
    assert data["employee"] == "ninguno"
    employee("5000", user=ti)

    page = window(client.post(url("update", ti), data, headers=HX))

    assert page.one("form-error").text.startswith("Los datos de esta cuenta cambiaron")
    assert not denials().exists()


# --- la contraseña no sale en el informe de error de Django ---


def report_of(response):
    assert response.status_code == 500
    html = ExceptionReporter(response.wsgi_request, *response.exc_info).get_traceback_html()
    assert "explota" in html
    return html


def generate(client, ana, action):
    """Una petición que genera una contraseña con cada ventana."""
    address, data = url("reset_password", ana), {}
    if action == "create":
        address, data = reverse("users:create"), {"username": "nueva", "employee": "ninguno"}
    elif action == "update":
        address, data = url("update", ana), edition(client, ana) | {"employee": "ninguno"}
    return address, data


@pytest.mark.parametrize("failure", ["render", "hash"])
@pytest.mark.parametrize("action", ["create", "update", "reset_password"])
def test_error_report_does_not_show_the_password(client, ti, ana, monkeypatch, action, failure):
    address, data = generate(client, ana, action)
    monkeypatch.setattr(services, "generate_password", lambda: SECRET)
    if failure == "render":
        render = base.render_value_in_context

        def fail(value, context):
            if value == SECRET:
                raise RuntimeError("explota")
            return render(value, context)

        monkeypatch.setattr(base, "render_value_in_context", fail)
    else:

        def fail(password):
            raise RuntimeError("explota")

        monkeypatch.setattr(base_user, "make_password", fail)
    client.raise_request_exception = False

    assert SECRET not in report_of(client.post(address, data, headers=HX))


# --- las demás ventanas ---


@pytest.mark.parametrize("action", ["reset_password", "deactivate", "activate"])
def test_manage_without_view_finds_no_account(client, ti, ana, action):
    """La cuenta se busca entre las que la persona puede ver, en todas las ventanas."""
    User.objects.filter(pk=ana.pk).update(is_active=action != "activate")
    RolePermission.objects.filter(role__name="TI", permission__code="users.view").delete()
    before = stored(ana)

    assert client.get(url(action, ana), headers=HX).status_code == 404
    assert client.post(url(action, ana), headers=HX).status_code == 404
    assert stored(ana) == before


@pytest.mark.parametrize(
    "garbage", [{"employee": "9" * 5000}, {"seen_state": "[" * 5000}], ids=["employee", "state"]
)
def test_oversized_values_do_not_break_the_window(client, ti, ana, garbage):
    data = edition(client, ana) | garbage

    page = window(client.post(url("update", ana), data, headers=HX))

    assert page.one("user-form")
    assert not AuditLog.objects.filter(action="users.update").exists()


def test_names_are_escaped_in_the_list_and_the_windows(client, ti):
    hostile = '"><img src=x>'
    user = account("rara", "Empleado", first_name=hostile)
    User.objects.filter(pk=user.pk).update(username=hostile)
    Role.objects.create(name=hostile)

    pages = [
        client.get(reverse("users:directory")),
        client.get(url("update", user), headers=HX),
        client.get(url("reset_password", user), headers=HX),
        client.get(url("deactivate", user), headers=HX),
        client.post(url("reset_password", user), headers=HX),
    ]

    for response in pages:
        body = response.content.decode()
        assert "&lt;img src=x" in body and "<img src=x" not in body
