"""Pantalla del expediente (spec 007, US1: FR-001 a FR-004, FR-040)."""

from datetime import UTC, datetime
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.authz.models import Permission, Role, RolePermission
from apps.authz.services import set_user_roles
from apps.documents.models import DocumentType
from apps.documents.tests.helpers import request_for, stored_file
from apps.employees.tests.helpers import HX, account, by_id, employee, page_of, window
from apps.org.models import Branch

pytestmark = pytest.mark.django_db


def address(person):
    return reverse("documents:record", args=[person.pk])


def get_record(client, user, person, query="", **headers):
    client.force_login(user)
    return client.get(address(person) + query, headers=headers)


def rows(page):
    return [row.one("document-name").text for row in page.all("document-item")]


def current(page):
    return [
        row.one("document-name").text
        for row in page.all("document-item")
        if row.attrs.get("aria-current") == "true"
    ]


def params(link):
    return {name: values[0] for name, values in parse_qs(urlsplit(link).query).items()}


@pytest.fixture
def rh():
    return account("rh", "RH")


@pytest.fixture
def ana():
    person = employee("1024", first_name="Ana", last_name="López")
    # A las 03:00 UTC del 6 todavía es 5 de enero en la hora local.
    uploaded = stored_file("PDF", datetime(2027, 1, 6, 3, 0, tzinfo=UTC))
    request_for(person, "Acta de nacimiento original", current_file=uploaded)
    request_for(person, "Copia INE")
    request_for(person, "Monitor")
    return person


def test_the_screen_shows_the_employee_the_personal_documents_and_an_empty_viewer(client, rh, ana):
    assert address(ana) == f"/expedientes/{ana.pk}/"

    response = get_record(client, rh, ana)

    assert response["Cache-Control"].count("no-store") == 1
    page = page_of(response)
    used = [t.name for t in response.templates]
    for name in ("expediente", "_lista", "_visor"):
        assert f"documents/{name}.html" in used
    (title,) = page.by_tag("h1")
    assert title.attrs["data-ui"] == "record-title"
    assert title.text == "Expediente del Empleado"
    assert page.one("record-employee").text == "Ana López • ID: E-1024"
    assert page.one("record-exit").attrs["href"] == "/empleados/"
    assert page.one("record-exit").text == "Salir"

    personal, responsive = page.one("personal-tab"), page.one("responsive-tab")
    assert (personal.text, responsive.text) == ("Personales", "Responsivas")
    assert personal.attrs["aria-current"] == "true"
    assert "aria-current" not in responsive.attrs

    listing = page.one("record-list-panel").one("document-list")
    assert listing.attrs["id"] == "record-list"
    first, second = listing.all("document-item")
    assert first.tag == "a"
    assert params(first.attrs["href"])["documento"]
    assert first.one("document-name").text == "Acta de nacimiento original"
    assert first.one("document-meta").text == "PDF • 05/01/2027"
    assert first.all("document-pending") == []
    assert second.one("document-pending").text == "Pendiente de subir"
    assert second.all("document-meta") == []
    assert len(first.all("document-icon")) == 1
    assert current(page) == []

    viewer = page.one("viewer")
    assert viewer.attrs["id"] == "viewer"
    assert viewer.one("viewer-empty").text == "Seleccione un documento de la lista."

    search, status = page.one("document-search"), page.one("document-status")
    assert by_id(page, search.attrs["id"]) is search
    assert [o.text for o in status.by_tag("option")] == [
        "Todos los estados",
        "Subido",
        "Pendiente de subir",
    ]
    assert [n.attrs.get("for") for n in page.one("record-list-panel").by_tag("label")] == [
        search.attrs["id"],
        status.attrs["id"],
    ]
    assert page.one("document-filters-reset").text == "Limpiar filtros"


def test_the_responsive_tab_lists_the_responsives(client, rh, ana):
    page = page_of(get_record(client, rh, ana, "?lista=responsivas"))

    assert rows(page) == ["FO-RSC-18 - monitor"]
    assert page.one("responsive-tab").attrs["aria-current"] == "true"
    assert "aria-current" not in page.one("personal-tab").attrs


