from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """Registro de auditoría. Solo se escribe con `services.log_event`."""

    class Result(models.TextChoices):
        ALLOW = "ALLOW", "ALLOW"
        DENY = "DENY", "DENY"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name="usuario",
    )
    action = models.CharField("acción", max_length=64, db_index=True)
    entity = models.CharField("entidad", max_length=64)
    entity_id = models.CharField("clave", max_length=64, blank=True)
    result = models.CharField("resultado", max_length=8, choices=Result.choices)
    data = models.JSONField("datos", default=dict)
    created_at = models.DateTimeField("fecha", auto_now_add=True, db_index=True)

    class Meta:
        db_table = "audit_log"
        verbose_name = "registro de auditoría"
        verbose_name_plural = "registros de auditoría"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.action} {self.entity}:{self.entity_id} {self.result}"
