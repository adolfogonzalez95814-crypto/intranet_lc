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
