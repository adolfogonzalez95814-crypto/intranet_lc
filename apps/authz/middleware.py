"""Carga los permisos de la persona en cada petición y audita lo denegado (research R4 y R6)."""

from .authorize import AccessDenied
from .loader import load_access
from .services import log_denied

# Las consultas denegadas no se auditan (FR-029).
SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}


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

    def process_exception(self, request, exception):
        # Aquí la transacción del servicio ya se deshizo, así que el registro sí queda. Sin
        # respuesta propia: la 403 la arma Django como siempre.
        if (
            isinstance(exception, AccessDenied)
            and request.method not in SAFE_METHODS
            and request.user.is_authenticated
        ):
            log_denied(request, exception)
