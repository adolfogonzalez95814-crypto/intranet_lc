import re
import unicodedata

from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_safe

from apps.authz.authorize import require
from apps.authz.decorators import require_perm
from apps.core.windows import saved
from apps.employees.forms import back_to_directory
from apps.employees.selectors import visible_employees

from . import selectors, services
from .forms import (
    STATUS_CHOICES,
    TAB_CHOICES,
    RecordFilterForm,
    SeenForm,
    UploadForm,
    record_query,
)
from .models import DocumentType

# Texto de una pestaña sin nada solicitado, y el `data-ui` de cada una.
TAB_TEXTS = {
    selectors.PERSONAL: ("personal-tab", "No hay documentos solicitados."),
    selectors.RESPONSIVE: ("responsive-tab", "No hay equipos asignados."),
}

# Hace que la pantalla del expediente vuelva a pedir el visor y la lista.
CHANGED_EVENT = "documents-changed"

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
    # El documento abierto puede ser de cualquiera de las dos pestañas, pero solo de este empleado.
    document = None
    if filters["document"]:
        found = selectors.request_in_force(request.user, filters["document"])
        if found is not None and found.employee_id == employee.pk:
            document = found

    context = _record_context(employee, filters, document, _way_back(request))
    # Un solo parcial, y cada control toma su parte (ARQUITECTURA.md §9.1).
    partial = request.headers.get("HX-Request")
    template = "documents/_respuesta_visor.html" if partial else "documents/expediente.html"
    return render(request, template, context)


def _way_back(request):
    """Los filtros del directorio que viajan en `volver`, ya comprobados (research R9)."""
    return back_to_directory(request.GET.getlist("volver"), user=request.user)


def _record_context(employee, filters, document, back):
    """Lo que pintan la lista, las pestañas y el visor con esos filtros y ese documento abierto."""
    tab, q, status = filters["tab"], filters["q"], filters["status"]
    opened = document.pk if document else None
    rows = list(selectors.record_list(employee, tab=tab, q=q, status=status))
    values = {"q": q, "estado": status, "documento": opened, "volver": back}
    stored = document.current_file if document else None
    return {
        "employee": employee,
        "url": reverse("documents:record", args=[employee.pk]),
        "tab": tab,
        "tabs": [
            {
                "value": value,
                "label": label,
                "ui": TAB_TEXTS[value][0],
                "query": record_query(lista=value, **values),
                "hx_query": record_query(lista=value, volver=back),
            }
            for value, label in TAB_CHOICES
        ],
        "q": q,
        "status": status,
        "status_choices": STATUS_CHOICES,
        "opened": opened,
        "rows": rows,
        "empty_text": None if rows else _empty_text(employee, tab, bool(q or status)),
        "row_query": record_query(lista=tab, q=q, estado=status, volver=back),
        "reset_query": record_query(lista=tab, documento=opened, volver=back),
        "back": back,
        # Lo que agrega `volver` a las direcciones que pide HTMX sin él en sus campos.
        "back_query": record_query(volver=back),
        "document": document,
        "lost": stored is not None and not selectors.file_is_available(stored),
    }


@require_safe
@require_perm("documents.view")
@never_cache
def viewer(request, pk):
    """El documento elegido en el visor, con la lista que lo marca (spec 007, US1)."""
    document = _visible_request(request, pk)
    employee = document.employee
    filters = RecordFilterForm(request.GET).effective()
    # Sin una pestaña válida en la dirección, la del documento.
    if request.GET.get("lista") not in selectors.TAB_FIELDS:
        filters["tab"] = selectors.PERSONAL if document.document_type_id else selectors.RESPONSIVE
    back = _way_back(request)
    query = record_query(
        lista=filters["tab"],
        q=filters["q"],
        estado=filters["status"],
        documento=document.pk,
        volver=back,
    )
    address = f"{reverse('documents:record', args=[employee.pk])}?{query}"
    if not request.headers.get("HX-Request"):
        return redirect(address)

    context = _record_context(employee, filters, document, back)
    response = render(request, "documents/_respuesta_visor.html", context)
    # La del expediente, no la del visor: así recargar o volver a entrar conserva lo que se veía.
    response["HX-Replace-Url"] = address
    return response


def _visible_request(request, pk):
    """La solicitud vigente que `request.user` puede ver; si no, 404 o 403."""
    document = selectors.request_in_force(request.user, pk)
    if document is None:
        raise Http404
    require(request.user, "documents.view", document.employee)
    return document


def _requested_file(request, pk):
    """Como `_visible_request`, y además con archivo actual."""
    document = _visible_request(request, pk)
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


def _versions_notice(document):
    """Lo que le pasa a lo guardado cuando el actual deja de serlo; sin actual no se pierde nada."""
    if document.current_file is None:
        return []
    notice = ["El archivo actual se guardará como versión anterior."]
    if document.previous_file_id:
        notice.append("La versión anterior que estaba guardada se borrará definitivamente.")
    return notice


