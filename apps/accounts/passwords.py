"""Generador de contraseñas iniciales y de restablecimiento (FR-017)."""

import secrets
import string

# Se excluyen los caracteres que se confunden al dictar o copiar la clave.
AMBIGUOUS = "0O1lI"
ALPHABET = "".join(c for c in string.ascii_letters + string.digits if c not in AMBIGUOUS)


def generate_password(length=12):
    """Devuelve una contraseña aleatoria criptográficamente segura."""
    return "".join(secrets.choice(ALPHABET) for _ in range(length))
