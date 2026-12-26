"""Búsqueda y filtros de "Usuarios en sistema" (spec 006, US1; FR-008 a FR-010)."""

from urllib.parse import parse_qs, urlsplit

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.tests.users_helpers import (
    account,
    card_of,
    get_users,
    linked,
    usernames,
)
from apps.authz.models import Role
from apps.employees.tests.helpers import HX, employee, page_of
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db

EMPTY = "No se encontraron usuarios con esos filtros."
# Cuentas activas de `company`, con la de quien consulta.
ACTIVE = ["ana", "beto", "carla", "proveedor", "zzti"]


@pytest.fixture
def viewer():
    """Persona de TI que consulta; sin empleado y la última en el orden."""
    return account("zzti", "TI")


@pytest.fixture
def company():
    """Dos sucursales, dos departamentos, una cuenta sin empleado y una desactivada."""
    matriz = Branch.objects.create(name="Matriz")
    monterrey = Branch.objects.create(name="Monterrey", is_active=False)
    rh = Department.objects.create(name="Recursos Humanos")
    sistemas = Department.objects.create(name="Sistemas")
    linked(
        "ana",
        "0001",
        "Empleado",
        "Jefe",
        first_name="Ana",
        last_name="López",
        branch=monterrey,
        department=sistemas,
    )
    linked(
        "beto",
        "0002",
        "Empleado",
        "Jefe",
        first_name="Beto",
        email="blopez@empresa.test",
        branch=matriz,
        department=rh,
    )
    linked("carla", "0003", "Empleado", first_name="Carla", branch=monterrey, department=rh)
    account("proveedor", "Empleado", first_name="Pedro", last_name="López")
    user = account("dora.lopez", "Empleado", "Jefe", is_active=False)
    employee("0004", "Dora", user=user, branch=monterrey, department=rh, is_active=False)
    return {"matriz": matriz, "monterrey": monterrey, "rh": rh, "sistemas": sistemas}


def role(name):
    return Role.objects.get(name=name).pk


def many(total, *roles, **data):
    for index in range(1, total + 1):
        linked(f"u{index:02}", f"{index:04}", "Empleado", *roles, **data)


def selected(page, ui):
    """La opción que muestra el navegador: la marcada o, sin ninguna, la primera."""
    options = page.one(ui).by_tag("option")
    marked = [o for o in options if "selected" in o.attrs]
    assert len(marked) <= 1
    return (marked or options)[0].text


def controls(page):
    return [
        page.one("filter-search").attrs["value"],
        *(selected(page, f"filter-{n}") for n in ("role", "branch", "department", "status")),
    ]


CLEAN = ["", "Todos los roles", "Todas las sucursales", "Todos los departamentos", "Activas"]


def params(link):
    return parse_qs(urlsplit(link.attrs["href"]).query)


def links(page):
    return page.one("pagination").by_tag("a")


def assert_counts(page, shown, matching, total=5):
    assert page.one("list-count").text == f"Mostrando {shown} de {matching}"
    assert page.one("users-count").text == f"{total} usuarios"


# --- controles ---


