"""Pantalla del directorio y su entrada en el menú (spec 005, US1)."""

from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.tests.users_helpers import counted, tabs
from apps.authz.models import Role, RolePermission
from apps.employees.tests.helpers import (
    PASSWORD,
    account,
    card_names,
    employee,
    get_directory,
    page_of,
)
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db

ROLES = ["Empleado", "Jefe", "RH", "TI"]
TODAY = date(2026, 3, 5)


@pytest.fixture(autouse=True)
def frozen_today(monkeypatch):
    monkeypatch.setattr(timezone, "localdate", lambda *args, **kwargs: TODAY)


def menu_entry(page):
    return [n for n in page.one("nav").all("nav-item") if n.text == "Empleados/Usuarios"]


def test_address_of_the_directory():
    assert reverse("employees:directory") == "/empleados/"


@pytest.mark.parametrize("role", ROLES)
def test_screen_and_menu_for_each_role(client, role):
    employee("0001")

    response = get_directory(client, account("lector", role))

    page = page_of(response)
    names = [t.name for t in response.templates]
    for name in ("directorio", "_directorio", "_lista", "_tarjeta"):
        assert f"employees/{name}.html" in names
    assert "base.html" in names
    (title,) = page.by_tag("title")
    assert title.text == "Directorio de Empleados · Intranet LC"

    tabs = page.one("directory-tabs")
    tab = tabs.one("directory-tab")
    assert tab.tag == "h1"
    assert tab.text == "Directorio de Empleados 1 empleado"
    assert [n.attrs.get("aria-hidden") for n in tab.walk() if n.tag == "span"][0] == "true"
    assert tab.one("directory-count").attrs["id"] == "directory-count"
    assert page.one("list-title").text == "Colaboradores Activos"
    assert page.one("list-count").text == "Mostrando 1 de 1"
    assert page.one("list-order").text == "Ordenar por: Nombre (A-Z)"
    assert len(page.one("employee-grid").all("employee-card")) == 1
    assert page.all("list-empty") == []

    (entry,) = menu_entry(page)
    assert entry.tag == "a"
    assert entry.attrs["href"] == "/empleados/"
    assert entry.attrs["aria-current"] == "page"
    assert "badge" in [" ".join(n.children) for n in entry.by_tag("span")]
    home, second = page.one("nav").all("nav-item")
    assert home.text == "Home"
    assert "aria-current" not in home.attrs
    assert second is entry

    # El alta, la edición y la baja, solo para quien gestiona.
    manages = role in ("RH", "TI")
    for ui in ("employee-new", "card-menu", "card-edit", "card-deactivate", "filter-status"):
        assert len(page.all(ui)) == manages, ui
    text = page.text
    for action in ("Nuevo Empleado", "Editar", "Dar de baja"):
        assert (action in text) == manages, action
    assert "Cuentas de Usuarios de Sistema" not in text


def record_link(page):
    """A dónde lleva "Ver expediente": la dirección y los filtros con los que se volverá."""
    link = page.all("card-record")[0]
    assert (link.tag, link.text) == ("a", "Ver expediente")
    address = urlsplit(link.attrs["href"])
    (back,) = parse_qs(address.query)["volver"]
    return address.path, {name: values for name, values in parse_qs(back).items()}


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_record_link_is_offered_to_who_can_see_documents(client, role):
    person = employee("0001")

    page = page_of(get_directory(client, account("lector", role)))

    path, back = record_link(page)
    assert path == f"/expedientes/{person.pk}/"
    assert back == {"mostrar": ["12"], "pagina": ["1"]}
    assert "Disponible próximamente" not in page.spoken


def test_record_link_carries_the_filters_and_the_page_in_view(client):
    department = Department.objects.create(name="Sistemas")
    for number in range(8):
        employee(f"1{number}", first_name=f"Persona{number}", department=department)
    user = account("gestor", "RH")
    query = f"?q=Persona&departamento={department.pk}&mostrar=6&pagina=99&sucursal=abc&x=1"

    _, back = record_link(page_of(get_directory(client, user, query)))

    # Solo lo que de verdad se aplicó, con la página que se ve.
    assert back == {
        "q": ["Persona"],
        "departamento": [str(department.pk)],
        "mostrar": ["6"],
        "pagina": ["2"],
    }


