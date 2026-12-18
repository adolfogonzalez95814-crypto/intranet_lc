from django.contrib.auth import get_user_model


def user_for_login(identifier):
    """Cuenta que corresponde a lo escrito en "Usuario o correo", o `None` (research R4).

    Se quitan los espacios de los extremos y las mayúsculas. Con "@" es un correo y solo vale el
    del empleado vinculado a la cuenta; sin "@" es un nombre de usuario (que nunca lleva "@", R1).
    """
    identifier = (identifier or "").strip().lower()
    if not identifier:
        return None
    users = get_user_model().objects
    if "@" in identifier:
        return users.filter(employee__email=identifier).first()
    return users.filter(username=identifier).first()
