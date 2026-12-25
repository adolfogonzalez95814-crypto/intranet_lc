"""Búsqueda, filtros y paginación del directorio (spec 005, US1; FR-004 a FR-009)."""

from urllib.parse import parse_qs, urlsplit

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.employees.tests.helpers import (
    account,
    card_names,
    employee,
    get_directory,
    page_of,
    refreshers,
)
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db

EMPTY = "No se encontraron empleados con esos filtros."


@pytest.fixture
def reader():
    return account("lector", "Empleado")


@pytest.fixture
def company():
    """Dos sucursales, dos departamentos y una persona sin ninguno."""
    matriz = Branch.objects.create(name="Matriz")
    monterrey = Branch.objects.create(name="Monterrey", is_active=False)
    rh = Department.objects.create(name="Recursos Humanos")
    sistemas = Department.objects.create(name="Sistemas")
    employee("0001", first_name="Ana", last_name="López", branch=matriz, department=sistemas)
    employee("0002", first_name="Beto", position="Auxiliar Lopez", branch=monterrey, department=rh)
    employee("0003", first_name="Carla", email="clopez@empresa.test", branch=monterrey)
    employee("0004", first_name="Dora", department=rh)
    employee("0005", first_name="Elena", branch=monterrey, department=rh)
    return {"matriz": matriz, "monterrey": monterrey, "rh": rh, "sistemas": sistemas}


def many(total, **extra):
    for index in range(1, total + 1):
        employee(f"{index:04}", first_name=f"Persona{index:02}", **extra)


def names(first, last):
    return [f"Persona{i:02} Prueba" for i in range(first, last + 1)]


def selected(page, ui):
    """La opción que muestra el navegador: la marcada o, sin ninguna, la primera."""
    options = page.one(ui).by_tag("option")
    marked = [o for o in options if "selected" in o.attrs]
    assert len(marked) <= 1
    return (marked or options)[0].text


def pagination_links(page):
    return page.one("pagination").by_tag("a")


def params(link):
    return parse_qs(urlsplit(link.attrs["href"]).query)


def assert_counts(page, shown, matching, total):
    assert page.one("list-count").text == f"Mostrando {shown} de {matching}"
    assert page.one("directory-count").text == f"{total} empleados"


# --- búsqueda y filtros ---


@pytest.mark.parametrize("q", ["lopez", "LOPEZ", "lópez", "  López  "])
def test_search_by_name_position_and_email(client, reader, company, q):
    page = page_of(get_directory(client, reader, f"?q={q}"))

    assert card_names(page) == ["Ana López", "Beto Prueba", "Carla Prueba"]
    assert page.one("filter-search").attrs["value"] == q.strip()
    assert_counts(page, 3, 3, 5)


def test_search_words_match_name_and_last_name(client, reader, company):
    page = page_of(get_directory(client, reader, "?q=Ana+López"))

    assert card_names(page) == ["Ana López"]


def test_branch_and_department_are_combined(client, reader, company):
    query = f"?sucursal={company['monterrey'].pk}&departamento={company['rh'].pk}"

    page = page_of(get_directory(client, reader, query))

    assert card_names(page) == ["Beto Prueba", "Elena Prueba"]
    assert selected(page, "filter-branch") == "Monterrey"  # inactiva, pero sigue en el filtro
    assert selected(page, "filter-department") == "Recursos Humanos"
    assert_counts(page, 2, 2, 5)


def test_all_branches_and_departments_include_who_has_none(client, reader, company):
    page = page_of(get_directory(client, reader, "?sucursal=&departamento="))

    assert len(card_names(page)) == 5
    assert selected(page, "filter-branch") == "Todas las sucursales"
    assert selected(page, "filter-department") == "Todos los departamentos"
    options = [o.text for o in page.one("filter-branch").by_tag("option")]
    assert options == ["Todas las sucursales", "Matriz", "Monterrey"]
    options = [o.text for o in page.one("filter-department").by_tag("option")]
    assert options == ["Todos los departamentos", "Recursos Humanos", "Sistemas"]


@pytest.mark.parametrize("parameter", ["sucursal", "departamento"])
@pytest.mark.parametrize("value", ["999999", "abc", "-1", "99999999999999999999", "%00"])
def test_unknown_branch_or_department_is_ignored(client, reader, company, parameter, value):
    page = page_of(get_directory(client, reader, f"?{parameter}={value}"))

    assert len(card_names(page)) == 5
    assert selected(page, "filter-branch") == "Todas las sucursales"
    assert selected(page, "filter-department") == "Todos los departamentos"
    for link in pagination_links(page):
        assert parameter not in params(link)


