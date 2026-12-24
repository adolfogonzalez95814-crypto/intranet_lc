from django.contrib.auth.decorators import login_not_required
from django.http import HttpResponseServerError, JsonResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.views.decorators.http import require_safe


@require_safe
def home(request):
    return render(request, "core/home.html")


@login_not_required
@require_safe
def health(request):
    """Salud del servicio (FR-017): sin BD ni autenticación.

    PÚBLICA a propósito: `@login_not_required` la exceptúa del login obligatorio (FR-009).
    """
    return JsonResponse({"status": "ok"})


def forbidden(request, exception=None):
    return render(request, "errors/403.html", status=403)


def csrf_failure(request, reason=""):
    return render(request, "errors/403.html", status=403)


def not_found(request, exception=None):
    return render(request, "errors/404.html", status=404)


def server_error(request):
    """Página autónoma: sin contexto de la petición, sin herencia y sin base de datos."""
    return HttpResponseServerError(render_to_string("errors/500.html"))
