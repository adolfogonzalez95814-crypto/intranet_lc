"""Acceso obligatorio que también entiende las peticiones de HTMX (spec 005, research R11)."""

from urllib.parse import urlsplit

from django.contrib.auth.middleware import LoginRequiredMiddleware
from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponse


class HtmxLoginRequiredMiddleware(LoginRequiredMiddleware):
    """Sin sesión, una petición de HTMX abre la pantalla de acceso completa.

    Responde 204 y no 302: el navegador seguiría el 302 por dentro y el acceso aparecería dentro
    de la lista o la ventana. Sin HTMX, todo sigue como en Django.
    """

    def handle_no_permission(self, request, view_func):
        if not request.headers.get("HX-Request"):
            return super().handle_no_permission(request, view_func)
        login = redirect_to_login(
            current_screen(request),
            self.get_login_url(view_func),
            self.get_redirect_field_name(view_func),
        )
        return HttpResponse(status=204, headers={"HX-Redirect": login.url})


def current_screen(request):
    """Ruta y parámetros de la pantalla que hizo la petición, no los del parcial que pidió.

    La cabecera la manda el navegador: nunca se usa su dominio, y `LoginView` valida el resultado.
    """
    try:
        current = urlsplit(request.headers.get("HX-Current-URL", ""))
    except ValueError:
        return request.get_full_path()
    if not current.path:
        return request.get_full_path()
    return f"{current.path}?{current.query}" if current.query else current.path
