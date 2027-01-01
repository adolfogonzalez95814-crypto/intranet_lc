from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.accounts import selectors as account_selectors
from apps.authz.authorize import AccessDenied, authorize, require
from apps.authz.decorators import require_perm
from apps.core.listing import PAGE_SIZES
from apps.core.windows import saved

from . import selectors, services
from .forms import DirectoryFilterForm, EmployeeForm

# Lo escucha la lista del directorio para volver a pedirse.
CHANGED_EVENT = "employees-changed"


@require_safe
@require_perm("employees.view")
# La misma dirección responde página o parcial según `HX-Request`: si el navegador la guardara,
# al volver atrás podría mostrar el parcial suelto.
@never_cache
def directory(request):
    """Directorio de empleados (spec 005, US1)."""
    form = DirectoryFilterForm(request.GET, user=request.user)
    filters = form.effective()
    employees = selectors.directory(
        request.user,
        q=filters["q"],
        branch=filters["branch"],
        department=filters["department"],
        active=not filters["deactivated"],
    )
    # `get_page` devuelve la última página si se pide una que no existe.
    page = Paginator(employees, filters["page_size"]).get_page(request.GET.get("pagina"))
    # La otra pestaña, y su consulta, solo para quien puede verla.
    account_count = None
    if authorize(request.user, "users.view"):
        account_count = account_selectors.account_directory(request.user).count()
    link_params = form.link_params()
    # "Ver expediente" lleva los filtros y la página a la vista, para volver a ellos (007 FR-008).
    back = link_params.copy()
    back["pagina"] = page.number
    context = {
        "record_query": urlencode({"volver": back.urlencode()}),
        "filters": filters,
        # Las mismas listas con las que se validó, sin volver a leerlas.
        "branches": form.fields["sucursal"].queryset,
        "departments": form.fields["departamento"].queryset,
        "page": page,
        "page_range": page.paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1),
        "page_sizes": PAGE_SIZES,
        "link_params": link_params,
        # El total es de todos los activos que la persona ve, sin importar los filtros (FR-008).
        "employee_count": selectors.directory(request.user).count(),
        "account_count": account_count,
    }
    partial = request.headers.get("HX-Request")
    template = "employees/_directorio.html" if partial else "employees/directorio.html"
    return render(request, template, context)


def _employee_window(request, texts, saved_text, employee=None):
    """La ventana del alta y de la edición: la misma, con otros textos (FR-011)."""
    # La ventana no tiene página propia.
    if not request.headers.get("HX-Request"):
        return redirect("employees:directory")
    form = EmployeeForm(request.POST if request.method == "POST" else None, instance=employee)
    if request.method == "POST" and form.is_valid():
        try:
            services.save_employee(request.user, form.save(commit=False))
        except ValidationError as error:
            # Otro registró ese número o correo después de validar: cada mensaje a su campo.
            form.add_error(None, error)
        else:
            return saved(request, saved_text, CHANGED_EVENT)
    return render(request, "employees/_formulario.html", {"form": form, **texts})


@require_perm("employees.manage")
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def create(request):
    """Alta de un empleado desde la ventana del directorio (spec 005, US2)."""
    texts = {
        "action": reverse("employees:create"),
        "title": "Nuevo Empleado",
        "description": (
            "Ingrese la información requerida para dar de alta al colaborador en el sistema."
        ),
        "icon": "person_add",
        "submit_label": "Registrar Empleado",
    }
    return _employee_window(request, texts, "Empleado registrado.")


@require_perm("employees.manage")
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def update(request, pk):
    """Edición de un empleado desde el menú de su tarjeta (spec 005, US3)."""
    employee = get_object_or_404(selectors.visible_employees(request.user), pk=pk)
    require(request.user, "employees.manage", employee)
    texts = {
        "action": reverse("employees:update", args=[pk]),
        "title": "Editar Empleado",
        "description": "Actualice la información del colaborador en el sistema.",
        "icon": "edit",
        "submit_label": "Guardar Cambios",
    }
    return _employee_window(request, texts, "Cambios guardados.", employee)


def _deactivation_window(request, employee, error=None):
    """La ventana de baja: confirma, o explica por qué no se puede y solo deja cerrar."""
    reason = services.deactivation_block(request.user, employee)
    if reason is None and not employee.is_active:
        reason = "Este empleado ya está dado de baja."
    context = {
        "employee": employee,
        "block_reason": reason,
        "error": error,
        "title": "Dar de Baja Empleado",
        "icon": "person_off",
        "description": (
            "No se puede dar de baja a este empleado."
            if reason
            else "Revise las consecuencias antes de confirmar."
        ),
    }
    if reason is None:
        # Una cuenta que ya está desactivada no es una consecuencia: no se menciona.
        context["has_active_account"] = employee.user is not None and employee.user.is_active
        context["subordinates"] = selectors.active_subordinates_count(employee)
    return render(request, "employees/_baja.html", context)


@require_perm("employees.manage")
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def deactivate(request, pk):
    """Baja de un empleado desde el menú de su tarjeta (spec 005, US4)."""
    visible = selectors.visible_employees(request.user)
    employee = get_object_or_404(visible, pk=pk)
    require(request.user, "employees.manage", employee)
    # Antes de mirar `HX-Request`: un envío directo bloqueado también se niega y se audita.
    if request.method == "POST" and services.deactivation_block(request.user, employee):
        raise AccessDenied("employees.manage", employee)
    # La ventana no tiene página propia.
    if not request.headers.get("HX-Request"):
        return redirect("employees:directory")
    if request.method != "POST":
        return _deactivation_window(request, employee)
    try:
        deactivated = services.deactivate_employee(request.user, employee)
    except ValidationError as error:
        # La cuenta cambió mientras tanto: la ventana se vuelve a armar con lo que hay ahora.
        employee = get_object_or_404(visible, pk=pk)
        return _deactivation_window(request, employee, error=" ".join(error.messages))
    if not deactivated:
        return saved(
            request, "Este empleado ya estaba dado de baja.", CHANGED_EVENT, level=messages.WARNING
        )
    return saved(request, "Empleado dado de baja.", CHANGED_EVENT)


@require_perm("employees.manage")
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def reactivate(request, pk):
    """Reactivación de un empleado desde el menú de su tarjeta (spec 005, US5)."""
    employee = get_object_or_404(selectors.visible_employees(request.user), pk=pk)
    require(request.user, "employees.manage", employee)
    # La ventana no tiene página propia.
    if not request.headers.get("HX-Request"):
        return redirect("employees:directory")
    if request.method == "POST":
        if not services.reactivate_employee(request.user, employee):
            return saved(
                request, "Este empleado ya estaba activo.", CHANGED_EVENT, level=messages.WARNING
            )
        return saved(request, "Empleado reactivado.", CHANGED_EVENT)
    reason = "Este empleado ya está activo." if employee.is_active else None
    context = {
        "employee": employee,
        "block_reason": reason,
        "title": "Reactivar Empleado",
        "icon": "person_check",
        "description": (
            "No se puede reactivar a este empleado."
            if reason
            else "Revise las consecuencias antes de confirmar."
        ),
    }
    return render(request, "employees/_reactivar.html", context)
