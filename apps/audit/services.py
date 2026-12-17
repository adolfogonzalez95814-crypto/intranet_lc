from .models import AuditLog


def log_event(user, action, entity, entity_id="", result="ALLOW", data=None):
    """Única vía de escritura de la auditoría. `data` nunca debe llevar contraseñas."""
    if result not in AuditLog.Result.values:
        raise ValueError(f"Resultado de auditoría inválido: {result!r}.")
    return AuditLog.objects.create(
        user=user,
        action=action,
        entity=entity,
        entity_id=str(entity_id),
        result=result,
        data=data or {},
    )


def _audit_value(value):
    """Valor serializable en JSON: FK como {"id", "label"}, fechas en ISO 8601."""
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if hasattr(value, "pk"):
        return {"id": value.pk, "label": str(value)}
    return str(value)


def audit_values(instance, fields):
    """Valores de `fields` de `instance` en el formato de auditoría (data-model.md § Auditoría)."""
    return {field: _audit_value(getattr(instance, field)) for field in fields}


def audit_changes(before, after):
    """Diferencias entre dos resultados de `audit_values`; sin cambios devuelve `{}`."""
    return {
        field: {"old": before.get(field), "new": new}
        for field, new in after.items()
        if before.get(field) != new
    }
