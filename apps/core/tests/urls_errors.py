"""URLconf solo para tests: vistas que fallan para probar 403 y 500."""

from django.contrib.auth.decorators import login_not_required
from django.core.exceptions import PermissionDenied
from django.urls import path

from config.urls import handler403, handler404, handler500  # noqa: F401
from config.urls import urlpatterns as base_patterns


@login_not_required
def deny(request):
    raise PermissionDenied


@login_not_required
def boom(request):
    raise RuntimeError("fallo de prueba")


urlpatterns = [*base_patterns, path("denegado/", deny), path("falla/", boom)]