def test_an_invalid_value_does_not_drop_the_valid_ones(client, reader, company):
    query = f"?q=lopez&sucursal={company['monterrey'].pk}&departamento=abc&mostrar=500"

    page = page_of(get_directory(client, reader, query))

    assert card_names(page) == ["Beto Prueba", "Carla Prueba"]
    assert selected(page, "filter-branch") == "Monterrey"
    assert selected(page, "page-size") == "12"


@pytest.mark.parametrize("q", ["a" * 101, "Ana%00"])
def test_too_long_or_null_search_counts_as_empty(client, reader, company, q):
    page = page_of(get_directory(client, reader, f"?q={q}"))

    assert len(card_names(page)) == 5
    assert page.one("filter-search").attrs["value"] == ""


def test_search_of_100_characters_is_used(client, reader, company):
    page = page_of(get_directory(client, reader, f"?q={'a' * 100}"))

    assert card_names(page) == []
    assert page.one("filter-search").attrs["value"] == "a" * 100


def test_search_text_is_redrawn_safely_in_the_field_and_the_links(client, reader):
    q = """<b> & 100% "Peña" 'x'"""
    many(13, position=q)

    client.force_login(reader)
    response = client.get(reverse("employees:directory"), {"q": q, "mostrar": "6"})
    page = page_of(response)

    assert "<b>" not in response.content.decode()
    assert page.one("filter-search").attrs["value"] == q
    assert len(card_names(page)) == 6
    for link in pagination_links(page):
        assert params(link)["q"] == [q]
        assert link.attrs["hx-get"] == link.attrs["href"]


# --- filtro de estado (US5) ---


def two_states():
    employee("0001", first_name="Activa")
    employee("0002", first_name="Baja", is_active=False)


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_status_filter_starts_in_active(client, role):
    two_states()

    page = page_of(get_directory(client, account("gestor", role)))

    control = page.one("filter-status")
    assert control.attrs["name"] == "estado"
    assert [(o.attrs["value"], o.text) for o in control.by_tag("option")] == [
        ("activos", "Activos"),
        ("bajas", "Dados de baja"),
    ]
    assert selected(page, "filter-status") == "Activos"
    labels = {n.attrs["for"]: n.spoken for n in page.one("filters").by_tag("label")}
    assert labels["filter-status"] == "Estado"
    assert "change from:#filter-status" in page.one("filters").attrs["hx-trigger"]
    assert card_names(page) == ["Activa Prueba"]
    assert page.one("list-title").text == "Colaboradores Activos"
    for link in pagination_links(page):
        assert "estado" not in params(link)


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_deactivated_have_their_title_and_do_not_count_in_the_total(client, role):
    two_states()

    page = page_of(get_directory(client, account("gestor", role), "?estado=bajas"))

    assert card_names(page) == ["Baja Prueba"]
    assert selected(page, "filter-status") == "Dados de baja"
    assert page.one("list-title").text == "Colaboradores Dados de Baja"
    assert page.one("list-count").text == "Mostrando 1 de 1"
    assert page.one("directory-count").text == "1 empleado"
    for link in pagination_links(page):
        assert params(link)["estado"] == ["bajas"]


def test_search_and_filters_work_among_the_deactivated(client):
    branch = Branch.objects.create(name="Matriz")
    department = Department.objects.create(name="Sistemas")
    place = {"branch": branch, "department": department}
    employee("0001", first_name="Ana", last_name="López", is_active=False, **place)
    employee("0002", first_name="Beto", last_name="López", is_active=False)
    employee("0003", first_name="Carla", is_active=False, **place)
    employee("0004", first_name="Activa", last_name="López", **place)
    query = f"?estado=bajas&q=lopez&sucursal={branch.pk}&departamento={department.pk}"

    page = page_of(get_directory(client, account("gestor", "RH"), query))

    assert card_names(page) == ["Ana López"]
    assert page.one("list-count").text == "Mostrando 1 de 1"
    assert page.one("directory-count").text == "1 empleado"


