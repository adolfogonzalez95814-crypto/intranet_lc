from django.db import transaction
from django.views.decorators.debug import sensitive_variables

from apps.audit.services import log_event

from .passwords import generate_password


@sensitive_variables("password")
def reset_password(actor, user):
    """Genera una contraseña nueva para `user` y la devuelve (FR-018, FR-019).

    Cambiar la contraseña cambia el hash de sesión, así que las sesiones abiertas de la cuenta
    dejan de ser válidas. La clave no se guarda ni se audita: solo se devuelve para mostrarla.
    """
    password = generate_password()
    with transaction.atomic():
        user.set_password(password)
        user.save(update_fields=["password"])
        log_event(actor, "users.reset_password", "user", user.pk, "ALLOW")
    return password
