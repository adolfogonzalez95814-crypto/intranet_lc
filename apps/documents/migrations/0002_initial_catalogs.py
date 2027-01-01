"""Documentos y tipos de equipo con los que arranca el sistema (spec 007, FR-035 y FR-036).

Cada catálogo se carga solo si está vacío: repetirla no duplica ni revive lo que TI haya
renombrado. La reversa no borra nada, porque TI pudo ajustarlos y subir plantillas.
"""

from django.db import migrations

# (nombre, marcado en el alta), en el orden en que se muestran.
DOCUMENTS = [
    ("Solicitud de reclutamiento", True),
    ("Alta IMSS", True),
    ("Contrato Laboral", True),
    ("Acta de nacimiento original", True),
    ("Acta de nacimiento copia", True),
    ("Copia INE", True),
    ("Copia CURP", True),
    ("Copia de comprobante de domicilio", True),
    ("Constancia de último grado de estudios", True),
    ("Número de Seguridad Social", True),
    ("Foto personal", True),
    ("Copias de cartas de recomendación", True),
    ("Formato de Datos Generales", True),
    ("Evaluación Integritest", True),
    ("Reporte Psicotest", True),
    ("Carta de Aceptación Código de Conducta y Ética", True),
    ("Convenio de Confidencialidad", True),
    ("Programa de Entrenamiento", True),
    ("Examen médico", True),
    ("CV o Solicitud de empleo", True),
    ("CSF (Constancia de Situación Fiscal)", True),
    ("Antecedentes NO PENALES", True),
    ("Referencias Laborales", True),
    ("Carta Laboral", False),
    ("Carta NO INFONAVIT", False),
    ("Manual UPS", False),
    ("Contrato Crítico", False),
]
PHOTO = "Foto personal"  # su clave la reconoce aunque TI la renombre

# (nombre, nombre de su responsiva)
EQUIPMENT = [
    ("Computadora / laptop", "FO-RSC-18 - laptop"),
    ("Celular", "FO-RSC-18 - celulares"),
    ("Monitor", "FO-RSC-18 - monitor"),
]


def load(apps, schema_editor):
    db = schema_editor.connection.alias
    DocumentType = apps.get_model("documents", "DocumentType")
    EquipmentType = apps.get_model("documents", "EquipmentType")
    if not DocumentType.objects.using(db).exists():
        DocumentType.objects.using(db).bulk_create(
            DocumentType(
                name=name,
                position=position,
                checked_by_default=checked,
                key="photo" if name == PHOTO else None,
            )
            for position, (name, checked) in enumerate(DOCUMENTS, start=1)
        )
    if not EquipmentType.objects.using(db).exists():
        EquipmentType.objects.using(db).bulk_create(
            EquipmentType(name=name, responsive_name=responsive, position=position)
            for position, (name, responsive) in enumerate(EQUIPMENT, start=1)
        )


class Migration(migrations.Migration):
    dependencies = [("documents", "0001_initial")]

    operations = [migrations.RunPython(load, migrations.RunPython.noop)]
