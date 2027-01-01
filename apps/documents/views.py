import re
import unicodedata

from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_safe

from apps.authz.authorize import require
from apps.authz.decorators import require_perm
from apps.employees.selectors import visible_employees

from . import selectors, services
from .forms import STATUS_CHOICES, TAB_CHOICES, RecordFilterForm, record_query

# Texto de una pestaña sin nada solicitado, y el `data-ui` de cada una.
TAB_TEXTS = {
    selectors.PERSONAL: ("personal-tab", "No hay documentos solicitados."),
    selectors.RESPONSIVE: ("responsive-tab", "No hay equipos asignados."),
}

# Por el formato guardado, que salió del contenido; nunca se adivina por el nombre.
CONTENT_TYPES = {"PDF": "application/pdf", "JPG": "image/jpeg", "PNG": "image/png"}


def _empty_text(employee, tab, filtered):
    # Con filtros puestos hay que saber si escondieron algo o si no había nada.
    if filtered and selectors.record_list(employee, tab=tab).exists():
        return "No se encontraron documentos con esos filtros."
    return TAB_TEXTS[tab][1]


@require_safe
@require_perm("documents.view")
# Como el directorio: la misma dirección responde página o parcial, y lleva datos personales.
@never_cache
def record(request, employee_pk):
    """Expediente de un empleado (spec 007, US1)."""
    employee = get_object_or_404(visible_employees(request.user), pk=employee_pk)
    require(request.user, "documents.view", employee)

    filters = RecordFilterForm(request.GET).effective()
    tab, q, status = filters["tab"], filters["q"], filters["status"]
    # El documento abierto puede ser de cualquiera de las dos pestañas, pero solo de este empleado.
    opened = None
    if filters["document"]:
        found = selectors.request_in_force(request.user, filters["document"])
        if found is not None and found.employee_id == employee.pk:
            opened = found.pk

    rows = list(selectors.record_list(employee, tab=tab, q=q, status=status))
    values = {"q": q, "estado": status, "documento": opened}
    context = {
        "employee": employee,
        "url": reverse("documents:record", args=[employee.pk]),
        "tab": tab,
        "tabs": [
            {
                "value": value,
                "label": label,
                "ui": TAB_TEXTS[value][0],
                "query": record_query(lista=value, **values),
            }
            for value, label in TAB_CHOICES
        ],
        "q": q,
        "status": status,
        "status_choices": STATUS_CHOICES,
        "opened": opened,
        "rows": rows,
        "empty_text": None if rows else _empty_text(employee, tab, bool(q or status)),
        "row_query": record_query(lista=tab, q=q, estado=status),
        "reset_query": record_query(lista=tab, documento=opened),
    }
    partial = request.headers.get("HX-Request")
    template = "documents/_lista.html" if partial else "documents/expediente.html"
    return render(request, template, context)


def _requested_file(request, pk):
    """La solicitud vigente y con archivo que `request.user` puede ver; si no, 404 o 403."""
    document = selectors.request_in_force(request.user, pk)
    if document is None:
        raise Http404
    require(request.user, "documents.view", document.employee)
    if document.current_file is None:
        raise Http404
    return document


def _download_name(document):
    """ "Copia INE - 1024.pdf": lo arma el sistema, sin lo que un nombre de archivo no admite."""
    name = f"{document.name} - {document.employee.employee_number}"
    # Primero los saltos y tabuladores, que son espacios; después los demás caracteres de control.
    name = re.sub(r"[/\\]", "-", " ".join(name.split()))
    name = "".join(c for c in name if c not in '<>:"|?*' and unicodedata.category(c)[0] != "C")
    return f"{' '.join(name.split()).strip('. ')}.{document.current_file.format.lower()}"


def _lost_file(request):
    response = render(request, "documents/archivo_no_disponible.html", status=404)
    response["Cache-Control"] = "private, no-store"
    return response


def _file_response(document, handle, *, attachment):
    """El archivo en trozos, con el tipo guardado y el nombre que pone el sistema (research R7)."""
    response = FileResponse(
        handle,
        as_attachment=attachment,
        filename=_download_name(document),
        content_type=CONTENT_TYPES[document.current_file.format],
    )
    response["Cache-Control"] = "private, no-store"
    return response


@require_safe
@require_perm("documents.view")
def view_file(request, pk):
    """El archivo actual, para el visor. Verlo no se registra (FR-042)."""
    document = _requested_file(request, pk)
    handle = selectors.open_file(document.current_file)
    if handle is None:
        return _lost_file(request)
    response = _file_response(document, handle, attachment=False)
    # Solo el archivo se puede mostrar dentro de la intranet; lo demás sigue en `DENY`.
    response["X-Frame-Options"] = "SAMEORIGIN"
    return response


# Solo GET: un HEAD no entrega nada y no debe dejar registro de descarga.
@require_GET
@require_perm("documents.view")
def download(request, pk):
    """Descarga del archivo actual: permiso, archivo, registro y entrega, en ese orden."""
    document = _requested_file(request, pk)
    handle = selectors.open_file(document.current_file)
    if handle is None:
        return _lost_file(request)
    try:
        services.record_download(request.user, document)
    except Exception:
        handle.close()
        raise
    return _file_response(document, handle, attachment=True)
