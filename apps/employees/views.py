from django.core.paginator import Paginator
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.authz.decorators import require_perm

from . import selectors

PAGE_SIZE = 12


@require_safe
@require_perm("employees.view")
# La misma dirección responde página o parcial según `HX-Request`: si el navegador la guardara,
# al volver atrás podría mostrar el parcial suelto.
@never_cache
def directory(request):
    """Directorio de empleados (spec 005, US1)."""
    employees = selectors.directory(request.user)
    # `get_page` devuelve la última página si se pide una que no existe.
    page = Paginator(employees, PAGE_SIZE).get_page(request.GET.get("pagina"))
    partial = request.headers.get("HX-Request")
    template = "employees/_directorio.html" if partial else "employees/directorio.html"
    # El total es de todos los activos que la persona ve, sin importar los filtros (FR-008).
    total = selectors.directory(request.user).count()
    return render(request, template, {"page": page, "total": total})