def test_filters_apply_to_the_active_tab_and_travel_in_every_link(client, rh, ana):
    ine = ana.document_requests.get(document_type__name="Copia INE")

    page = page_of(get_record(client, rh, ana, f"?q=ACTA&documento={ine.pk}"))
    assert rows(page) == ["Acta de nacimiento original"]
    assert page.one("document-search").attrs["value"] == "ACTA"

    page = page_of(
        get_record(client, rh, ana, f"?estado=pendiente&lista=personales&documento={ine.pk}")
    )
    assert rows(page) == current(page) == ["Copia INE"]
    selected = [o for o in page.one("document-status").by_tag("option") if "selected" in o.attrs]
    assert [o.text for o in selected] == ["Pendiente de subir"]
    # Cambiar de pestaña conserva filtros y documento abierto; limpiar quita solo los filtros.
    kept = {"estado": "pendiente", "documento": str(ine.pk)}
    assert params(page.one("responsive-tab").attrs["href"]) == {"lista": "responsivas", **kept}
    assert params(page.one("document-item").attrs["href"]) == {"lista": "personales", **kept}
    assert params(page.one("document-filters-reset").attrs["href"]) == {
        "lista": "personales",
        "documento": str(ine.pk),
    }
    assert by_id(page, "open-document").attrs["value"] == str(ine.pk)


def test_htmx_gets_only_the_list_zone_and_never_replaces_the_viewer(client, rh, ana):
    ine = ana.document_requests.get(document_type__name="Copia INE")

    response = get_record(client, rh, ana, f"?lista=personales&documento={ine.pk}", **HX)

    partial = window(response)
    used = [t.name for t in response.templates]
    # El parcial trae también el visor (lo toma quien guarda en una ventana); los controles de la
    # lista no, como se comprueba abajo.
    assert "documents/_lista.html" in used and "base.html" not in used
    assert partial.all("viewer") == []
    assert current(partial) == ["Copia INE"]

    # Cada control pide la misma dirección, cambia solo el contenido de la lista (y las pestañas)
    # y deja la dirección sin llenar el historial.
    panel = partial.one("record-list-panel")
    assert panel.attrs["hx-target"] == "#record-list"
    assert panel.attrs["hx-select"] == "#record-list > *"
    assert panel.attrs["hx-select-oob"] == "#record-tabs"
    assert panel.attrs["hx-replace-url"] == "true"
    form = by_id(partial, "record-filters")
    assert form.attrs["action"] == form.attrs["hx-get"] == address(ana)
    for ui, tab in (("personal-tab", "personales"), ("responsive-tab", "responsivas")):
        link = partial.one(ui)
        assert link.attrs["hx-get"] == f"{address(ana)}?lista={tab}"
        assert "#open-document" in link.attrs["hx-include"]
    # La pestaña activa viaja con el formulario de filtros, también sin JavaScript.
    (active,) = [n for n in partial.by_tag("input") if n.attrs["name"] == "lista"]
    assert (active.attrs["value"], active.attrs["form"]) == ("personales", "record-filters")


@pytest.mark.parametrize(
    "query, text",
    [
        ("", "No hay documentos solicitados."),
        ("?lista=responsivas", "No hay equipos asignados."),
        ("?q=acta", "No hay documentos solicitados."),
    ],
)
def test_an_empty_tab_says_so(client, rh, query, text):
    page = page_of(get_record(client, rh, employee("0001"), query))

    assert page.one("list-empty").text == text
    assert page.all("document-item") == []


def test_no_results_has_its_own_text(client, rh, ana):
    page = page_of(get_record(client, rh, ana, "?q=zzz"))

    assert page.one("list-empty").text == "No se encontraron documentos con esos filtros."


def test_invalid_values_are_ignored(client, rh, ana):
    other = request_for(employee("0002"), "Copia INE")
    unasked = request_for(ana, "Alta IMSS", is_requested=False)

    for document in ("abc", "0", "999999999999999999999", other.pk, unasked.pk):
        query = f"?lista=otra&estado=otro&q={'a' * 101}&documento={document}"
        page = page_of(get_record(client, rh, ana, query))

        assert rows(page) == ["Acta de nacimiento original", "Copia INE"]
        assert current(page) == []
        assert by_id(page, "open-document").attrs["value"] == ""
        assert page.one("document-search").attrs["value"] == ""


def test_rh_opens_the_own_record_and_the_one_of_a_deactivated_employee(client, rh):
    own = employee("0001", user=rh)
    leaver = employee("0002", is_active=False)
    request_for(leaver, "Copia INE")

    assert get_record(client, rh, own).status_code == 200
    assert rows(page_of(get_record(client, rh, leaver))) == ["Copia INE"]


def test_a_deactivated_employee_does_not_exist_for_who_cannot_see_it(client):
    role = Role.objects.create(name="Consulta")
    for code in ("employees.view", "documents.view"):
        RolePermission.objects.create(
            role=role, permission=Permission.objects.get(code=code), scope="all"
        )
    reader = account("lector")
    set_user_roles(reader, [role])

    assert get_record(client, reader, employee("0001")).status_code == 200
    leaver = employee("0002", is_active=False)
    assert get_record(client, reader, leaver).status_code == 404