def test_page_links_and_refresh_keep_the_status(client):
    for index in range(1, 9):
        employee(f"{index:04}", first_name=f"Persona{index:02}", is_active=False)

    page = page_of(
        get_directory(client, account("gestor", "RH"), "?estado=bajas&mostrar=6&pagina=2")
    )

    assert card_names(page) == names(7, 8)
    for link in pagination_links(page):
        assert params(link)["estado"] == ["bajas"]
    (refresher,) = refreshers(page)
    assert parse_qs(urlsplit(refresher.attrs["hx-get"]).query) == {
        "estado": ["bajas"],
        "mostrar": ["6"],
        "pagina": ["2"],
    }


def test_no_deactivated_shows_the_empty_message(client):
    employee("0001")

    page = page_of(get_directory(client, account("gestor", "RH"), "?estado=bajas"))

    assert page.one("list-empty").text == EMPTY
    assert page.one("list-title").text == "Colaboradores Dados de Baja"
    assert page.all("pagination") == []


@pytest.mark.parametrize("value", ["", "todos", "BAJAS", "%00"])
def test_invalid_status_is_dropped_alone(client, value):
    two_states()
    employee("0003", first_name="Otra")

    page = page_of(
        get_directory(client, account("gestor", "RH"), f"?estado={value}&q=Activa&mostrar=6")
    )

    assert card_names(page) == ["Activa Prueba"]
    assert selected(page, "filter-status") == "Activos"
    assert selected(page, "page-size") == "6"
    for link in pagination_links(page):
        assert "estado" not in params(link)
        assert params(link)["q"] == ["Activa"]


@pytest.mark.parametrize("role", ["Empleado", "Jefe"])
def test_forged_status_is_ignored_without_manage(client, role):
    two_states()

    page = page_of(get_directory(client, account("lector", role), "?estado=bajas&q=Prueba"))

    assert card_names(page) == ["Activa Prueba"]
    assert page.all("filter-status") == []
    assert "Dados de baja" not in page.spoken
    assert "filter-status" not in page.one("filters").attrs["hx-trigger"]
    assert page.one("list-title").text == "Colaboradores Activos"
    for link in pagination_links(page):
        assert "estado" not in params(link)


def test_searching_an_inactive_employee_by_name_finds_nothing(client, reader):
    employee("0001", first_name="Baja", is_active=False)

    page = page_of(get_directory(client, reader, "?q=Baja&estado=bajas"))

    assert card_names(page) == []
    assert page.one("list-empty").text == EMPTY


# --- paginación ---


def test_page_two_keeps_search_filters_and_size(client, reader):
    branch = Branch.objects.create(name="Matriz")
    department = Department.objects.create(name="Sistemas")
    many(14, branch=branch, department=department)
    employee("0099", first_name="Zoe", last_name="Otra")
    query = f"?q=Prueba&sucursal={branch.pk}&departamento={department.pk}&mostrar=6"

    page = page_of(get_directory(client, reader, f"{query}&pagina=2&sobra=1"))

    assert card_names(page) == names(7, 12)
    assert_counts(page, 6, 14, 15)
    assert page.one("filter-search").attrs["value"] == "Prueba"
    assert selected(page, "filter-branch") == "Matriz"
    assert selected(page, "filter-department") == "Sistemas"
    assert selected(page, "page-size") == "6"
    kept = {
        "q": ["Prueba"],
        "sucursal": [str(branch.pk)],
        "departamento": [str(department.pk)],
        "mostrar": ["6"],
    }
    links = pagination_links(page)
    # Anterior, 1, 2, 3 y Siguiente.
    assert [params(a) for a in links] == [kept | {"pagina": [n]} for n in "11233"]
    for link in links:
        assert link.attrs["href"].startswith("/empleados/?")
        assert link.attrs["hx-get"] == link.attrs["href"]


@pytest.mark.parametrize("size", [6, 12, 24, 48])
def test_page_size_options(client, reader, size):
    many(50)

    page = page_of(get_directory(client, reader, f"?mostrar={size}"))

    assert card_names(page) == names(1, size)
    assert selected(page, "page-size") == str(size)
    assert [o.text for o in page.one("page-size").by_tag("option")] == ["6", "12", "24", "48"]


@pytest.mark.parametrize("value", ["500", "0", "-6", "abc", ""])
def test_invalid_page_size_is_twelve(client, reader, value):
    many(13)

    page = page_of(get_directory(client, reader, f"?mostrar={value}"))

    assert card_names(page) == names(1, 12)
    assert selected(page, "page-size") == "12"
    assert all(params(a)["mostrar"] == ["12"] for a in pagination_links(page))


