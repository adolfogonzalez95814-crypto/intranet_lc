"""Pantalla "Usuarios en sistema" (spec 006, US1; FR-001 a FR-007, FR-010, FR-011, FR-027)."""

from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts import selectors
from apps.accounts.models import User
from apps.accounts.tests.users_helpers import (
    account,
    card_of,
    counted,
    get_users,
    linked,
    tabs,
    usernames,
)
from apps.audit.models import AuditLog
from apps.authz.models import Permission, Role, RolePermission
from apps.employees.tests.helpers import HX, denials, employee, page_of
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db

LINES = ["card-employee", "card-email", "card-last-access", "card-department", "card-branch"]
ICONS = ["badge", "mail", "schedule", "corporate_fare", "location_on"]


@pytest.fixture
def viewer():
    """Persona de TI que consulta; sin empleado y la última en el orden."""
    return account("zzti", "TI")


def card(client, viewer, username):
    return card_of(page_of(get_users(client, viewer)), username)


def lines(node):
    data = node.one("card-data")
    return [n for n in data.walk() if n is not data and n.attrs.get("data-ui")]


def values(node):
    return [line.text for line in lines(node)]


def titles(node):
    return [n.attrs["title"] for n in node.walk() if "title" in n.attrs]


def menu_entry(page):
    return [n for n in page.one("nav").all("nav-item") if n.text == "Empleados/Usuarios"]


def many(total):
    for index in range(1, total + 1):
        linked(f"u{index:02}", f"{index:04}", "Empleado")


def test_address_of_the_users_screen():
    assert reverse("users:directory") == "/usuarios/"


def test_screen_headings_counter_and_menu(client, viewer):
    response = get_users(client, viewer)

    page = page_of(response)
    names = [t.name for t in response.templates]
    for name in ("usuarios", "_usuarios", "_lista", "_tarjeta"):
        assert f"users/{name}.html" in names
    assert "base.html" in names
    (title,) = page.by_tag("title")
    assert title.text == "Usuarios en sistema · Intranet LC"
    tab = page.one("directory-tabs").one("users-tab")
    assert tab.tag == "h1"
    assert tab.text == "Usuarios en sistema 1 usuario"
    (icon,) = [
        n for n in tab.by_tag("span") if "material-symbols-outlined" in n.attrs.get("class", "")
    ]
    assert icon.children == ["manage_accounts"]
    assert icon.attrs["aria-hidden"] == "true"
    assert tab.one("users-count").attrs["id"] == "users-count"
    assert page.one("list-title").tag == "h2"
    assert page.one("list-title").text == "Usuarios en sistema"
    assert page.one("list-count").text == "Mostrando 1 de 1"
    assert page.one("list-order").text == "Ordenar por: Nombre de usuario (A-Z)"
    assert page.one("user-grid").tag == "ul"
    assert page.one("user-grid").all("user-card")[0].tag == "li"
    assert page.all("list-empty") == []
    # Llegan en fases posteriores.
    for ui in ("user-new", "card-menu", "card-status"):
        assert page.all(ui) == [], ui
    assert "Nuevo Usuario" not in page.text
    (listing,) = [n for n in page.walk() if n.attrs.get("id") == "user-list"]
    assert "Activ" not in listing.text
    (entry,) = menu_entry(page)
    assert entry.attrs["href"] == "/empleados/"
    assert entry.attrs["aria-current"] == "page"


def test_twelve_per_page_ordered_by_username(client, viewer):
    many(13)
    account("apagada", "Empleado", is_active=False)
    expected = [f"u{i:02}" for i in range(1, 14)] + ["zzti"]

    first = page_of(get_users(client, viewer))
    second = page_of(get_users(client, viewer, "?pagina=2"))
    beyond = page_of(get_users(client, viewer, "?pagina=999&sobra=1"))

    assert usernames(first) == expected[:12]
    assert usernames(second) == expected[12:]
    assert usernames(beyond) == expected[12:]
    assert first.one("list-count").text == "Mostrando 12 de 14"
    assert second.one("list-count").text == "Mostrando 2 de 14"
    for page in (first, second, beyond):
        assert page.one("users-count").text == "14 usuarios"


