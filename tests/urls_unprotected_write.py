"""URLconf solo para tests: escrituras que no exigen permiso (FR-015)."""

from django.http import HttpResponse
from django.urls import path
from django.views.decorators.http import require_http_methods

from config.urls import urlpatterns as base_patterns


def write(request):
    return HttpResponse("guardado")


def write_record(request, pk):
    return HttpResponse("guardado")


@require_http_methods(["DELETE"])
def delete_only(request):
    return HttpResponse("borrado")


urlpatterns = [
    *base_patterns,
    path("admin/reportes/borrar/", write),  # fuera de la consola, aunque lo parezca
    path("sin-permiso/", write),
    path("sin-permiso/<int:pk>/", write_record),
    path("solo-borrar/", delete_only),
]
