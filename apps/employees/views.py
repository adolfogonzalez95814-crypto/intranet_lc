from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.authz.decorators import require_perm

from . import selectors, services
from .forms import PAGE_SIZES, DirectoryFilterForm, EmployeeForm


@require_safe
@require_perm("employees.view")
# La misma dirección responde página o parcial según `HX-Request`: si el navegador la guardara,
# al volver atrás podría mostrar el parcial suelto.
@never_cache
def directory(request):
    """Directorio de empleados (spec 005, US1)."""
    form = DirectoryFilterForm(request.GET)
    filters = form.effective()
    employees = selectors.directory(
        request.user,
        q=filters["q"],
        branch=filters["branch"],
        department=filters["department"],
    )
    # `get_page` devuelve la última página si se pide una que no existe.
    page = Paginator(employees, filters["page_size"]).get_page(request.GET.get("pagina"))
    context = {
        "filters": filters,
        # Las mismas listas con las que se validó, sin volver a leerlas.
        "branches": form.fields["sucursal"].queryset,
        "departments": form.fields["departamento"].queryset,
        "page": page,
        "page_range": page.paginator.get_elided_page_range(page.number, on_each_side=1, on_ends=1),
        "page_sizes": PAGE_SIZES,
        "link_params": form.link_params(),
        # El total es de todos los activos que la persona ve, sin importar los filtros (FR-008).
        "total": selectors.directory(request.user).count(),
    }
    partial = request.headers.get("HX-Request")
    template = "employees/_directorio.html" if partial else "employees/directorio.html"
    return render(request, template, context)


def _saved(request, text):
    """Respuesta de una ventana que guardó: el aviso va a `#messages`, la lista se vuelve a pedir
    y la ventana se cierra (ARQUITECTURA.md §9.1)."""
    messages.success(request, text)
    response = render(request, "partials/_messages.html", {"oob": True})
    response["HX-Reswap"] = "none"
    # En este orden y con esta cabecera: cerrar vacía la ventana, y con ella el formulario que
    # lanza los eventos.
    response["HX-Trigger-After-Swap"] = "employees-changed, modal-close"
    return response


@require_perm("employees.manage")
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def create(request):
    """Alta de un empleado desde la ventana del directorio (spec 005, US2)."""
    # La ventana no tiene página propia.
    if not request.headers.get("HX-Request"):
        return redirect("employees:directory")
    form = EmployeeForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            services.save_employee(request.user, form.save(commit=False))
        except ValidationError as error:
            # Otro registró ese número o correo después de validar: cada mensaje a su campo.
            form.add_error(None, error)
        else:
            return _saved(request, "Empleado registrado.")
    context = {
        "form": form,
        "action": reverse("employees:create"),
        "title": "Nuevo Empleado",
        "description": (
            "Ingrese la información requerida para dar de alta al colaborador en el sistema."
        ),
        "icon": "person_add",
        "submit_label": "Registrar Empleado",
    }
    return render(request, "employees/_formulario.html", context)