def _window_document(request, pk):
    """La solicitud sobre la que actúa una ventana, ya comprobado el permiso."""
    # Al enviar se admite la que dejó de estar vigente con la ventana abierta: el servicio decide.
    post = request.method == "POST"
    find = selectors.visible_request if post else selectors.request_in_force
    document = find(request.user, pk)
    if document is None:
        raise Http404
    require(request.user, "documents.manage", document.employee)
    return document


def _back_to_record(document):
    """Las ventanas no tienen página propia."""
    address = reverse("documents:record", args=[document.employee_id])
    return redirect(f"{address}?{record_query(documento=document.pk)}")


def _named(document):
    """ "Copia INE de Ana López (1024)"."""
    employee = document.employee
    return (
        f"{document.name} de {employee.first_name} {employee.last_name} "
        f"({employee.employee_number})"
    )


def _window(request, template, context, conflict=None):
    """Dibuja la ventana; con `conflict` solo explica por qué no se guardó."""
    response = render(request, template, {**context, "conflict": conflict})
    if conflict:
        # Sin reintento: la pantalla se vuelve a pedir para que se mire lo que hay ahora.
        response["HX-Trigger-After-Swap"] = CHANGED_EVENT
    return response


def _stale_view(request, document):
    """El aviso, si el visor desde el que se abre la ventana ya no muestra el archivo actual.

    La versión a la vista es la del visor, no la que haya al abrir la ventana: si no, se
    reemplazaría o eliminaría un archivo que la persona nunca vio (FR-014).
    """
    if SeenForm(request.GET).seen() != document.current_file_id:
        return services.CHANGED_MEANWHILE
    return None


def _upload_window(request, document, form, conflict=None):
    context = {
        "form": form,
        "action": reverse("documents:upload", args=[document.pk]),
        "consequences": _versions_notice(document),
        "title": "Subir Documento",
        "icon": "upload_file",
        "description": _named(document),
    }
    return _window(request, "documents/_subir.html", context, conflict)


@require_perm("documents.manage")
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def upload(request, pk):
    """Ventana para subir o reemplazar el archivo de un documento (spec 007, US2)."""
    document = _window_document(request, pk)
    if not request.headers.get("HX-Request"):
        return _back_to_record(document)

    kind = document.document_type
    photo = kind is not None and kind.key == DocumentType.PHOTO_KEY
    if request.method != "POST":
        form = UploadForm(initial={"visto": document.current_file_id}, photo=photo)
        return _upload_window(request, document, form, conflict=_stale_view(request, document))

    form = UploadForm(request.POST, request.FILES, photo=photo)
    if not form.is_valid():
        return _upload_window(request, document, form)
    file, seen = form.cleaned_data["archivo"], form.seen()
    try:
        services.store_file(request.user, document, file, seen=seen)
    except ValidationError as error:
        if getattr(error, "code", None) != services.CHANGED:
            form.add_error("archivo", error)
            return _upload_window(request, document, form)
        return _upload_window(request, document, form, conflict=error.message)
    return saved(request, "Documento guardado.", CHANGED_EVENT)


def _delete_window(request, document, conflict=None):
    employee = document.employee
    context = {
        "form": SeenForm(initial={"visto": document.current_file_id}),
        "action": reverse("documents:delete", args=[document.pk]),
        "question": (
            f'¿Eliminar "{document.name}" de {employee.first_name} {employee.last_name} '
            f"({employee.employee_number})?"
        ),
        "consequences": ["Quedará como pendiente de subir.", *_versions_notice(document)],
        "title": "Eliminar Documento",
        "icon": "delete",
        # Si ya no se puede eliminar, basta con decir de qué documento se trataba.
        "description": (
            _named(document) if conflict else "Revise las consecuencias antes de confirmar."
        ),
    }
    return _window(request, "documents/_eliminar.html", context, conflict)


@require_perm("documents.manage")
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def delete(request, pk):
    """Ventana de confirmación para eliminar el archivo actual (spec 007, US2)."""
    document = _window_document(request, pk)
    if not request.headers.get("HX-Request"):
        return _back_to_record(document)

    if request.method != "POST":
        conflict = _stale_view(request, document)
        # El botón está apagado en un pendiente: si no hay archivo es que cambió mientras tanto.
        if document.current_file is None:
            conflict = services.CHANGED_MEANWHILE
        return _delete_window(request, document, conflict=conflict)
    try:
        services.delete_file(request.user, document, seen=SeenForm(request.POST).seen())
    except ValidationError as error:
        return _delete_window(request, document, conflict=error.message)
    return saved(request, "Documento eliminado.", CHANGED_EVENT)
