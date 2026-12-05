from django.http import HttpResponseServerError, JsonResponse
from django.shortcuts import render
from django.template.loader import render_to_string


def home(request):
    return render(request, "core/home.html")


def health(request):
    """Salud del servicio (FR-017): sin BD ni autenticación.

    PÚBLICA a propósito: `is_public = True` es la marca que la spec 002 debe leer
    para exceptuarla del login obligatorio.
    """
    return JsonResponse({"status": "ok"})


health.is_public = True


def forbidden(request, exception=None):
    return render(request, "errors/403.html", status=403)


def csrf_failure(request, reason=""):
    return render(request, "errors/403.html", status=403)


def not_found(request, exception=None):
    return render(request, "errors/404.html", status=404)


def server_error(request):
    """Página autónoma: sin contexto de la petición, sin herencia y sin base de datos."""
    return HttpResponseServerError(render_to_string("errors/500.html"))
