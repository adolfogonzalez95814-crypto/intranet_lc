"""Pide los documentos marcados de inicio a todos los empleados, activos o no (spec 007, FR-037).

La reversa borra las solicitudes, pero si alguna tiene o tuvo un archivo se detiene sin borrar nada.
"""

from django.db import migrations
from django.db.migrations.exceptions import IrreversibleError
from django.db.models import Q


def load(apps, schema_editor):
    db = schema_editor.connection.alias
    Employee = apps.get_model("employees", "Employee")
    DocumentType = apps.get_model("documents", "DocumentType")
    DocumentRequest = apps.get_model("documents", "DocumentRequest")
    types = list(
        DocumentType.objects.using(db)
        .filter(checked_by_default=True, is_active=True)
        .values_list("pk", flat=True)
    )
    # Lo ya solicitado, o desmarcado después, se queda como está.
    existing = set(
        DocumentRequest.objects.using(db)
        .filter(document_type__in=types)
        .values_list("employee_id", "document_type_id")
    )
    DocumentRequest.objects.using(db).bulk_create(
        (
            DocumentRequest(employee_id=employee, document_type_id=kind)
            for employee in Employee.objects.using(db).values_list("pk", flat=True)
            for kind in types
            if (employee, kind) not in existing
        ),
        batch_size=1000,
    )


def unload(apps, schema_editor):
    db = schema_editor.connection.alias
    requests = apps.get_model("documents", "DocumentRequest").objects.using(db)
    # Se comprueba antes de borrar. Una versión anterior también es un archivo.
    if requests.filter(Q(current_file__isnull=False) | Q(previous_file__isnull=False)).exists():
        raise IrreversibleError(
            "Hay solicitudes que tienen archivos: no se borró ninguna. Revíselos antes de revertir."
        )
    requests.all().delete()


class Migration(migrations.Migration):
    dependencies = [
        ("documents", "0002_initial_catalogs"),
        ("employees", "0001_initial"),
    ]

    operations = [migrations.RunPython(load, unload)]