@pytest.mark.parametrize("role", ["Empleado", "Jefe"])
def test_record_button_is_absent_without_documents_permission(client, role):
    employee("0001")

    page = page_of(get_directory(client, account("lector", role)))

    assert page.all("card-record") == []
    assert "Ver expediente" not in page.text
    assert "Disponible próximamente" not in page.spoken


def test_everybody_sees_the_whole_company_twelve_per_page_ordered_by_name(client):
    departments = [Department.objects.create(name=n) for n in ("Finanzas", "Sistemas")]
    branches = [Branch.objects.create(name=n) for n in ("Matriz", "Monterrey")]
    reader = account("lector", "Empleado")
    employee(
        "0000",
        first_name="Zoe",
        user=reader,
        department=departments[0],
        branch=branches[0],
    )
    # Se crean al revés para que el orden no salga del orden de alta.
    for index in range(13, 0, -1):
        employee(
            f"{index:04}",
            first_name=f"Persona{index:02}",
            department=departments[index % 2],
            branch=branches[index % 2],
        )
    expected = [f"Persona{i:02} Prueba" for i in range(1, 14)] + ["Zoe Prueba"]

    first = page_of(get_directory(client, reader))
    second = page_of(get_directory(client, reader, "?pagina=2"))
    beyond = page_of(get_directory(client, reader, "?pagina=999"))

    assert card_names(first) == expected[:12]
    assert card_names(second) == expected[12:]
    assert card_names(beyond) == expected[12:]
    assert first.one("list-count").text == "Mostrando 12 de 14"
    assert second.one("list-count").text == "Mostrando 2 de 14"
    for page in (first, second):
        assert page.one("directory-count").text == "14 empleados"


def test_card_shows_exactly_the_data_of_the_employee(client):
    employee(
        "0001",
        first_name="Ana",
        last_name="López",
        position="Analista",
        email="ana.lopez@empresa.test",
        phone="555 123 4567",
        birth_date=date(1990, 3, 5),
        department=Department.objects.create(name="Sistemas"),
        branch=Branch.objects.create(name="Matriz"),
    )

    card = page_of(get_directory(client, account("lector", "Empleado"))).one("employee-card")

    assert card.tag == "li"
    avatar = card.one("card-avatar")
    assert [" ".join(n.children) for n in avatar.by_tag("span")] == ["person"]
    assert avatar.by_tag("span")[0].attrs["aria-hidden"] == "true"
    assert card.one("card-name").tag == "h3"
    assert card.one("card-name").text == "Ana López"
    assert card.one("card-position").text == "Analista"

    lines = [n for n in card.one("card-data").walk() if n.attrs.get("data-ui") != "card-data"]
    lines = [n for n in lines if n.attrs.get("data-ui")]
    expected = [
        ("card-birth", "cake", "Fecha de nacimiento:", "05 marzo 1990 (36 años)"),
        ("card-email", "mail", "Correo:", "ana.lopez@empresa.test"),
        ("card-phone", "call", "Teléfono:", "555 123 4567"),
        ("card-department", "corporate_fare", "Departamento:", "Sistemas"),
        ("card-branch", "location_on", "Sucursal:", "Matriz"),
    ]
    assert [n.attrs["data-ui"] for n in lines] == [ui for ui, *_ in expected]
    for line, (_, icon, label, value) in zip(lines, expected, strict=True):
        (symbol,) = [
            n for n in line.walk() if "material-symbols-outlined" in n.attrs.get("class", "")
        ]
        assert symbol.children == [icon]
        assert symbol.attrs["aria-hidden"] == "true"
        assert line.text == value
        assert line.spoken == f"{label} {value}"

    (mail,) = card.one("card-email").by_tag("a")
    assert mail.attrs["href"] == "mailto:ana.lopez@empresa.test"
    assert card.one("card-number").text == "ID: E-0001"
    # Lo que el CSS recorte se lee completo al pasar el puntero.
    titles = {n.attrs["title"] for n in card.walk() if "title" in n.attrs}
    assert titles >= {"Ana López", "Analista", "ana.lopez@empresa.test", "Sistemas", "Matriz"}


