"""Permiso que exige una vista (docs/PERMISOS.md §9.5)."""

from functools import wraps

from django.core.exceptions import ImproperlyConfigured

from .authorize import require
from .permissions import PERMISSIONS


def require_perm(perm):
    """Exige `perm` en general; lo que dependa del registro se comprueba con `require()`.

    Marca la vista con `required_permission`, que la prueba de rutas exige a toda escritura.
    """
    # Un código mal escrito debe fallar al arrancar, no negar en silencio.
    if perm not in PERMISSIONS:
        raise ImproperlyConfigured(f"Permiso fuera del catálogo: {perm}")

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            require(request.user, perm)
            return view(request, *args, **kwargs)

        wrapper.required_permission = perm
        return wrapper

    return decorator
