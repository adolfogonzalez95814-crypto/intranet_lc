"""Permisos por petición y denegación vista desde el navegador (FR-012, FR-013, SC-004)."""

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from apps.authz.models import RolePermission
from apps.authz.services import set_user_roles
from apps.employees.models import Employee

pytestmark = [pytest.mark.django_db, pytest.mark.urls("tests.urls_authz")]

MIDDLEWARE = "apps.authz.middleware.PermissionsMiddleware"


def login(client, org, who):
    client.force_login(org.users[who])
    return client


def phone(org, key):
    return Employee.objects.get(pk=org.employees[key].pk).phone


def assert_denied(response, org, key="ana"):
    html = response.content.decode()
    assert response.status_code == 403
    assert "Acceso denegado" in html
    assert "No tienes permiso para ver esta página." in html
    assert "Ir al inicio" in html and 'href="/"' in html
    record = org.employees[key]
    assert record.first_name not in html
    assert record.email not in html


@pytest.mark.parametrize("path", ["/consulta/", "/clase/"])
def test_page_without_permission_shows_the_403_page(client, org, path):
    assert_denied(login(client, org, "luis").get(path), org)


def test_page_with_permission_answers(client, org):
    login(client, org, "rh")
    assert client.get("/consulta/").content == b"consulta"
    assert client.get("/clase/").content == b"clase"


@pytest.mark.usefixtures("base_role_004")
def test_partial_gets_the_same_403_as_the_full_page(client, org):
    login(client, org, "luis")
    url = f"/registro/{org.employees['ana'].pk}/"
    full = client.get(url)
    partial = client.get(url, headers={"HX-Request": "true"})
    assert_denied(full, org)
    assert_denied(partial, org)
    assert partial.content == full.content


@pytest.mark.usefixtures("base_role_004")
@pytest.mark.parametrize("url", ["/escritura/{}/", "/escritura-registro/{}/"])
@pytest.mark.parametrize("htmx", [False, True])
def test_denied_write_changes_nothing(client, org, url, htmx):
    headers = {"HX-Request": "true"} if htmx else {}
    response = login(client, org, "luis").post(
        url.format(org.employees["ana"].pk), {"phone": "999"}, headers=headers
    )
    assert_denied(response, org)
    assert phone(org, "ana") == "555"


@pytest.mark.parametrize("url", ["/escritura/{}/", "/escritura-registro/{}/"])
def test_allowed_write_is_saved(client, org, url):
    response = login(client, org, "rh").post(url.format(org.employees["ana"].pk), {"phone": "999"})
    assert response.status_code == 200
    assert phone(org, "ana") == "999"


def test_removed_role_counts_on_the_next_click(client, org):
    login(client, org, "rh")
    assert client.get("/consulta/").status_code == 200
    set_user_roles(org.users["rh"], [])
    assert client.get("/consulta/").status_code == 403


def test_changed_role_permissions_count_on_the_next_click(client, org):
    login(client, org, "rh")
    assert client.get("/consulta/").status_code == 200
    row = RolePermission.objects.get(role__name="RH", permission__code="module.rh.access")
    row.delete()
    assert client.get("/consulta/").status_code == 403
    row.pk = None
    row.save()
    assert client.get("/consulta/").status_code == 200


@pytest.mark.usefixtures("base_role_004")
@pytest.mark.parametrize("change", ["department", "employee"])
def test_changed_employee_or_department_counts_on_the_next_click(client, org, change):
    login(client, org, "boss_a")
    url = f"/registro/{org.employees['luis'].pk}/"
    assert client.get(url).status_code == 200
    mine = Employee.objects.filter(pk=org.employees["boss_a"].pk)
    if change == "department":
        mine.update(department=org.systems)
    else:
        mine.update(user=None)
    assert client.get(url).status_code == 403


def queries(org, path, who="rh", *, with_permissions=True, settings):
    """Consultas de una petición, con o sin el middleware de permisos."""
    if not with_permissions:
        settings.MIDDLEWARE = [m for m in settings.MIDDLEWARE if m != MIDDLEWARE]
    client = Client()
    client.force_login(org.users[who])
    with CaptureQueriesContext(connection) as captured:
        assert client.get(path).status_code == 200
    return len(captured)


@pytest.mark.parametrize("path", ["/sin-permisos/", "/consulta/", "/consulta-menu/"])
def test_at_most_two_more_queries_per_request(org, settings, path):
    with_them = queries(org, path, settings=settings)
    # `/sin-permisos/` sin middleware da lo que cuesta solo la sesión y el usuario.
    base = queries(org, "/sin-permisos/", with_permissions=False, settings=settings)
    assert with_them == base + 2


@pytest.mark.parametrize("path", ["/salud/", "/publica/"])
def test_public_views_add_no_queries(org, settings, path):
    # Django ya carga la sesión y el usuario en ellas: se compara con no tener el middleware.
    with_them = queries(org, path, settings=settings)
    assert with_them == queries(org, path, with_permissions=False, settings=settings)


def test_visitor_without_session_is_sent_to_login(client, org, django_assert_num_queries):
    with django_assert_num_queries(0):
        response = client.get("/consulta/")
    assert response.status_code == 302
    assert response["Location"].startswith("/cuenta/login/")
