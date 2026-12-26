"""Layout con sesión: nombre de la persona y cierre de sesión por POST (FR-007, FR-008)."""

import datetime
import re

import pytest
from django.contrib.auth import SESSION_KEY, get_user_model
from django.test import Client
from django.urls import reverse

from apps.authz.models import Role, RolePermission
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.employees.tests.helpers import (
    HX,
    account,
    assert_saved,
    card_names,
    filled,
    page_of,
    window,
)
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db


def home_html(client, **user_fields):
    user = get_user_model().objects.create_user("ana.lopez", "clave-Segura-123", **user_fields)
    client.force_login(user)
    return client.get(reverse("core:home")).content.decode()


def user_name(html):
    return re.search(r'data-ui="user-name"[^>]*>([^<]*)<', html).group(1).strip()


def test_sidebar_shows_first_and_last_name(client):
    html = home_html(client, first_name="Ana", last_name="López Castro")

    assert user_name(html) == "Ana López Castro"
    assert "Nombre Apellido" not in html


def test_sidebar_falls_back_to_the_username_without_names(client):
    """Spec 003 FR-024 / FR-035: sin nombre, la barra muestra el nombre de usuario."""
    html = home_html(client)

    assert user_name(html) == "ana.lopez"


def linked_employee(user, **extra):
    data = {
        "employee_number": "E-0001",
        "first_name": "Ana",
        "last_name": "López",
        "position": "Analista",
        "email": "ana.lopez@lopezcastro.com",
        "phone": "5551234567",
        "birth_date": datetime.date(1990, 5, 17),
        "hire_date": datetime.date(2020, 1, 6),
    }
    return Employee.objects.create(user=user, **(data | extra))


@pytest.mark.parametrize("own_name", [{}, {"first_name": "Anita", "last_name": "Pérez"}])
def test_sidebar_shows_the_employee_name_not_the_account_one(client, own_name):
    """Spec 006 FR-032: con empleado manda su nombre, aunque la cuenta tenga otro."""
    user = get_user_model().objects.create_user("alopez", "clave-Segura-123", **own_name)
    linked_employee(user)
    client.force_login(user)

    html = client.get(reverse("core:home")).content.decode()

    assert user_name(html) == "Ana López"
    assert "ana.lopez@lopezcastro.com" not in html
    assert "Anita" not in html


def test_a_name_corrected_by_hr_is_seen_on_the_next_request(client):
    """Spec 006 FR-032 y SC-009: la misma sesión, y el mismo nombre que en el directorio."""
    user = login_with_roles(client, "Empleado", username="alopez")
    person = linked_employee(
        user,
        department=Department.objects.create(name="Sistemas"),
        branch=Branch.objects.create(name="Matriz"),
    )
    assert user_name(client.get(reverse("core:home")).content.decode()) == "Ana López"
    hr = Client()
    hr.force_login(account("gestor", "RH"))
    url = reverse("employees:update", args=[person.pk])
    data = filled(window(hr.get(url, headers=HX)))

    assert_saved(
        hr.post(url, {**data, "first_name": "Ana María", "last_name": "López Ruiz"}, headers=HX),
        "Cambios guardados.",
    )

    html = client.get(reverse("core:home")).content.decode()
    assert user_name(html) == "Ana María López Ruiz"
    directory = page_of(client.get(reverse("employees:directory")))
    assert user_name(html) in card_names(directory)


def user_role(html):
    return re.search(r'data-ui="user-role"[^>]*>([^<]*)<', html).group(1).strip()


def nav_items(html):
    nav = re.search(r'<nav[^>]*data-ui="nav".*?</nav>', html, re.S).group(0)
    return re.findall(r'<\w+[^>]*data-ui="nav-item".*?</\w+>\s*</a>', nav, re.S)