@pytest.mark.parametrize(("today", "years"), [(date(2026, 3, 4), 35), (date(2026, 3, 5), 36)])
def test_age_changes_on_the_birthday(client, monkeypatch, today, years):
    monkeypatch.setattr(timezone, "localdate", lambda *args, **kwargs: today)
    employee("0001", birth_date=date(1990, 3, 5))

    page = page_of(get_directory(client, account("lector", "Empleado")))

    assert page.one("card-birth").text == f"05 marzo 1990 ({years} años)"


def test_card_without_department_or_branch(client):
    employee("0001")

    card = page_of(get_directory(client, account("lector", "Empleado"))).one("employee-card")

    assert card.one("card-department").text == "Sin departamento"
    assert card.one("card-branch").text == "Sin sucursal"


@pytest.mark.parametrize("role", ROLES)
def test_hire_date_manager_and_account_state_are_not_shown(client, role):
    boss = employee("0001", first_name="Berta", last_name="Jefa")
    linked = User.objects.create_user("cuenta.ligada", is_active=False)
    employee("0002", manager=boss, user=linked, hire_date=date(2019, 7, 23))

    page = page_of(get_directory(client, account("lector", role)))

    text = page.one("employee-grid").spoken
    assert text.count("Berta Jefa") == 1  # solo su propia tarjeta
    for absent in ("2019", "julio", "ingreso", "Jefe", "cuenta.ligada", "Activ", "Inactiv"):
        assert absent not in text, absent


@pytest.mark.parametrize(
    ("role", "query"),
    [(role, "") for role in ROLES] + [(role, "?estado=bajas") for role in ("Empleado", "Jefe")],
)
def test_inactive_employees_are_absent_from_the_active_list(client, role, query):
    """Quien gestiona los ve solo si los pide (US5); el resto, nunca."""
    employee("0001", first_name="Activa")
    employee("0002", first_name="Baja", is_active=False)

    page = page_of(get_directory(client, account("lector", role), query))

    assert card_names(page) == ["Activa Prueba"]
    assert page.one("directory-count").text == "1 empleado"
    assert page.one("list-count").text == "Mostrando 1 de 1"


def test_without_session_goes_to_login_and_back_to_the_directory(client):
    account("ana.lopez", "Empleado")
    address = reverse("employees:directory")
    login = reverse("accounts:login")

    response = client.get(address)
    assert response.status_code == 302
    assert response["Location"] == f"{login}?next=/empleados/"

    response = client.post(
        login, {"username": "ana.lopez", "password": PASSWORD, "next": "/empleados/"}
    )
    assert response["Location"] == address
    assert client.get(response["Location"]).status_code == 200


@pytest.mark.parametrize("direct_manager", [False, True])
def test_without_view_permission_is_forbidden_and_not_in_the_menu(client, direct_manager):
    """Si TI quita `employees.view` al rol base. La regla C4 de la 004 (T414) concede a un jefe
    directo registros de su gente, no el permiso en general."""
    RolePermission.objects.filter(
        role__system_key=Role.BASE, permission__code="employees.view"
    ).delete()
    user = account("lector", "Empleado")
    if direct_manager:
        boss = employee("0001", first_name="Berta", user=user)
        employee("0002", first_name="Persona", manager=boss)

    response = get_directory(client, user)

    assert response.status_code == 403
    content = response.content.decode()
    assert "Persona Prueba" not in content
    assert "Empleados/Usuarios" not in content
    assert menu_entry(page_of(client.get(reverse("core:home")))) == []


def test_full_page_or_partial_and_never_cached(client):
    employee("0001")
    user = account("lector", "Empleado")

    full = get_directory(client, user)
    partial = get_directory(client, user, **{"HX-Request": "true"})

    assert "<html" in full.content.decode()
    assert "<html" not in partial.content.decode()
    names = [t.name for t in partial.templates]
    assert "employees/_directorio.html" in names
    assert "employees/directorio.html" not in names
    assert "base.html" not in names
    fragment = page_of(partial)
    ids = [n.attrs["id"] for n in fragment.walk() if "id" in n.attrs]
    assert {"directory", "directory-count", "directory-filters", "employee-list"} <= set(ids)
    assert len(ids) == len(set(ids))
    assert card_names(fragment) == ["Ana Prueba"]
    for response in (full, partial):
        assert "no-store" in response["Cache-Control"]


