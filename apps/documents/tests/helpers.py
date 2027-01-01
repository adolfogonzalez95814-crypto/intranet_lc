"""Datos ficticios compartidos por las pruebas de los expedientes."""

from datetime import UTC, datetime

from django.core.files.base import ContentFile

from apps.authz.models import Permission, Role, RolePermission
from apps.authz.services import sync_catalog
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


def assert_disk_matches_database(folder):
    """En disco están exactamente los archivos que señala la base, y no sobra ningún registro."""
    rows = list(StoredFile.objects.all())
    referenced = set()
    for current, previous in DocumentRequest.objects.values_list("current_file", "previous_file"):
        referenced |= {current, previous} - {None}
    assert {row.pk for row in rows} == referenced
    expected = {name for row in rows for name in (row.file.name, row.thumbnail.name) if name}
    found = {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}
    assert found == expected


def seed_rh_role():
    """Para las pruebas con transacciones reales: su vaciado borra los roles sembrados."""
    Role.objects.get_or_create(system_key=Role.BASE, defaults={"name": "Empleado"})
    Role.objects.get_or_create(system_key=Role.IT, defaults={"name": "TI"})
    role, _ = Role.objects.get_or_create(name="RH")
    sync_catalog()
    RolePermission.objects.get_or_create(
        role=role,
        permission=Permission.objects.get(code="documents.manage"),
        defaults={"scope": "all"},
    )