@pytest.mark.parametrize(
    ("query", "size"), [("", 12), ("?mostrar=6", 6), ("?mostrar=48", 48), ("?mostrar=7", 12)]
)
def test_page_size_options_and_links_keep_it(client, viewer, query, size):
    many(50)

    page = page_of(get_users(client, viewer, query))

    select = page.one("page-size")
    options = select.by_tag("option")
    assert [o.attrs["value"] for o in options] == ["6", "12", "24", "48"]
    assert [o.attrs["value"] for o in options if "selected" in o.attrs] == [str(size)]
    assert select.attrs["form"] == "user-filters"
    assert select.attrs["hx-get"] == "/usuarios/"
    assert select.attrs["hx-include"] == "#user-filters"
    assert len(page.all("user-card")) == size
    links = page.one("pagination").by_tag("a")
    assert links
    for link in links:
        address = urlsplit(link.attrs["href"])
        assert address.path == "/usuarios/"
        params = parse_qs(address.query)
        assert params.pop("pagina")
        assert params == {"mostrar": [str(size)]}
    (pages,) = [n for n in page.walk() if "show:#user-list:top" in n.attrs.get("hx-swap", "")]
    assert pages.tag == "ul"


def test_card_of_a_person_with_several_roles(client, viewer):
    linked(
        "ana.lopez",
        "1024",
        "Empleado",
        "Jefe",
        "RH",
        first_name="Ana",
        last_name="López",
        email="ana.lopez@empresa.test",
        department=Department.objects.create(name="Sistemas"),
        branch=Branch.objects.create(name="Matriz"),
    )
    User.objects.filter(username="ana.lopez").update(
        last_login=datetime(2026, 12, 24, 18, 0, tzinfo=UTC)
    )

    node = card(client, viewer, "ana.lopez")

    avatar = node.one("card-avatar")
    assert [" ".join(n.children) for n in avatar.by_tag("span")] == ["person"]
    assert avatar.by_tag("span")[0].attrs["aria-hidden"] == "true"
    assert node.one("card-username").tag == "h3"
    assert node.one("card-roles").text == "Jefe · RH"
    expected = [
        "Ana López",
        "ana.lopez@empresa.test",
        "Último acceso: 24 diciembre 2026",
        "Sistemas",
        "Matriz",
    ]
    assert [n.attrs["data-ui"] for n in lines(node)] == LINES
    assert values(node) == expected
    for line, icon in zip(lines(node), ICONS, strict=True):
        (symbol,) = [
            n for n in line.walk() if "material-symbols-outlined" in n.attrs.get("class", "")
        ]
        assert symbol.children == [icon]
        assert symbol.attrs["aria-hidden"] == "true"
    # El último acceso ya se anuncia con su propio texto.
    assert [line.spoken for line in lines(node)] == [
        "Empleado: Ana López",
        "Correo: ana.lopez@empresa.test",
        "Último acceso: 24 diciembre 2026",
        "Departamento: Sistemas",
        "Sucursal: Matriz",
    ]
    (mail,) = node.one("card-email").by_tag("a")
    assert mail.attrs["href"] == "mailto:ana.lopez@empresa.test"
    assert node.one("card-number").text == "ID: E-1024"
    # Lo que el CSS recorta se lee completo al pasar el puntero.
    assert titles(node) == ["ana.lopez", "Jefe · RH", *expected]


def test_card_with_only_the_base_role_that_never_entered(client, viewer):
    linked("beto", "0002", "Empleado")

    node = card(client, viewer, "beto")

    assert node.one("card-roles").text == "Empleado"
    assert node.one("card-last-access").text == "Nunca ha entrado"


def test_card_of_a_technical_account_without_employee(client, viewer):
    account("respaldo", "TI")

    node = card(client, viewer, "respaldo")

    expected = ["Sin nombre", "Sin correo", "Nunca ha entrado", "Sin departamento", "Sin sucursal"]
    assert values(node) == expected
    assert node.one("card-email").by_tag("a") == []
    assert node.one("card-number").text == "Sin empleado"
    assert titles(node) == ["respaldo", "TI", *expected]