def login_with_roles(client, *names, username="ana.lopez"):
    user = get_user_model().objects.create_user(username, "clave-Segura-123")
    if names:
        set_user_roles(user, Role.objects.filter(name__in=names))
    client.force_login(user)
    return user


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (("TI",), "TI"),
        (("Empleado",), "Empleado"),
        (("Jefe", "RH"), "Jefe · RH"),
        ((), "Sin rol"),
    ],
)
def test_sidebar_shows_the_real_role_and_the_entries_of_its_permissions(client, names, expected):
    login_with_roles(client, *names)

    html = client.get(reverse("core:home")).content.decode()

    assert user_role(html) == expected
    assert "Rol del usuario" not in html
    home, *others = nav_items(html)
    assert "Home" in home
    assert 'aria-current="page"' in home
    # Sin roles no hay `employees.view`: ni la entrada ni su texto.
    assert len(others) == (1 if names else 0)
    assert ("Empleados/Usuarios" in html) == bool(names)
    for entry in others:
        assert "Empleados/Usuarios" in entry
        assert f'href="{reverse("employees:directory")}"' in entry
        assert "aria-current" not in entry


def test_employees_entry_is_the_active_one_in_the_directory(client):
    login_with_roles(client, "Empleado")

    html = client.get(reverse("employees:directory")).content.decode()

    home, employees = nav_items(html)
    assert "aria-current" not in home
    assert "Empleados/Usuarios" in employees
    assert 'aria-current="page"' in employees


def test_no_entry_is_marked_on_another_page(client):
    login_with_roles(client, "TI")

    html = client.get(reverse("accounts:password_change")).content.decode()

    home, employees = nav_items(html)
    assert "aria-current" not in home
    assert "Empleados/Usuarios" in employees
    assert "aria-current" not in employees
    assert user_role(html) == "TI"
    assert "Rol del usuario" not in html


@pytest.mark.urls("tests.urls_authz")
def test_module_entry_and_role_follow_the_roles_on_the_next_click(client):
    user = login_with_roles(client, "RH")

    html = client.get("/modulo/").content.decode()
    assert 'data-ui="test-module"' in html
    assert user_role(html) == "RH"
    home, employees = nav_items(html)
    assert "aria-current" not in home
    assert "aria-current" not in employees

    set_user_roles(user, [])
    html = client.get("/modulo/").content.decode()
    assert 'data-ui="test-module"' not in html
    assert user_role(html) == "Empleado"


@pytest.mark.urls("tests.urls_authz")
def test_module_entry_follows_the_permission_of_the_role(client):
    login_with_roles(client, "Empleado")
    assert 'data-ui="test-module"' not in client.get("/modulo/").content.decode()

    row = RolePermission.objects.get(role__name="RH", permission__code="module.rh.access")
    base = Role.objects.get(system_key=Role.BASE)
    given = RolePermission.objects.create(role=base, permission=row.permission, scope="all")
    assert 'data-ui="test-module"' in client.get("/modulo/").content.decode()

    given.delete()
    assert 'data-ui="test-module"' not in client.get("/modulo/").content.decode()


def test_logout_is_a_post_form_with_csrf_token(client):
    html = home_html(client)

    form = re.search(r"<form[^>]*>.*?</form>", html, re.S)
    assert form is not None
    tag = re.match(r"<form[^>]*>", form.group(0)).group(0)
    assert 'method="post"' in tag.lower()
    assert f'action="{reverse("accounts:logout")}"' in tag
    assert "csrfmiddlewaretoken" in form.group(0)
    assert re.search(r'<button[^>]*type="submit"[^>]*data-ui="logout"', form.group(0))


def test_logout_is_enabled_and_not_a_get_link(client):
    html = home_html(client)

    assert 'aria-disabled="true"' not in html
    assert not re.search(r'<a[^>]*data-ui="logout"', html)


def test_submitting_the_sidebar_form_ends_the_session(client):
    home_html(client)

    response = client.post(reverse("accounts:logout"))

    assert response["Location"] == reverse("accounts:login")
    assert SESSION_KEY not in client.session