@pytest.mark.parametrize("role", ["Jefe", "Empleado"])
def test_without_the_permission_it_is_denied_also_on_the_own_record(client, role):
    user = account("persona", role)
    own = employee("0001", user=user)
    other = employee("0002", manager=own)

    assert get_record(client, user, own).status_code == 403
    assert get_record(client, user, other).status_code == 403
    assert get_record(client, user, other, **HX).status_code == 403


def test_it_only_reads(client, rh, ana):
    client.force_login(rh)

    assert client.post(address(ana)).status_code == 405


def test_the_number_of_queries_does_not_depend_on_the_rows(client, rh):
    person = employee("0001")
    kinds = list(DocumentType.objects.all()[:27])
    request_for(person, kinds[0], current_file=stored_file())
    client.force_login(rh)
    with CaptureQueriesContext(connection) as one:
        client.get(address(person))
    for kind in kinds[1:]:
        request_for(person, kind, current_file=stored_file())

    with CaptureQueriesContext(connection) as many:
        page = page_of(client.get(address(person)))

    assert len(page.all("document-item")) == 27
    assert len(many) == len(one)


def back_query(volver):
    return "?" + urlencode({"volver": volver})


def exit_of(page):
    return page.one("record-exit").attrs["href"]


def test_the_exit_goes_back_to_the_directory_as_it_was(client, rh, ana):
    branch = Branch.objects.create(name="Matriz")
    volver = f"q=Ana+L%C3%B3pez&sucursal={branch.pk}&estado=bajas&mostrar=6&pagina=2"

    page = page_of(get_record(client, rh, ana, back_query(volver)))

    assert exit_of(page) == f"/empleados/?{volver}"


@pytest.mark.parametrize(
    "query",
    [
        "",
        back_query(""),
        back_query("basura"),
        back_query("https://ejemplo.test/robo"),
        back_query("//ejemplo.test/?next=/admin/"),
        back_query("q=" + "a" * 3000),
        back_query("&" * 1500),
        back_query("q=ana&q=otra"),
        back_query("q=ana") + "&" + back_query("q=otra")[1:],
    ],
)
def test_anything_else_goes_back_to_the_plain_directory(client, rh, ana, query):
    page = page_of(get_record(client, rh, ana, query))

    assert exit_of(page) == "/empleados/"


def test_only_valid_filters_survive(client, rh, ana):
    volver = "q=ana&sucursal=999&departamento=x&mostrar=7&pagina=-1&next=https://ejemplo.test"

    page = page_of(get_record(client, rh, ana, back_query(volver)))

    assert exit_of(page) == "/empleados/?q=ana&mostrar=12"


def test_the_way_back_travels_through_every_interaction(client, rh, ana):
    volver = "q=ana&mostrar=6&pagina=2"
    ine = ana.document_requests.get(document_type__name="Copia INE")
    client.force_login(rh)

    def carried(link):
        return params(link).get("volver")

    page = page_of(client.get(address(ana) + back_query(volver)))
    for ui in ("personal-tab", "responsive-tab"):
        tab = page.one(ui)
        assert carried(tab.attrs["href"]) == carried(tab.attrs["hx-get"]) == volver
    reset = page.one("document-filters-reset")
    assert carried(reset.attrs["href"]) == carried(reset.attrs["hx-get"]) == volver
    row = page.all("document-item")[1]
    assert carried(row.attrs["href"]) == carried(row.attrs["hx-get"]) == volver
    # Los filtros lo envían con el formulario.
    (hidden,) = [
        n for n in by_id(page, "record-filters").by_tag("input") if n.attrs["name"] == "volver"
    ]
    assert hidden.attrs["value"] == volver

    viewer = reverse("documents:viewer", args=[ine.pk])
    chosen = client.get(viewer + back_query(volver), headers=HX)
    assert carried(chosen["HX-Replace-Url"]) == volver
    assert carried(window(chosen).one("personal-tab").attrs["href"]) == volver
    assert carried(client.get(viewer + back_query(volver))["Location"]) == volver
    # Lo que no es válido no se arrastra.
    assert carried(client.get(viewer + back_query("basura"))["Location"]) is None


def test_the_menu_marks_the_directory_on_the_record(client, rh, ana):
    page = page_of(get_record(client, rh, ana))

    marked = [n.text for n in page.one("nav").all("nav-item") if "aria-current" in n.attrs]
    assert marked == ["Empleados/Usuarios"]
