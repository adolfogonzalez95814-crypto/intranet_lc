"""Escrituras de los expedientes. El permiso lo comprueba quien llama."""

from apps.audit.services import audit_values, log_event


def document_audit_data(document, **extra):
    """Lo que guarda la auditoría de una solicitud (data-model.md): de quién, cuál y lo propio de
    cada acción. Nunca el contenido ni el nombre original del archivo."""
    return {
        **audit_values(document, ["employee"]),
        "document": {"id": document.pk, "label": document.name},
        **extra,
    }


def record_download(user, document):
    """Se llama antes de entregar: sin registro no hay descarga (research R14)."""
    log_event(
        user,
        "documents.download",
        "document",
        document.pk,
        data=document_audit_data(document, format=document.current_file.format),
    )