def test_card_without_employee_shows_the_name_of_the_account(client, viewer):
    account("proveedor", "Empleado", first_name="Pedro", last_name="Externo")

    node = card(client, viewer, "proveedor")

    assert node.one("card-employee").text == "Pedro Externo"
    assert node.one("card-number").text == "Sin empleado"


def test_card_of_an_employee_without_department_or_branch(client, viewer):
    linked("beto", "0002", "Empleado")

    node = card(client, viewer, "beto")

    assert node.one("card-department").text == "Sin departamento"
    assert node.one("card-branch").text == "Sin sucursal"


def test_card_of_a_deactivated_employee(client, viewer):
    linked("beto", "0002", "Empleado", first_name="Beto", last_name="Ruiz", is_active=False)

    node = card(client, viewer, "beto")

    assert node.one("card-employee").text == "Beto Ruiz (dado de baja)"
    assert "Beto Ruiz (dado de baja)" in titles(node)


def test_last_access_is_the_local_date(client, viewer):
    linked("beto", "0002", "Empleado")
    # En UTC ya es día 25; en la Ciudad de México, todavía 24.
    User.objects.filter(username="beto").update(last_login=datetime(2026, 12, 25, 3, 0, tzinfo=UTC))

    node = card(client, viewer, "beto")

    assert node.one("card-last-access").text == "Último acceso: 24 diciembre 2026"


def test_deactivated_account_is_labelled(client, viewer):
    account("apagada", "Empleado", is_active=False)

    page = page_of(get_users(client, viewer, "?estado=desactivadas"))

    status = card_of(page, "apagada").all("card-status")
    assert [n.text for n in status] == ["Desactivada"]
    assert all(n.attrs["class"] == "employee-card__status" for n in status)


def test_empty_list_shows_a_message_instead_of_the_grid(client, viewer, monkeypatch):
    monkeypatch.setattr(
        selectors, "account_directory", lambda user, **kwargs: User.objects.none().order_by("pk")
    )

    page = page_of(get_users(client, viewer, "?mostrar=24"))

    assert page.one("list-empty").text == "No se encontraron usuarios con esos filtros."
    assert page.one("list-title").text == "Usuarios en sistema"
    assert page.one("list-count").text == "Mostrando 0 de 0"
    assert page.one("users-count").text == "0 usuarios"
    assert page.all("user-grid") == page.all("pagination") == []
    (hidden,) = [n for n in page.walk() if n.attrs.get("name") == "mostrar"]
    assert (hidden.attrs["type"], hidden.attrs["value"], hidden.attrs["form"]) == (
        "hidden",
        "24",
        "user-filters",
    )


@pytest.mark.parametrize("headers", [{}, HX])
@pytest.mark.parametrize("role", ["RH", "Jefe", "Empleado"])
def test_without_users_view_is_forbidden(client, role, headers):
    linked("secreta", "0007", "Empleado", first_name="Persona", last_name="Oculta")
    user = account("lector", role)
    records = AuditLog.objects.count()

    response = get_users(client, user, **headers)

    assert response.status_code == 403
    content = response.content.decode()
    for data in ("secreta", "Persona Oculta", "e0007@empresa.test", "E-0007", "user-card"):
        assert data not in content, data
    assert not denials().exists()
    assert AuditLog.objects.count() == records


def test_without_session_goes_to_login_with_next(client):
    response = client.get(reverse("users:directory"))

    assert response.status_code == 302
    assert response["Location"] == f"{reverse('accounts:login')}?next=/usuarios/"


def test_another_role_granted_users_view_gets_in(client, viewer):
    RolePermission.objects.create(
        role=Role.objects.get(name="RH"),
        permission=Permission.objects.get(code="users.view"),
        scope="all",
    )

    page = page_of(get_users(client, account("rh", "RH")))

    assert usernames(page) == ["rh", "zzti"]
    assert page.all("user-new") == page.all("card-menu") == []


