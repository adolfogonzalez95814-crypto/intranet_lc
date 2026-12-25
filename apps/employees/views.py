from django.core.paginator import Paginator
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.authz.decorators import require_perm

from . import selectors
from .forms import PAGE_SIZES, DirectoryFilterForm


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
