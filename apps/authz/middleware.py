"""Carga los permisos de la persona en cada petición (research R4)."""

from .loader import load_access


class PermissionsMiddleware:
    """Va justo después de `LoginRequiredMiddleware`: aquí ya no llegan visitas sin sesión.

    Usa `process_view` para saber qué vista responde y no consultar nada en las públicas.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if getattr(view_func, "login_required", True) and request.user.is_authenticated:
            load_access(request.user)
