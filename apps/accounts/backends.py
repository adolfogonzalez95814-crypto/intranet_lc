from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

from .selectors import user_for_login


class UsernameOrEmailBackend(ModelBackend):
    """Entrar con el nombre de usuario o con el correo del empleado vinculado (research R4).

    Hereda de `ModelBackend` para conservar los permisos del admin y la comprobación de cuenta
    activa. Todo fallo devuelve `None`, así el formulario muestra siempre el mismo mensaje.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        user_model = get_user_model()
        if username is None:
            username = kwargs.get(user_model.USERNAME_FIELD)
        if username is None or password is None:
            return None
        user = user_for_login(username)
        if user is None:
            # Sin cuenta se calcula igual un hash para no revelar por el tiempo si existe.
            user_model().set_password(password)
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
