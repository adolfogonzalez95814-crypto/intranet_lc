"""Datos ficticios compartidos por las pruebas de los expedientes."""

from datetime import UTC, datetime

from django.core.files.base import ContentFile

from apps.documents.models import DocumentRequest, DocumentType, EquipmentType, StoredFile

UPLOADED_AT = datetime(2027, 1, 5, 18, 0, tzinfo=UTC)


def stored_file(format="PDF", uploaded_at=UPLOADED_AT):
    """Solo el registro: las pantallas de lista no abren el archivo."""
    name = f"documents/{StoredFile.objects.count()}.{format.lower()}"
    return StoredFile.objects.create(file=name, format=format, size=1, uploaded_at=uploaded_at)


def saved_file(content, format="PDF"):
    """Un archivo de verdad, en la carpeta temporal de las pruebas."""
    file = ContentFile(content, name="original.bin")
    return StoredFile.objects.create(file=file, format=format, size=len(content))


def request_for(person, kind, **extra):
    """Solicita a `person` un documento o un equipo del catálogo, dado por nombre o registro."""
    if isinstance(kind, str):
        kind = DocumentType.objects.filter(name=kind).first() or EquipmentType.objects.get(
            name=kind
        )
    field = "document_type" if isinstance(kind, DocumentType) else "equipment_type"
    return DocumentRequest.objects.create(employee=person, **{field: kind}, **extra)
