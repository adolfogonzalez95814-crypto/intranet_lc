"""Lecturas de los expedientes (research R2: el permiso se decide sobre el empleado)."""

import logging

from django.db.models import Q

from apps.employees.selectors import visible_employees

from .models import DocumentRequest

logger = logging.getLogger(__name__)

# Las pestañas, como viajan en la dirección. La primera es la inicial.
PERSONAL = "personales"
RESPONSIVE = "responsivas"

UPLOADED = "subido"
PENDING = "pendiente"

# Por pestaña: el catálogo y el campo que da el nombre (el de `DocumentRequest.name`).
TAB_FIELDS = {
    PERSONAL: ("document_type", "name"),
    RESPONSIVE: ("equipment_type", "responsive_name"),
}

# Vigente: solicitado y con su tipo activo (data-model.md).
IN_FORCE = Q(is_requested=True) & (
    Q(document_type__is_active=True) | Q(equipment_type__is_active=True)
)

RELATED = ("document_type", "equipment_type", "current_file")


def record_list(employee, *, tab, q="", status=""):
    """Lo solicitado y vigente de una pestaña del expediente, en el orden del catálogo."""
    catalog, name = TAB_FIELDS[tab]
    requests = DocumentRequest.objects.filter(
        IN_FORCE, employee=employee, **{f"{catalog}__isnull": False}
    )
    # Por palabras, como el directorio. Mayúsculas y acentos los ignora la intercalación de MySQL.
    for word in q.split():
        requests = requests.filter(**{f"{catalog}__{name}__icontains": word})
    if status:
        requests = requests.filter(current_file__isnull=status == PENDING)
    return requests.select_related(*RELATED).order_by(
        f"{catalog}__position", f"{catalog}__{name}", "pk"
    )


def _visible_requests(user, pk):
    return DocumentRequest.objects.filter(
        pk=pk, employee__in=visible_employees(user)
    ).select_related("employee", *RELATED)


def request_in_force(user, pk):
    """La solicitud `pk` si está vigente y `user` puede ver a su empleado; si no, `None`.

    No comprueba `documents.view`: eso lo hace quien la pide, sobre `solicitud.employee`.
    """
    return _visible_requests(user, pk).filter(IN_FORCE).first()


def visible_request(user, pk):
    """Como `request_in_force`, esté vigente o no.

    Solo para recibir el archivo de una ventana abierta antes de que se desmarcara: se guarda
    para no perderlo (spec 007, casos límite).
    """
    return _visible_requests(user, pk).first()


def file_is_available(stored):
    """Si el archivo sigue en el disco, para avisarlo antes de que el visor lo pida."""
    try:
        return stored.file.storage.exists(stored.file.name)
    except OSError:
        logger.exception("No se pudo comprobar el archivo %s", stored.file.name)
        return False


def open_file(stored):
    """El archivo abierto para leerlo en trozos; `None` si no se puede abrir en el disco."""
    try:
        return stored.file.storage.open(stored.file.name, "rb")
    except OSError:
        # El nombre en disco es un UUID: no lleva datos de la persona y TI puede buscarlo.
        logger.exception("No se pudo abrir el archivo %s", stored.file.name)
        return None