def test_filter_strip(client, viewer, company):
    response = get_users(client, viewer)

    page = page_of(response)
    assert "users/_filtros.html" in [t.name for t in response.templates]
    form = page.one("filters")
    assert form.tag == "form"
    assert form.attrs == {
        "class": "directory__filters",
        "id": "user-filters",
        "data-ui": "filters",
        "role": "search",
        "method": "get",
        "action": "/usuarios/",
        "autocomplete": "off",
        "hx-get": "/usuarios/",
        "hx-trigger": (
            "input changed delay:300ms from:#filter-search, change from:#filter-role, "
            "change from:#filter-branch, change from:#filter-department, "
            "change from:#filter-status, submit"
        ),
    }
    named = [n for n in form.walk() if n.tag in ("input", "select")]
    assert [(n.attrs["id"], n.attrs["name"], n.attrs["data-ui"]) for n in named] == [
        ("filter-search", "q", "filter-search"),
        ("filter-role", "rol", "filter-role"),
        ("filter-branch", "sucursal", "filter-branch"),
        ("filter-department", "departamento", "filter-department"),
        ("filter-status", "estado", "filter-status"),
    ]
    search = page.one("filter-search")
    assert search.attrs["placeholder"] == "Buscar por usuario, nombre o correo…"
    assert search.attrs["maxlength"] == "100"
    labels = {n.attrs["for"]: n.spoken for n in form.by_tag("label")}
    assert labels == {
        "filter-search": "Buscar usuarios",
        "filter-role": "Rol",
        "filter-branch": "Sucursal",
        "filter-department": "Departamento",
        "filter-status": "Estado",
    }
    icons = [
        " ".join(n.children)
        for n in form.walk()
        if "directory__field-icon" in n.attrs.get("class", "")
    ]
    assert icons == ["search", "admin_panel_settings", "storefront", "domain", "how_to_reg"]
    options = {
        n: [o.text for o in page.one(f"filter-{n}").by_tag("option")]
        for n in ("role", "branch", "department", "status")
    }
    assert options == {
        "role": ["Todos los roles", "Empleado", "Jefe", "RH", "TI"],
        "branch": ["Todas las sucursales", "Matriz", "Monterrey"],
        "department": ["Todos los departamentos", "Recursos Humanos", "Sistemas"],
        "status": ["Activas", "Desactivadas"],
    }
    values = [o.attrs["value"] for o in page.one("filter-status").by_tag("option")]
    assert values == ["activas", "desactivadas"]
    assert controls(page) == CLEAN
    (noscript,) = form.by_tag("noscript")
    assert noscript.text == "Aplicar filtros"
    assert page.all("user-new") == []


def test_clear_filters_replaces_the_screen_and_keeps_the_size(client, viewer):
    page = page_of(get_users(client, viewer, "?q=nadie&mostrar=24"))

    button = page.one("filters-reset")
    assert button.text == "Limpiar filtros"
    assert button.attrs == {
        "type": "button",
        "class": "directory__reset",
        "id": "filters-reset",
        "data-ui": "filters-reset",
        "hx-get": "/usuarios/",
        "hx-target": "#user-directory",
        "hx-select": "#user-directory",
        "hx-select-oob": "unset",
        "hx-include": "[name='mostrar']",
    }
    cleared = page_of(get_users(client, viewer, "?mostrar=24", **HX))
    assert controls(cleared) == CLEAN
    assert selected(cleared, "page-size") == "24"


# --- búsqueda y filtros ---


@pytest.mark.parametrize("q", ["lopez", "LOPEZ", "lópez", " López "])
def test_search_by_username_name_and_email(client, viewer, company, q):
    client.force_login(viewer)
    page = page_of(client.get(reverse("users:directory"), {"q": q}, headers=HX))

    assert usernames(page) == ["ana", "beto", "proveedor"]
    assert page.one("filter-search").attrs["value"] == q.strip()
    assert_counts(page, 3, 3)


def test_search_words_match_name_and_last_name(client, viewer, company):
    page = page_of(get_users(client, viewer, "?q=Ana+López"))

    assert usernames(page) == ["ana"]


@pytest.mark.parametrize(
    ("parameter", "key", "expected"),
    [
        ("rol", "Jefe", ["ana", "beto"]),
        ("rol", "TI", ["zzti"]),
        # Todas tienen el rol base: el filtro trae a quien no tiene ningún otro.
        ("rol", "Empleado", ["carla", "proveedor"]),
        ("sucursal", "monterrey", ["ana", "carla"]),
        ("departamento", "rh", ["beto", "carla"]),
        ("estado", "desactivadas", ["dora.lopez"]),
    ],
)
def test_each_filter_alone(client, viewer, company, parameter, key, expected):
    if parameter == "rol":
        value = role(key)
    else:
        value = company[key].pk if key in company else key

    page = page_of(get_users(client, viewer, f"?{parameter}={value}"))

    assert usernames(page) == expected
    assert_counts(page, len(expected), len(expected))