def test_full_page_or_partial_and_never_cached(client, viewer):
    full = get_users(client, viewer)
    partial = get_users(client, viewer, **HX)

    assert "<html" in full.content.decode()
    assert "<html" not in partial.content.decode()
    names = [t.name for t in partial.templates]
    assert "users/_usuarios.html" in names
    assert "users/usuarios.html" not in names
    assert "base.html" not in names
    fragment = page_of(partial)
    ids = [n.attrs["id"] for n in fragment.walk() if "id" in n.attrs]
    assert {"user-directory", "users-count", "user-list"} <= set(ids)
    assert len(ids) == len(set(ids))
    (container,) = [n for n in fragment.walk() if n.attrs.get("id") == "user-directory"]
    assert container.attrs == {
        "class": "directory",
        "id": "user-directory",
        "hx-target": "#user-list",
        "hx-select": "#user-list",
        "hx-swap": "outerHTML",
        "hx-select-oob": "#users-count",
        "hx-push-url": "true",
        "hx-sync": "this:replace",
    }
    for response in (full, partial):
        assert "no-store" in response["Cache-Control"]


def test_post_is_not_allowed(client, viewer):
    client.force_login(viewer)

    response = client.post(reverse("users:directory"))

    assert response.status_code == 405


def test_queries_do_not_grow_with_the_cards(client, viewer):
    branch = Branch.objects.create(name="Matriz")
    department = Department.objects.create(name="Sistemas")
    for index in range(1, 49):
        linked(
            f"u{index:02}",
            f"{index:04}",
            "Empleado",
            "Jefe",
            branch=branch,
            department=department,
        )
    client.force_login(viewer)
    counts = []
    for size in (6, 48):
        with CaptureQueriesContext(connection) as queries:
            response = client.get(reverse("users:directory") + f"?mostrar={size}")
        assert len(page_of(response).all("user-card")) == size
        counts.append(len(queries))

    assert counts[0] == counts[1] <= 14, counts


def test_no_password_hash_in_the_response(client, viewer):
    many(3)

    content = get_users(client, viewer).content.decode()

    hashes = list(User.objects.values_list("password", flat=True))
    assert len(hashes) == 4
    for stored in hashes:
        assert stored not in content
        assert stored.split("$")[-1] not in content


def test_html_in_the_data_is_escaped(client, viewer):
    linked("beto", "0002", "Empleado", first_name="<script>alert(1)</script>")
    account("otra", "Empleado", first_name='"><b>x</b>')

    content = get_users(client, viewer).content.decode()

    assert "<script>alert(1)</script>" not in content
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in content
    assert "<b>x</b>" not in content


# --- barra de pestañas (FR-001 y FR-002) ---


@pytest.mark.parametrize("headers", [{}, HX])
@pytest.mark.parametrize("query", ["", "?q=nadie&estado=desactivadas&mostrar=6&pagina=2"])
def test_both_tabs_with_counters_of_the_active_ones(client, viewer, query, headers):
    linked("beto", "0002", "Empleado")
    employee("0003", is_active=False)
    account("apagada", "Empleado", is_active=False)

    page = page_of(get_users(client, viewer, query, **headers))

    other, active = tabs(page)
    assert other.tag == "a"
    assert other.attrs == {
        "class": "directory__tab directory__tab--link",
        "data-ui": "directory-tab",
        "href": "/empleados/",
    }
    assert other.text == "Directorio de Empleados 1 empleado"
    symbol = other.by_tag("span")[0]
    assert (symbol.children, symbol.attrs["aria-hidden"]) == (["badge"], "true")
    count = other.one("directory-count")
    assert (count.attrs["id"], count.text) == ("directory-count", "1 empleado")
    assert active.tag == "h1"
    assert active.attrs == {
        "class": "directory__tab",
        "data-ui": "users-tab",
        "aria-current": "page",
    }
    assert active.text == "Usuarios en sistema 2 usuarios"


@pytest.mark.parametrize("headers", [{}, HX])
def test_without_employees_view_there_is_only_the_users_tab(client, viewer, headers):
    RolePermission.objects.filter(permission__code="employees.view").delete()
    employee("0001")
    client.force_login(viewer)

    with CaptureQueriesContext(connection) as queries:
        response = client.get(reverse("users:directory"), headers=headers)

    page = page_of(response)
    (tab,) = tabs(page)
    assert tab.tag == "h1"
    assert tab.attrs == {"class": "directory__tab", "data-ui": "users-tab"}
    assert page.all("directory-tab") == page.all("directory-count") == []
    assert counted(queries, "employees") == []