@pytest.mark.parametrize(
    ("value", "current", "shown"),
    [("abc", "1", (1, 6)), ("999", "3", (13, 14)), ("-1", "3", (13, 14)), ("0", "3", (13, 14))],
)
def test_invalid_page_number(client, reader, value, current, shown):
    many(14)

    page = page_of(get_directory(client, reader, f"?mostrar=6&pagina={value}"))

    assert card_names(page) == names(*shown)
    (item,) = [n for n in page.all("page-item") if n.attrs.get("aria-current") == "page"]
    assert item.text == current


def test_numbered_pages_with_skipped_ranges(client, reader):
    many(60)

    nav = page_of(get_directory(client, reader, "?mostrar=6&pagina=5")).one("pagination")

    assert nav.tag == "nav"
    assert nav.attrs["aria-label"] == "Paginación"
    assert [n.text for n in nav.all("page-item")] == ["1", "4", "5", "6", "10"]
    assert nav.text.count("…") == 2
    assert [a.text for a in nav.by_tag("a")] == ["Anterior", "1", "4", "5", "6", "10", "Siguiente"]


@pytest.mark.parametrize(
    ("number", "disabled", "enabled"),
    [(1, "Anterior", "Siguiente"), (3, "Siguiente", "Anterior")],
)
def test_previous_and_next_are_disabled_at_the_ends(client, reader, number, disabled, enabled):
    many(14)

    nav = page_of(get_directory(client, reader, f"?mostrar=6&pagina={number}")).one("pagination")

    (off,) = [n for n in nav.walk() if n.attrs.get("aria-disabled") == "true"]
    assert off.tag == "span"
    assert off.text == disabled
    links = [a.text for a in nav.by_tag("a")]
    assert enabled in links
    assert disabled not in links


def test_single_page_keeps_the_pagination_with_the_size_selector(client, reader):
    many(2)

    nav = page_of(get_directory(client, reader)).one("pagination")

    assert [n.text for n in nav.all("page-item")] == ["1"]
    assert [a.text for a in nav.by_tag("a")] == ["1"]
    assert len(nav.all("page-size")) == 1


def test_empty_list_has_no_pagination_but_keeps_the_size(client, reader):
    many(2)

    page = page_of(get_directory(client, reader, "?q=nadie&mostrar=24"))

    assert page.one("list-empty").text == EMPTY
    assert page.all("pagination") == []
    assert page.all("page-size") == []
    (hidden,) = [n for n in page.walk() if n.attrs.get("name") == "mostrar"]
    assert hidden.attrs["type"] == "hidden"
    assert hidden.attrs["value"] == "24"
    assert hidden.attrs["form"] == "directory-filters"
    assert_counts(page, 0, 0, 2)


# --- controles y HTMX ---


def test_filter_controls(client, reader):
    page = page_of(get_directory(client, reader))

    form = page.one("filters")
    assert form.tag == "form"
    assert form.attrs["id"] == "directory-filters"
    assert form.attrs["method"] == "get"
    assert form.attrs["action"] == "/empleados/"
    assert form.attrs["role"] == "search"
    search = form.one("filter-search")
    expected = {
        "type": "search",
        "id": "filter-search",
        "name": "q",
        "placeholder": "Buscar por nombre, puesto o correo…",
        "maxlength": "100",
        "autocomplete": "off",
    }
    assert expected.items() <= search.attrs.items()
    assert form.one("filter-branch").attrs["name"] == "sucursal"
    assert form.one("filter-department").attrs["name"] == "departamento"
    labels = {n.attrs["for"]: n.spoken for n in form.by_tag("label")}
    assert labels == {
        "filter-search": "Buscar empleados",
        "filter-branch": "Sucursal",
        "filter-department": "Departamento",
    }
    icons = [
        " ".join(n.children)
        for n in form.walk()
        if "material-symbols-outlined" in n.attrs.get("class", "")
    ]
    assert icons == [
        "search",
        "storefront",
        "expand_more",
        "domain",
        "expand_more",
        "filter_alt_off",
    ]
    reset = form.one("filters-reset")
    assert reset.tag == "button"
    assert reset.attrs["type"] == "button"
    assert reset.attrs["id"] == "filters-reset"
    assert reset.text == "Limpiar filtros"


def hx(node):
    return {key: value for key, value in node.attrs.items() if key.startswith("hx-")}


