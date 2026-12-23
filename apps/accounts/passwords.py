"""Contraseñas: generador de claves (002 FR-017) y regla de similitud con los datos personales."""

import secrets
import string

from django.contrib.auth.password_validation import UserAttributeSimilarityValidator
from django.core.exceptions import ValidationError

# Se excluyen los caracteres que se confunden al dictar o copiar la clave.
AMBIGUOUS = "0O1lI"
ALPHABET = "".join(c for c in string.ascii_letters + string.digits if c not in AMBIGUOUS)


def generate_password(length=12):
    """Devuelve una contraseña aleatoria criptográficamente segura."""
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


class PersonalDataSimilarityValidator(UserAttributeSimilarityValidator):
    """La regla de Django con los correos de la persona (003 FR-024).

    `User` no tiene `email` desde la 003 y la regla original lo omite sin avisar: aquí se
    comparan el correo de acceso (el del empleado) y el anterior de las cuentas migradas.
    """

    def __init__(self, max_similarity=0.7):
        attributes = ("username", "first_name", "last_name", "login_email", "legacy_email")
        super().__init__(attributes, max_similarity)

    def validate(self, password, user=None):
        try:
            super().validate(password, user)
        except ValidationError as error:
            # `login_email` es una propiedad: no tiene nombre legible para el mensaje.
            if error.params["verbose_name"] == "login_email":
                error.params["verbose_name"] = "correo"
            raise
