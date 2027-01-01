"""Visor del expediente (spec 007, US1: FR-005, FR-006)."""

import os
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import pytest
from django.urls import reverse

from apps.documents import samples
from apps.documents.models import DocumentType
from apps.documents.tests.helpers import request_for, saved_file
from apps.employees.tests.helpers import HX, account, by_id, employee, page_of, window

pytestmark = pytest.mark.django_db


def address(document):
    return reverse("documents:viewer", args=[document.pk])


def record_of(person):
    return reverse("documents:record", args=[person.pk])


def params(link):
    return {name: values[0] for name, values in parse_qs(urlsplit(link).query).items()}


def choose(client, document, query=""):
    return client.get(address(document) + query, headers=HX)


def rows(page):
    return [row.one("document-name").text for row in page.all("document-item")]


def current(page):
    return [
        row.one("document-name").text
        for row in page.all("document-item")
        if row.attrs.get("aria-current") == "true"
    ]


@pytest.fixture
def rh(client):
    user = account("rh", "RH")
    client.force_login(user)
    return user


@pytest.fixture
def ana():
    return employee("1024", first_name="Ana", last_name="López")


def document(person, kind="Copia INE", content=None, format="PDF", **extra):
    stored = saved_file(content or samples.pdf(), format)
    stored.uploaded_at = datetime(2027, 1, 6, 3, 0, tzinfo=UTC)
    stored.save()
    return request_for(person, kind, current_file=stored, **extra)


def test_choosing_a_pdf_shows_it_and_marks_its_row(client, rh, ana):
    chosen = document(ana)
    request_for(ana, "Alta IMSS")

    assert address(chosen) == f"/expedientes/documentos/{chosen.pk}/"
    response = choose(client, chosen, "?lista=personales&q=&estado=&documento=")

    assert response["Cache-Control"].count("no-store") == 1
    page = window(response)
    shown = by_id(page, "viewer-document")
    assert shown.one("viewer-title").tag == "h2"
    assert shown.one("viewer-title").text == "Copia INE"
    assert shown.one("viewer-meta").text == "PDF • 05/01/2027"
    assert by_id(shown, "open-document").attrs["value"] == str(chosen.pk)
    view, download = (
        reverse(f"documents:{name}", args=[chosen.pk]) for name in ("view", "download")
    )
    (pdf,) = shown.by_tag("object")
    assert (pdf.attrs["type"], pdf.attrs["data"]) == (
        "application/pdf",
        f"{view}?v={chosen.current_file_id}#view=FitH",  # ajustado al ancho
    )
    assert "Este navegador no puede mostrar el PDF." in pdf.text
    assert [a.attrs["href"] for a in pdf.by_tag("a")] == [download]
    link = shown.one("document-download")
    assert (link.tag, link.attrs["href"], link.text) == ("a", download, "Descargar")
    assert shown.all("viewer-toolbar") == [] and shown.by_tag("img") == []
    assert shown.all("document-delete") == []  # llega con su tarea

    assert current(page) == ["Copia INE"]
    assert by_id(page, "viewer-announce").text == "Documento abierto: Copia INE."
    # Las pestañas vuelven con el documento nuevo en sus enlaces.
    assert params(page.one("responsive-tab").attrs["href"])["documento"] == str(chosen.pk)
    # Si el servidor no la manda (un error), la dirección se queda en la del expediente.
    assert page.all("document-item")[0].attrs["hx-replace-url"] == "false"
    replaced = response["HX-Replace-Url"]
    assert replaced.startswith(record_of(ana) + "?")
    assert params(replaced) == {"lista": "personales", "documento": str(chosen.pk)}


@pytest.mark.parametrize("format, content", [("JPG", samples.jpg()), ("PNG", samples.png())])
def test_an_image_has_its_zoom_bar(client, rh, ana, format, content):
    chosen = document(ana, content=content, format=format)

    page = window(choose(client, chosen))

    shown = by_id(page, "viewer-document")
    assert shown.by_tag("object") == []
    (image,) = shown.one("viewer-content").by_tag("img")
    view = reverse("documents:view", args=[chosen.pk])
    # Cambia con el archivo: con la misma dirección el navegador repite la imagen anterior.
    assert image.attrs["src"] == f"{view}?v={chosen.current_file_id}"
    assert image.attrs["alt"] == "Copia INE de Ana López"
    toolbar = shown.one("viewer-toolbar")
    # Sin JavaScript no haría nada: llega escondida y `records.js` la muestra.
    assert "hidden" in toolbar.attrs
    zoom = toolbar.one("viewer-zoom")
    assert [b.attrs["aria-label"] for b in zoom.by_tag("button")] == ["Alejar", "Acercar"]
    (level,) = zoom.by_tag("output")
    assert (level.text, level.attrs["aria-live"]) == ("100%", "polite")