def test_htmx_attributes(client, reader):
    many(14)

    page = page_of(get_directory(client, reader, "?mostrar=6"))

    (root,) = [n for n in page.walk() if n.attrs.get("id") == "directory"]
    assert hx(root) == {
        "hx-target": "#employee-list",
        "hx-select": "#employee-list",
        "hx-swap": "outerHTML",
        "hx-select-oob": "#directory-count",
        "hx-push-url": "true",
        "hx-sync": "this:replace",
    }
    assert hx(page.one("filters")) == {
        "hx-get": "/empleados/",
        "hx-trigger": (
            "input changed delay:300ms from:#filter-search, change from:#filter-branch, "
            "change from:#filter-department, submit"
        ),
    }
    for ui in ("filter-search", "filter-branch", "filter-department"):
        assert hx(page.one(ui)) == {}
    assert hx(page.one("filters-reset")) == {
        "hx-get": "/empleados/",
        "hx-target": "#directory",
        "hx-select": "#directory",
        "hx-select-oob": "unset",
        "hx-include": "[name='mostrar']",
    }
    size = page.one("page-size")
    assert hx(size) == {
        "hx-get": "/empleados/",
        "hx-trigger": "change",
        "hx-include": "#directory-filters",
    }
    assert size.attrs["form"] == "directory-filters"
    assert size.attrs["name"] == "mostrar"
    assert size.attrs["id"] == "page-size"
    for link in pagination_links(page):
        assert hx(link) == {"hx-get": link.attrs["href"]}


def test_htmx_partial_has_filters_counter_and_list(client, reader):
    many(2)

    response = get_directory(client, reader, "?q=Persona01", **{"HX-Request": "true"})

    page = page_of(response)
    assert "<html" not in response.content.decode()
    assert page.one("filter-search").attrs["value"] == "Persona01"
    assert_counts(page, 1, 1, 2)
    assert card_names(page) == names(1, 1)


@pytest.mark.parametrize("headers", [{}, {"HX-Request": "true"}])
def test_queries_do_not_grow_with_the_cards(client, headers):
    branches = [Branch.objects.create(name=f"Sucursal {i}") for i in range(3)]
    departments = [Department.objects.create(name=f"Depto {i}") for i in range(3)]
    for index in range(48):
        employee(
            f"{index:04}",
            first_name=f"Persona{index:02}",
            branch=branches[index % 3],
            department=departments[index % 3],
        )
        employee(
            f"1{index:03}",
            first_name=f"Persona{index:02}",
            branch=branches[index % 3],
            department=departments[index % 3],
            is_active=False,
        )
    user = account("gestor", "RH")
    client.force_login(user)
    filtered = f"&q=Persona&sucursal={branches[0].pk}&departamento={departments[0].pk}"

    counts = {}
    for query, cards in (
        ("?mostrar=6", 6),
        ("?mostrar=48", 48),
        (f"?mostrar=48{filtered}", 16),
        ("?mostrar=48&estado=bajas", 48),
        (f"?mostrar=48&estado=bajas{filtered}", 16),
    ):
        with CaptureQueriesContext(connection) as captured:
            response = client.get(reverse("employees:directory") + query, headers=headers)
        assert len(page_of(response).all("card-record")) == cards
        counts[query] = len(captured)

    six, all_cards, with_filters, deactivated, deactivated_with_filters = counts.values()
    assert six == all_cards == deactivated
    assert max(six, with_filters, deactivated_with_filters) <= 10, counts


def test_page_links_have_the_same_id_on_every_page(client, reader):
    """htmx devuelve el foco al elemento con el mismo `id`: sin él, el teclado vuelve al inicio."""
    many(20)

    pages = [page_of(get_directory(client, reader, f"?mostrar=6&pagina={n}")) for n in (2, 3)]

    expected = ["page-previous", "page-1", "page-2", "page-3", "page-4", "page-next"]
    for page in pages:
        assert [a.attrs.get("id") for a in pagination_links(page)] == expected


def test_changing_page_goes_back_to_the_start_of_the_list(client, reader):
    """Solo al cambiar de página: buscar, filtrar o elegir "Mostrar" no mueven la pantalla."""
    many(14)

    page = page_of(get_directory(client, reader, "?mostrar=6"))

    (pages,) = [
        n for n in page.walk() if n.attrs.get("hx-swap") == "outerHTML show:#employee-list:top"
    ]
    assert pages.by_tag("a") == pagination_links(page)
    assert pages.all("page-size") == []
    assert [n.attrs["id"] for n in page.walk() if n.attrs.get("hx-swap") == "outerHTML"] == [
        "directory"
    ]
