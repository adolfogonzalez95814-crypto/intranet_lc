"""Modelos del expediente (data-model.md): restricciones y nombres en disco."""

import re
from datetime import date
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from apps.documents.models import DocumentRequest, DocumentType, EquipmentType, StoredFile
from apps.employees.models import Employee

pytestmark = pytest.mark.django_db

# Nombres propios de las pruebas: los del catálogo real ya vienen cargados.
DOCUMENT = "Documento de prueba"
EQUIPMENT = "Equipo de prueba"


def person(number):
    return Employee.objects.create(
        employee_number=number,
        first_name="Ana",
        last_name="López",
        position="Puesto",
        email=f"{number}@lopezcastro.test",
        phone="555",
        birth_date=date(1990, 1, 1),
        hire_date=date(2020, 1, 1),
    )


def document(name=DOCUMENT):
    return DocumentType.objects.create(name=name)


def equipment(name=EQUIPMENT):
    return EquipmentType.objects.create(name=name, responsive_name=f"Responsiva de {name}")


def stored_file(original="Ana López INE.PDF", **extra):
    return StoredFile.objects.create(
        file=ContentFile(b"%PDF-1.4", name=original), format="PDF", size=8, **extra
    )


def refused(**fields):
    with pytest.raises(IntegrityError), transaction.atomic():
        DocumentRequest.objects.create(**fields)


def test_a_request_has_exactly_one_kind_of_type():
    ana = person("1")
    refused(employee=ana)
    refused(employee=ana, document_type=document(), equipment_type=equipment())
    assert not DocumentRequest.objects.exists()


@pytest.mark.parametrize(
    ("field", "make"), [("document_type", document), ("equipment_type", equipment)]
)
def test_one_request_per_employee_and_type(field, make):
    ana, kind = person("1"), make()
    first = DocumentRequest.objects.create(employee=ana, **{field: kind})
    refused(employee=ana, **{field: kind})
    DocumentRequest.objects.create(employee=person("2"), **{field: kind})
    assert first.is_requested and first.current_file is None and first.previous_file is None


@pytest.mark.parametrize("pointer", ["current_file", "previous_file"])
def test_a_file_belongs_to_one_request(pointer):
    ana, file = person("1"), stored_file()
    DocumentRequest.objects.create(employee=ana, document_type=document(), **{pointer: file})
    refused(employee=ana, equipment_type=equipment(), **{pointer: file})


def test_current_and_previous_are_never_the_same_file():
    file = stored_file()
    refused(employee=person("1"), document_type=document(), current_file=file, previous_file=file)


def test_what_is_in_use_cannot_be_deleted():
    ana, kind, file = person("1"), document(), stored_file()
    DocumentRequest.objects.create(employee=ana, document_type=kind, current_file=file)
    for record in (ana, kind, file):
        with pytest.raises(ProtectedError):
            record.delete()


def test_names_on_disk_are_uuids_without_the_original(private_files):
    file = stored_file(thumbnail=ContentFile(b"jpg", name="Ana.png"))
    other = stored_file()
    kind = equipment()
    kind.template = ContentFile(b"%PDF-1.4", name="FO-RSC-18 Ana.pdf")
    kind.save()
    assert re.fullmatch(r"documents/[0-9a-f]{32}\.pdf", file.file.name)
    assert re.fullmatch(r"documents/[0-9a-f]{32}\.jpg", file.thumbnail.name)
    assert re.fullmatch(r"templates/[0-9a-f]{32}\.pdf", kind.template.name)
    assert other.file.name != file.file.name
    for saved in (file.file, file.thumbnail, kind.template):
        assert Path(saved.path).is_relative_to(private_files)
        assert Path(saved.path).is_file()


@pytest.mark.parametrize(
    ("model", "field", "message"),
    [
        (DocumentType, "name", "Ya existe un documento con ese nombre."),
        (EquipmentType, "name", "Ya existe un tipo de equipo con ese nombre."),
        (EquipmentType, "responsive_name", "Ya existe una responsiva con ese nombre."),
    ],
)
def test_catalog_names_are_trimmed_and_unique_ignoring_case(model, field, message):
    fields = {"name": "Uno de prueba"}
    if model is EquipmentType:
        fields["responsive_name"] = "Responsiva uno"
    first = model.objects.create(**{**fields, field: "  Repetido de prueba "})
    assert getattr(first, field) == "Repetido de prueba"
    other = {name: f"Otro {value}" for name, value in fields.items()}
    duplicate = model(**{**other, field: "REPETIDO de prueba"})
    with pytest.raises(ValidationError) as error:
        duplicate.full_clean()
    assert error.value.message_dict[field] == [message]
    with pytest.raises(IntegrityError), transaction.atomic():
        duplicate.save()
    blank = model(**{**other, field: "   "})
    with pytest.raises(ValidationError) as error:
        blank.full_clean()
    assert field in error.value.message_dict


def test_catalog_defaults_and_order():
    last = DocumentType.objects.create(name="Zeta", position=900)
    second = DocumentType.objects.create(name="Beta", position=901, key="")
    first = DocumentType.objects.create(name="Alfa", position=901, key="")
    assert list(DocumentType.objects.filter(position__gte=900)) == [last, first, second]
    assert (first.is_active, first.checked_by_default, first.key) == (True, False, None)
    assert not DocumentType._meta.get_field("key").editable  # la consola no la cambia
