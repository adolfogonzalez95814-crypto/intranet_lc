"""Datos iniciales de los expedientes (FR-035 a FR-037, SC-010; research R15)."""

import datetime
from importlib import import_module
from types import SimpleNamespace

import pytest
from django.db import connection
from django.db.migrations.exceptions import IrreversibleError
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db(transaction=True)

TABLES = [("documents", "0001_initial")]
CATALOGS = [("documents", "0002_initial_catalogs")]
DEFAULTS = [("documents", "0003_request_defaults")]

CHECKED = [
    "Solicitud de reclutamiento",
    "Alta IMSS",
    "Contrato Laboral",
    "Acta de nacimiento original",
    "Acta de nacimiento copia",
    "Copia INE",
    "Copia CURP",
    "Copia de comprobante de domicilio",
    "Constancia de último grado de estudios",
    "Número de Seguridad Social",
    "Foto personal",
    "Copias de cartas de recomendación",
    "Formato de Datos Generales",
    "Evaluación Integritest",
    "Reporte Psicotest",
    "Carta de Aceptación Código de Conducta y Ética",
    "Convenio de Confidencialidad",
    "Programa de Entrenamiento",
    "Examen médico",
    "CV o Solicitud de empleo",
    "CSF (Constancia de Situación Fiscal)",
    "Antecedentes NO PENALES",
    "Referencias Laborales",
]
UNCHECKED = ["Carta Laboral", "Carta NO INFONAVIT", "Manual UPS", "Contrato Crítico"]
EQUIPMENT = [
    ("Computadora / laptop", "FO-RSC-18 - laptop"),
    ("Celular", "FO-RSC-18 - celulares"),
    ("Monitor", "FO-RSC-18 - monitor"),
]


def _apps(targets):
    return MigrationExecutor(connection).loader.project_state(targets).apps


def _migrate(targets):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(targets)
    return _apps(targets)


def _rows(apps, model):
    return apps.get_model("documents", model).objects


def _employee(apps, number, **extra):
    return apps.get_model("employees", "Employee").objects.create(
        employee_number=number,
        first_name="Persona",
        last_name="Prueba",
        position="Analista",
        email=f"{number}@lopezcastro.test",
        phone="555",
        birth_date=datetime.date(1990, 5, 17),
        hire_date=datetime.date(2020, 1, 6),
        **extra,
    )


@pytest.fixture
def empty():
    """Tablas recién creadas y dos empleados; al terminar vuelve a la última migración.

    Los catálogos se vacían porque la reversa de `0002` los conserva.
    """
    apps = _migrate(TABLES)
    for model in ("DocumentRequest", "StoredFile", "DocumentType", "EquipmentType"):
        _rows(apps, model).all().delete()
    _employee(apps, "activo")
    _employee(apps, "baja", is_active=False)
    yield apps
    _migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())


def _requests(apps):
    """Empleado → documentos solicitados, en el orden del catálogo."""
    rows = _rows(apps, "DocumentRequest").order_by("document_type__position")
    found = {}
    for number, name in rows.values_list("employee__employee_number", "document_type__name"):
        found.setdefault(number, []).append(name)
    return found


def _catalogs(apps):
    documents = _rows(apps, "DocumentType").order_by("position")
    equipment = _rows(apps, "EquipmentType").order_by("position")
    return (
        list(documents.values_list("name", "checked_by_default", "is_active", "key")),
        list(equipment.values_list("name", "responsive_name", "is_active", "template")),
    )


def test_initial_catalogs(empty):
    documents, equipment = _catalogs(_migrate(CATALOGS))

    assert len(documents) == 27 and len(CHECKED) == 23
    assert documents == [
        (name, name in CHECKED, True, "photo" if name == "Foto personal" else None)
        for name in CHECKED + UNCHECKED
    ]
    assert equipment == [(name, responsive, True, "") for name, responsive in EQUIPMENT]


def test_every_employee_receives_the_checked_documents_and_no_equipment(empty):
    apps = _migrate(DEFAULTS)

    assert _requests(apps) == {"activo": CHECKED, "baja": CHECKED}
    requests = _rows(apps, "DocumentRequest")
    assert not requests.filter(equipment_type__isnull=False).exists()
    assert not requests.filter(is_requested=False).exists()


def test_repeating_does_not_duplicate(empty):
    apps = _migrate(DEFAULTS)
    _rows(apps, "DocumentType").filter(name="Alta IMSS").update(name="Alta ante el IMSS")
    unchecked = _rows(apps, "DocumentRequest").filter(document_type__name="Copia INE")
    unchecked.update(is_requested=False)
    catalogs, requests = _catalogs(apps), _requests(apps)
    editor = SimpleNamespace(connection=connection)

    for name in ("0002_initial_catalogs", "0003_request_defaults"):
        import_module(f"apps.documents.migrations.{name}").load(apps, editor)

    assert _catalogs(apps) == catalogs
    assert _requests(apps) == requests
    assert unchecked.count() == 2

    back = _migrate(TABLES)

    assert not _rows(back, "DocumentRequest").exists()
    assert _catalogs(back) == catalogs  # TI pudo ajustarlos: la reversa no los toca
    again = _migrate(DEFAULTS)
    assert _catalogs(again) == catalogs
    assert _requests(again) == requests


@pytest.mark.parametrize("pointer", ["current_file", "previous_file"])
def test_the_reverse_stops_without_deleting_if_a_request_has_a_file(empty, pointer):
    apps = _migrate(DEFAULTS)
    file = _rows(apps, "StoredFile").create(file="documents/x.pdf", format="PDF", size=1)
    request = _rows(apps, "DocumentRequest").order_by("pk").last()
    setattr(request, pointer, file)
    request.save()

    with pytest.raises(IrreversibleError, match="tienen archivos"):
        _migrate(CATALOGS)

    assert _rows(apps, "DocumentRequest").count() == 2 * len(CHECKED)
    assert ("documents", "0003_request_defaults") in MigrationExecutor(
        connection
    ).loader.applied_migrations
