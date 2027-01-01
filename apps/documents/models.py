"""Catálogos, solicitudes y archivos de los expedientes (data-model.md de la 007).

No importa nada de `authz`: es `authz/resources.py` quien importa de aquí.
"""

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone

from .storage import private_storage

REQUIRED = "Este campo es obligatorio."


def _disk_name(folder, extension):
    # Ni el nombre de la persona ni el del original llegan al disco (research R6).
    return f"{folder}/{uuid.uuid4().hex}.{extension}"


def file_path(instance, filename):
    # La extensión sale del formato, que se comprobó en el contenido; no del nombre recibido.
    return _disk_name("documents", instance.format.lower())


def thumbnail_path(instance, filename):
    return _disk_name("documents", "jpg")


def template_path(instance, filename):
    return _disk_name("templates", "pdf")


def _clean_name(record, field, message, errors):
    """Recorta el nombre y comprueba que no falte ni se repita, como los catálogos de `org`."""
    value = (getattr(record, field) or "").strip()
    setattr(record, field, value)
    if not value:
        errors[field] = REQUIRED
    elif type(record).objects.filter(**{f"{field}__iexact": value}).exclude(pk=record.pk).exists():
        errors[field] = message


class DocumentType(models.Model):
    # Por esta clave se reconoce la foto: TI puede renombrarla (research R15).
    PHOTO_KEY = "photo"

    name = models.CharField("nombre", max_length=120)
    position = models.PositiveIntegerField("orden", default=0)
    checked_by_default = models.BooleanField("marcado en el alta", default=False)
    is_active = models.BooleanField("activo", default=True)
    key = models.CharField(
        "clave", max_length=20, unique=True, null=True, blank=True, editable=False
    )

    class Meta:
        db_table = "document_types"
        verbose_name = "documento"
        verbose_name_plural = "documentos"
        ordering = ["position", "name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="uniq_document_types_name_ci"),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.name = (self.name or "").strip()
        self.key = self.key or None  # sin clave es NULL: el único admite varios vacíos
        super().save(*args, **kwargs)

    def clean(self):
        errors = {}
        _clean_name(self, "name", "Ya existe un documento con ese nombre.", errors)
        if errors:
            raise ValidationError(errors)


class EquipmentType(models.Model):
    name = models.CharField("nombre", max_length=60)
    responsive_name = models.CharField("nombre de la responsiva", max_length=120)
    position = models.PositiveIntegerField("orden", default=0)
    is_active = models.BooleanField("activo", default=True)
    template = models.FileField(
        "plantilla", storage=private_storage, upload_to=template_path, blank=True
    )
    template_uploaded_at = models.DateTimeField("plantilla subida el", null=True, blank=True)
    template_uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="plantilla subida por",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        db_table = "equipment_types"
        verbose_name = "tipo de equipo"
        verbose_name_plural = "tipos de equipo"
        ordering = ["position", "name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="uniq_equipment_types_name_ci"),
            models.UniqueConstraint(
                Lower("responsive_name"), name="uniq_equipment_types_responsive_ci"
            ),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.name = (self.name or "").strip()
        self.responsive_name = (self.responsive_name or "").strip()
        super().save(*args, **kwargs)

    def clean(self):
        errors = {}
        _clean_name(self, "name", "Ya existe un tipo de equipo con ese nombre.", errors)
        _clean_name(self, "responsive_name", "Ya existe una responsiva con ese nombre.", errors)
        if errors:
            raise ValidationError(errors)


class StoredFile(models.Model):
    """Un archivo guardado. No se modifica: se crea y se borra."""

    class Format(models.TextChoices):
        PDF = "PDF", "PDF"
        JPG = "JPG", "JPG"
        PNG = "PNG", "PNG"

    file = models.FileField("archivo", storage=private_storage, upload_to=file_path)
    thumbnail = models.FileField(
        "miniatura", storage=private_storage, upload_to=thumbnail_path, blank=True
    )
    format = models.CharField("formato", max_length=3, choices=Format.choices)
    size = models.PositiveIntegerField("tamaño en bytes")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="subido por",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    uploaded_at = models.DateTimeField("subido el", default=timezone.now)

    class Meta:
        db_table = "stored_files"
        verbose_name = "archivo"
        verbose_name_plural = "archivos"

    def __str__(self):
        return self.file.name


class DocumentRequest(models.Model):
    """Lo que se le pide a un empleado: un documento personal o una responsiva."""

    employee = models.ForeignKey(
        "employees.Employee",
        verbose_name="empleado",
        on_delete=models.PROTECT,
        related_name="document_requests",
    )
    document_type = models.ForeignKey(
        DocumentType,
        verbose_name="documento",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="requests",
    )
    equipment_type = models.ForeignKey(
        EquipmentType,
        verbose_name="tipo de equipo",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="requests",
    )
    is_requested = models.BooleanField("solicitado", default=True)
    current_file = models.OneToOneField(
        StoredFile,
        verbose_name="archivo actual",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="current_of",
    )
    previous_file = models.OneToOneField(
        StoredFile,
        verbose_name="versión anterior",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="previous_of",
    )

    class Meta:
        db_table = "document_requests"
        verbose_name = "solicitud"
        verbose_name_plural = "solicitudes"
        constraints = [
            models.CheckConstraint(
                condition=Q(document_type__isnull=False, equipment_type__isnull=True)
                | Q(document_type__isnull=True, equipment_type__isnull=False),
                name="document_requests_one_type",
            ),
            # Borrar la versión anterior se llevaría la actual.
            models.CheckConstraint(
                condition=~Q(current_file=F("previous_file")),
                name="document_requests_two_files",
            ),
            models.UniqueConstraint(
                fields=["employee", "document_type"], name="uniq_request_document"
            ),
            models.UniqueConstraint(
                fields=["employee", "equipment_type"], name="uniq_request_equipment"
            ),
        ]
        indexes = [
            models.Index(fields=["employee", "is_requested"], name="requests_employee_idx"),
        ]

    def __str__(self):
        return f"{self.employee}: {self.document_type or self.equipment_type}"

    @property
    def name(self):
        """Como se llama en el expediente: el documento, o la responsiva del equipo."""
        if self.document_type_id:
            return self.document_type.name
        return self.equipment_type.responsive_name