def test_post_is_not_allowed(client):
    client.force_login(account("lector", "TI"))

    response = client.post(reverse("employees:directory"))

    assert response.status_code == 405


def test_html_in_the_data_is_escaped(client):
    employee("0001", first_name="<script>alert(1)</script>", position='"><b>x</b>')

    response = get_directory(client, account("lector", "Empleado"))

    content = response.content.decode()
    assert "<script>alert(1)</script>" not in content
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in content
    assert "<b>x</b>" not in content


def test_empty_list_shows_a_message_instead_of_the_grid(client):
    employee("0001", is_active=False)

    page = page_of(get_directory(client, account("lector", "Empleado")))

    assert page.one("list-empty").text == "No se encontraron empleados con esos filtros."
    assert page.all("employee-grid") == []
    assert page.all("employee-card") == []
    assert page.one("directory-count").text == "0 empleados"
    assert page.one("list-count").text == "Mostrando 0 de 0"


# --- barra de pestañas (spec 006, FR-001 y FR-002) ---


def assert_link_tab(tab, ui, href, icon, text):
    assert tab.tag == "a"
    assert tab.attrs == {
        "class": "directory__tab directory__tab--link",
        "data-ui": ui,
        "href": href,
    }
    assert tab.text == text
    symbol = tab.by_tag("span")[0]
    assert symbol.children == [icon]
    assert symbol.attrs["aria-hidden"] == "true"


@pytest.mark.parametrize("headers", [{}, {"HX-Request": "true"}])
@pytest.mark.parametrize("query", ["", "?q=nadie&estado=bajas&mostrar=6&pagina=2"])
def test_who_can_see_accounts_has_both_tabs(client, query, headers):
    employee("0001")
    employee("0002", is_active=False)
    User.objects.create_user("apagada", is_active=False)
    User.objects.create_user("otra")

    page = page_of(get_directory(client, account("lector", "TI"), query, **headers))

    active, other = tabs(page)
    assert active.tag == "h1"
    assert active.attrs == {
        "class": "directory__tab",
        "data-ui": "directory-tab",
        "aria-current": "page",
    }
    assert active.text == "Directorio de Empleados 1 empleado"
    assert_link_tab(
        other, "users-tab", "/usuarios/", "manage_accounts", "Usuarios en sistema 2 usuarios"
    )
    count = other.one("users-count")
    assert (count.attrs["id"], count.text) == ("users-count", "2 usuarios")


@pytest.mark.parametrize("headers", [{}, {"HX-Request": "true"}])
@pytest.mark.parametrize("role", ["RH", "Jefe", "Empleado"])
def test_without_users_view_there_is_one_tab_and_no_extra_query(client, role, headers):
    employee("0001")
    client.force_login(account("lector", role))

    with CaptureQueriesContext(connection) as queries:
        response = client.get(reverse("employees:directory"), headers=headers)

    page = page_of(response)
    (tab,) = tabs(page)
    assert tab.tag == "h1"
    assert tab.attrs == {"class": "directory__tab", "data-ui": "directory-tab"}
    assert page.all("users-tab") == page.all("users-count") == []
    assert "/usuarios/" not in response.content.decode()
    assert counted(queries, "users") == []
    assert client.get(reverse("users:directory")).status_code == 403


@pytest.mark.parametrize("headers", [{}, {"HX-Request": "true"}])
def test_queries_with_both_tabs(client, headers):
    for index in range(48):
        employee(f"{index:04}", branch=None)
    client.force_login(account("lector", "TI"))

    with CaptureQueriesContext(connection) as queries:
        response = client.get(reverse("employees:directory") + "?mostrar=48", headers=headers)

    assert len(page_of(response).all("employee-card")) == 48
    assert len(counted(queries, "users")) == 1
    assert len(queries) <= 10, len(queries)