def test_branch_and_role_are_combined_and_drawn_again(client, viewer, company):
    query = f"?sucursal={company['monterrey'].pk}&rol={role('Jefe')}"

    page = page_of(get_users(client, viewer, query))

    assert usernames(page) == ["ana"]
    assert_counts(page, 1, 1)
    assert controls(page) == ["", "Jefe", "Monterrey", "Todos los departamentos", "Activas"]


def test_all_filters_together(client, viewer, company):
    query = (
        f"?q=dora&rol={role('Jefe')}&sucursal={company['monterrey'].pk}"
        f"&departamento={company['rh'].pk}&estado=desactivadas"
    )

    page = page_of(get_users(client, viewer, query))

    assert usernames(page) == ["dora.lopez"]
    assert_counts(page, 1, 1)
    assert controls(page) == ["dora", "Jefe", "Monterrey", "Recursos Humanos", "Desactivadas"]


def test_account_without_employee_only_with_all_places(client, viewer, company):
    everywhere = page_of(get_users(client, viewer, "?q=pedro&sucursal=&departamento="))
    somewhere = [
        page_of(get_users(client, viewer, f"?q=pedro&sucursal={company['matriz'].pk}")),
        page_of(get_users(client, viewer, f"?q=pedro&departamento={company['rh'].pk}")),
    ]

    assert usernames(everywhere) == ["proveedor"]
    assert [usernames(page) for page in somewhere] == [[], []]


def test_deactivated_keep_the_title_and_are_labelled(client, viewer, company):
    account("apagada", "Empleado", is_active=False)

    page = page_of(get_users(client, viewer, "?estado=desactivadas"))

    assert usernames(page) == ["apagada", "dora.lopez"]
    assert page.one("list-title").text == "Usuarios en sistema"
    assert [c.one("card-status").text for c in page.all("user-card")] == ["Desactivada"] * 2
    assert card_of(page, "dora.lopez").one("card-employee").text == "Dora Prueba (dado de baja)"
    assert_counts(page, 2, 2)


def test_active_accounts_are_not_labelled(client, viewer, company):
    page = page_of(get_users(client, viewer, "?estado=activas"))

    assert usernames(page) == ACTIVE
    assert page.all("card-status") == []


def test_no_results(client, viewer, company):
    page = page_of(get_users(client, viewer, "?q=nadie&mostrar=24"))

    assert page.one("list-empty").text == EMPTY
    assert page.one("list-title").text == "Usuarios en sistema"
    assert page.all("pagination") == []
    (hidden,) = [n for n in page.walk() if n.attrs.get("name") == "mostrar"]
    assert (hidden.attrs["value"], hidden.attrs["form"]) == ("24", "user-filters")
    assert_counts(page, 0, 0)


# --- valores inválidos ---


@pytest.mark.parametrize("parameter", ["rol", "sucursal", "departamento"])
@pytest.mark.parametrize("value", ["999999", "abc", "-1", "99999999999999999999", "%00"])
def test_unknown_id_is_ignored_alone(client, viewer, company, parameter, value):
    page = page_of(get_users(client, viewer, f"?q=lopez&{parameter}={value}&mostrar=6"))

    assert usernames(page) == ["ana", "beto", "proveedor"]
    assert controls(page) == ["lopez", *CLEAN[1:]]
    assert selected(page, "page-size") == "6"
    for link in links(page):
        assert parameter not in params(link)
        assert params(link)["q"] == ["lopez"]


@pytest.mark.parametrize("q", ["a" * 101, "Ana%00"])
def test_too_long_or_null_search_is_ignored_alone(client, viewer, company, q):
    page = page_of(get_users(client, viewer, f"?q={q}&rol={role('Jefe')}"))

    assert usernames(page) == ["ana", "beto"]
    assert controls(page) == ["", "Jefe", *CLEAN[2:]]
    for link in links(page):
        assert "q" not in params(link)


def test_search_of_100_characters_is_used(client, viewer, company):
    page = page_of(get_users(client, viewer, f"?q={'a' * 100}"))

    assert usernames(page) == []
    assert page.one("filter-search").attrs["value"] == "a" * 100


