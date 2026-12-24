from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ObjectDoesNotExist
from django.core.validators import RegexValidator
from django.db import models, transaction


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, username, password=None, **extra):
        username = (username or "").strip().lower()
        if not username:
            raise ValueError("El nombre de usuario es obligatorio.")
        user = self.model(username=username, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, password=None, **extra):
        """Cuenta con los roles Empleado y TI, o ninguna (004 FR-019).

        Las marcas de consola las deriva `set_user_roles` del rol TI.
        """
        for flag in ("is_staff", "is_superuser"):
            if extra.get(flag) is False:
                raise ValueError(f"Una cuenta de TI siempre lleva {flag}=True.")

        # Se importan aquí para no crear un ciclo al cargar las apps.
        from apps.authz.models import Role
        from apps.authz.services import set_user_roles

        with transaction.atomic():
            user = self.create_user(username, password, **extra)
            set_user_roles(user, [Role.objects.get(system_key=Role.IT)])
        return user

    def get_by_natural_key(self, username):
        return self.get(username=(username or "").strip().lower())


class NormalizedEmailField(models.EmailField):
    """Correo sin espacios en los extremos y en minúsculas, también al validar."""

    def to_python(self, value):
        value = super().to_python(value)
        return value.strip().lower() if isinstance(value, str) else value


class NormalizedUsernameField(models.CharField):
    """Nombre de usuario sin espacios en los extremos y en minúsculas, también al validar."""

    def to_python(self, value):
        value = super().to_python(value)
        return value.strip().lower() if isinstance(value, str) else value


class User(AbstractUser):
    username = NormalizedUsernameField(
        "nombre de usuario",
        max_length=150,
        unique=True,
        validators=[
            RegexValidator(
                r"^[a-z0-9._+-]+\Z",
                "Use solo letras sin acentos, números y . _ - +, sin espacios ni @.",
            )
        ],
        error_messages={"unique": "Ya existe un usuario con ese nombre de usuario."},
    )
    email = None  # el correo vive en el empleado (R3)
    legacy_email = models.EmailField("correo anterior", blank=True, default="", editable=False)

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        db_table = "users"
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"

    def clean(self):
        self.username = (self.username or "").strip().lower()
        AbstractBaseUser.clean(self)

    def save(self, *args, **kwargs):
        self.username = (self.username or "").strip().lower()
        super().save(*args, **kwargs)

    @property
    def login_email(self):
        """Correo con el que se entra: el del empleado vinculado, o `None` sin empleado (R3)."""
        try:
            return self.employee.email
        except ObjectDoesNotExist:
            return None
