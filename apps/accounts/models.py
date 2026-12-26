from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ObjectDoesNotExist
from django.core.validators import RegexValidator
from django.db import models, transaction


def join_name(first_name, last_name):
    """Nombre y apellidos como los escribe el directorio."""
    return f"{first_name} {last_name}".strip()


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

    # Deciden quién entra y a la consola; solo se escriben si se nombran en `update_fields`.
    ACCESS_FIELDS = ("is_active", "is_staff", "is_superuser")
    _stored_access = {}  # sus valores en la BD al leer o guardar esta instancia

    class Meta:
        db_table = "users"
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"

    def clean(self):
        self.username = (self.username or "").strip().lower()
        AbstractBaseUser.clean(self)

    @classmethod
    def from_db(cls, db, field_names, values):
        user = super().from_db(db, field_names, values)
        user._remember_access(cls.ACCESS_FIELDS)
        return user

    def refresh_from_db(self, using=None, fields=None, **kwargs):
        super().refresh_from_db(using=using, fields=fields, **kwargs)
        self._remember_access(self.ACCESS_FIELDS if fields is None else fields)

    def _remember_access(self, names):
        stored = {
            name: self.__dict__[name]
            for name in names
            if name in self.ACCESS_FIELDS and name in self.__dict__
        }
        self._stored_access = {**self._stored_access, **stored}

    def save(self, **kwargs):
        """Un guardado completo de una cuenta que ya existe no escribe `ACCESS_FIELDS`.

        Las pantallas de contraseña de Django cargan la cuenta, tardan en calcular el hash y la
        guardan entera: devolverían la consola a quien acaba de perder el rol TI, o reactivarían
        una cuenta recién desactivada. Las marcas solo las escribe `set_user_roles` (research R2).
        Los campos sin cargar siguen fuera, como en Django.

        Si alguien cambió uno de esos campos y no lo nombra, falla: callarlo haría creer que una
        cuenta quedó bloqueada.
        """
        self.username = (self.username or "").strip().lower()
        if (
            kwargs.get("update_fields") is None
            and not kwargs.get("force_insert")
            and not self._state.adding
            and self.pk is not None
            and kwargs.get("using") in (None, self._state.db)
        ):
            changed = [
                name
                for name, value in self._stored_access.items()
                if self.__dict__.get(name, value) != value
            ]
            if changed:
                raise ValueError(f"Nombre en update_fields lo que cambia: {', '.join(changed)}.")
            kwargs["update_fields"] = [
                field.attname
                for field in self._meta.concrete_fields
                if not field.primary_key
                and field.attname in self.__dict__
                and field.attname not in self.ACCESS_FIELDS
            ]
        super().save(**kwargs)
        written = kwargs.get("update_fields")
        self._remember_access(self.ACCESS_FIELDS if written is None else written)

    @property
    def login_email(self):
        """Correo con el que se entra: el del empleado vinculado, o `None` sin empleado (R3)."""
        try:
            return self.employee.email
        except ObjectDoesNotExist:
            return None

    @property
    def display_name(self):
        """Nombre de la persona: el del empleado; si no, el de la cuenta; si no, el usuario.

        `load_access` deja `employee_name` sin consultas aparte (PERMISOS §9.3). Sin él se lee el
        empleado, que las listas traen con `select_related("employee")`.
        """
        if "employee_name" in self.__dict__:
            name = self.employee_name
        else:
            try:
                name = join_name(self.employee.first_name, self.employee.last_name)
            except ObjectDoesNotExist:
                name = None
        return name or self.get_full_name() or self.username