@pytest.mark.parametrize("value", ["", "activas", "todas", "DESACTIVADAS", "bajas", "%00"])
def test_status_other_than_deactivated_is_active_and_not_kept(client, viewer, company, value):
    page = page_of(get_users(client, viewer, f"?estado={value}&q=lopez"))

    assert usernames(page) == ["ana", "beto", "proveedor"]
    assert selected(page, "filter-status") == "Activas"
    for link in links(page):
        assert "estado" not in params(link)


def test_unknown_size_keeps_the_filters(client, viewer, company):
    page = page_of(get_users(client, viewer, f"?rol={role('Jefe')}&mostrar=500"))

    assert usernames(page) == ["ana", "beto"]
    assert selected(page, "page-size") == "12"
    assert all(params(a)["mostrar"] == ["12"] for a in links(page))


# --- paginación, recarga y parcial ---


@pytest.mark.parametrize("headers", [{}, HX])
def test_page_two_keeps_search_filters_and_size(client, viewer, headers):
    branch = Branch.objects.create(name="Matriz")
    department = Department.objects.create(name="Sistemas")
    many(14, "Jefe", branch=branch, department=department)
    type(viewer).objects.exclude(pk=viewer.pk).update(is_active=False)
    query = (
        f"?q=Prueba&rol={role('Jefe')}&sucursal={branch.pk}&departamento={department.pk}"
        "&estado=desactivadas&mostrar=6"
    )

    page = page_of(get_users(client, viewer, f"{query}&pagina=2&sobra=1", **headers))

    assert usernames(page) == [f"u{i:02}" for i in range(7, 13)]
    assert page.one("list-count").text == "Mostrando 6 de 14"
    assert page.one("users-count").text == "1 usuario"
    assert controls(page) == ["Prueba", "Jefe", "Matriz", "Sistemas", "Desactivadas"]
    assert selected(page, "page-size") == "6"
    kept = {
        "q": ["Prueba"],
        "rol": [str(role("Jefe"))],
        "sucursal": [str(branch.pk)],
        "departamento": [str(department.pk)],
        "estado": ["desactivadas"],
        "mostrar": ["6"],
    }
    # Anterior, 1, 2, 3 y Siguiente.
    assert [params(a) for a in links(page)] == [kept | {"pagina": [n]} for n in "11233"]
    for link in links(page):
        assert link.attrs["href"].startswith("/usuarios/?")
        assert link.attrs["hx-get"] == link.attrs["href"]


def test_search_text_is_escaped_in_the_field_and_the_links(client, viewer):
    q = """<b>"'&%"""
    for index in range(1, 8):
        account(f"u{index}", "Empleado", first_name=q)
    client.force_login(viewer)

    response = client.get(reverse("users:directory"), {"q": q, "mostrar": "6"})

    page = page_of(response)
    assert "<b>" not in response.content.decode()
    assert page.one("filter-search").attrs["value"] == q
    assert len(usernames(page)) == 6
    for link in links(page):
        assert params(link)["q"] == [q]


@pytest.mark.parametrize("name", ["RH", "Jefe", "Empleado"])
def test_filters_do_not_open_the_screen_without_users_view(client, company, name):
    response = get_users(client, account("lector", name), "?q=ana&estado=desactivadas", **HX)

    assert response.status_code == 403
    content = response.content.decode()
    for data in ("user-card", "dora.lopez", "e0001@empresa.test", "Monterrey"):
        assert data not in content, data


def test_queries_with_every_filter_do_not_grow_with_the_cards(client, viewer):
    branch = Branch.objects.create(name="Matriz")
    department = Department.objects.create(name="Sistemas")
    many(48, "Jefe", branch=branch, department=department)
    type(viewer).objects.exclude(pk=viewer.pk).update(is_active=False)
    query = (
        f"?q=Prueba&rol={role('Jefe')}&sucursal={branch.pk}&departamento={department.pk}"
        "&estado=desactivadas"
    )
    client.force_login(viewer)
    counts = []
    for size in (6, 48):
        with CaptureQueriesContext(connection) as queries:
            response = client.get(reverse("users:directory") + f"{query}&mostrar={size}")
        assert len(page_of(response).all("user-card")) == size
        counts.append(len(queries))

    assert counts[0] == counts[1] <= 14, counts
