from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.authz.authorize import require
from apps.authz.decorators import require_perm
from apps.employees.selectors import visible_employees

from . import selectors
from .forms import STATUS_CHOICES, TAB_CHOICES, RecordFilterForm, record_query

# Texto de una pestaña sin nada solicitado, y el `data-ui` de cada una.
TAB_TEXTS = {
    selectors.PERSONAL: ("personal-tab", "No hay documentos solicitados."),
    selectors.RESPONSIVE: ("responsive-tab", "No hay equipos asignados."),
}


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