def test_a_pending_document_says_so_and_cannot_be_downloaded(client, rh, ana):
    chosen = request_for(ana, "Copia INE")

    page = window(choose(client, chosen))

    shown = by_id(page, "viewer-document")
    assert shown.one("viewer-empty").text == "Este documento está pendiente de subir."
    button = shown.one("document-download")
    assert button.tag == "button" and "disabled" in button.attrs
    assert shown.all("viewer-meta") == [] and shown.all("viewer-content") == []


def test_a_file_lost_on_disk_is_said_in_the_viewer(client, rh, ana):
    chosen = document(ana)
    os.remove(chosen.current_file.file.path)

    shown = by_id(window(choose(client, chosen)), "viewer-document")

    assert shown.one("viewer-empty").text == "El archivo no está disponible. Avise a TI."
    assert "disabled" in shown.one("document-download").attrs
    assert shown.by_tag("object") == []


def test_the_list_comes_back_with_the_filters_on_screen(client, rh, ana):
    chosen = document(ana)
    request_for(ana, "Alta IMSS")

    response = choose(client, chosen, "?lista=personales&q=alta&estado=pendiente&documento=")

    page = window(response)
    assert rows(page) == ["Alta IMSS"]
    assert current(page) == []
    assert by_id(page, "viewer-document").one("viewer-title").text == "Copia INE"
    assert params(response["HX-Replace-Url"]) == {
        "lista": "personales",
        "q": "alta",
        "estado": "pendiente",
        "documento": str(chosen.pk),
    }


def test_each_row_asks_for_the_viewer_and_keeps_its_id(client, rh, ana):
    chosen = document(ana)
    client.force_login(rh)

    page = page_of(client.get(record_of(ana)))

    row = page.one("document-item")
    assert row.attrs["id"] == f"record-item-{chosen.pk}"
    assert row.attrs["hx-get"] == address(chosen)
    assert row.attrs["hx-target"] == "#viewer"
    assert row.attrs["hx-select"] == "#viewer-document"
    assert row.attrs["hx-swap"] == "innerHTML"
    assert row.attrs["hx-select-oob"] == (
        "#record-tabs, #record-list:innerHTML, #viewer-announce:innerHTML"
    )
    assert row.attrs["hx-include"] == "#record-tab-value, #record-search, #record-status"
    # Gana la última fila pulsada; los filtros esperan su turno para no cortarla.
    assert row.attrs["hx-sync"] == "closest [data-ui='record-list-panel']:replace"
    assert by_id(page, "record-filters").attrs["hx-sync"] == (
        "closest [data-ui='record-list-panel']:queue last"
    )
    assert by_id(page, "viewer-announce").attrs["aria-live"] == "polite"


def test_the_record_opens_with_its_document_in_the_viewer(client, rh, ana):
    chosen = document(ana)

    page = page_of(client.get(f"{record_of(ana)}?documento={chosen.pk}"))

    assert page.one("viewer").one("viewer-title").text == "Copia INE"
    assert current(page) == ["Copia INE"]


def test_without_htmx_it_goes_to_the_record_with_the_document(client, rh, ana):
    chosen = document(ana, "Monitor")

    response = client.get(address(chosen) + "?q=moni&estado=otro")

    assert response.status_code == 302
    assert response["Location"].startswith(record_of(ana) + "?")
    # La pestaña es la del documento.
    assert params(response["Location"]) == {
        "lista": "responsivas",
        "q": "moni",
        "documento": str(chosen.pk),
    }


def test_what_is_not_in_force_does_not_exist(client, rh, ana):
    unasked = document(ana, "Alta IMSS", is_requested=False)
    retired = document(ana, DocumentType.objects.create(name="Viejo", is_active=False))

    for chosen in (unasked, retired):
        assert choose(client, chosen).status_code == 404


@pytest.mark.parametrize("role", ["Jefe", "Empleado"])
def test_without_the_permission_it_is_denied_also_for_the_own_one(client, role):
    user = account("persona", role)
    own = employee("0001", user=user)
    client.force_login(user)

    assert choose(client, document(own)).status_code == 403


def test_it_only_reads_and_needs_a_session(client, ana):
    chosen = document(ana)

    assert client.get(address(chosen))["Location"].startswith("/cuenta/login/")
    client.force_login(account("rh", "RH"))
    assert client.post(address(chosen)).status_code == 405


def test_the_record_page_loads_its_script_last(client, rh, ana):
    page = page_of(client.get(record_of(ana)))

    assert page.by_tag("script")[-1].attrs["src"].endswith("js/records.js")


def test_an_invalid_tab_opens_the_one_of_the_document(client, rh, ana):
    responsive = request_for(ana, "Monitor")
    client.force_login(rh)

    for query in ("", "?lista=otra"):
        address = client.get(reverse("documents:viewer", args=[responsive.pk]) + query)["Location"]
        assert params(address)["lista"] == "responsivas"
