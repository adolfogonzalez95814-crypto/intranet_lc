"""Lecturas del expediente (spec 007, US1: FR-003, FR-004, FR-022)."""

import pytest

from apps.documents import selectors
from apps.documents.models import DocumentType, EquipmentType
from apps.documents.tests.helpers import request_for, stored_file
from apps.employees.tests.helpers import account, employee

pytestmark = pytest.mark.django_db


def names(person, tab="personales", **filters):
    return [row.name for row in selectors.record_list(person, tab=tab, **filters)]


def test_each_tab_lists_what_is_in_force_in_catalog_order():
    person, other = employee("0001"), employee("0002")
    # Se piden al revés del orden del catálogo.
    for kind in ("Copia INE", "Alta IMSS", "Monitor", "Celular"):
        request_for(person, kind)
    request_for(person, "Copia CURP", is_requested=False)
    retired = DocumentType.objects.create(name="Retirado", is_active=False)
    request_for(person, retired)
    gone = EquipmentType.objects.create(name="Radio", responsive_name="FO - radio", is_active=False)
    request_for(person, gone)
    request_for(other, "Contrato Laboral")

    assert names(person) == ["Alta IMSS", "Copia INE"]
    # La responsiva se nombra por su responsiva, no por el equipo.
    assert names(person, "responsivas") == ["FO-RSC-18 - celulares", "FO-RSC-18 - monitor"]


def test_search_ignores_case_and_accents_and_the_status_filter_combines():
    person = employee("0001")
    request_for(person, "Acta de nacimiento original", current_file=stored_file())
    request_for(person, "Acta de nacimiento copia")
    request_for(person, "Número de Seguridad Social")
    request_for(person, "Monitor")

    both = ["Acta de nacimiento original", "Acta de nacimiento copia"]
    assert names(person, q="acta") == names(person, q="ACTA") == both
    assert names(person, q="numero") == ["Número de Seguridad Social"]
    # Cada palabra debe estar, como en el directorio.
    assert names(person, q="copia acta") == ["Acta de nacimiento copia"]
    assert names(person, q="acta", status="subido") == ["Acta de nacimiento original"]
    assert names(person, status="pendiente") == [
        "Acta de nacimiento copia",
        "Número de Seguridad Social",
    ]
    assert names(person, "responsivas", q="monitor") == ["FO-RSC-18 - monitor"]
    assert names(person, "responsivas", status="subido") == []


def test_a_request_by_id_only_if_in_force_and_of_a_visible_employee():
    rh, reader = account("rh", "RH"), account("lector", "Empleado")
    person, leaver = employee("0001"), employee("0002", is_active=False)
    asked = request_for(person, "Copia INE")
    unasked = request_for(person, "Alta IMSS", is_requested=False)
    retired = request_for(person, DocumentType.objects.create(name="Viejo", is_active=False))
    gone = request_for(leaver, "Monitor")

    assert selectors.request_in_force(rh, asked.pk) == asked
    assert selectors.request_in_force(rh, unasked.pk) is None
    assert selectors.request_in_force(rh, retired.pk) is None
    assert selectors.request_in_force(rh, gone.pk) == gone
    assert selectors.request_in_force(reader, gone.pk) is None


@pytest.mark.parametrize("rows", [1, 27])
def test_the_list_takes_one_query(django_assert_num_queries, rows):
    person = employee("0001")
    for kind in DocumentType.objects.all()[:rows]:
        request_for(person, kind, current_file=stored_file())

    with django_assert_num_queries(1):
        found = [
            (row.name, row.current_file.format, row.current_file.uploaded_at)
            for row in selectors.record_list(person, tab="personales")
        ]

    assert len(found) == rows
