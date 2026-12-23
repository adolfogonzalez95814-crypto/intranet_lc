from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.forms import UserChangeForm as DjangoUserChangeForm

from apps.employees.models import Employee
from apps.employees.selectors import linkable_employees

from .models import User

GENERIC_LOGIN_ERROR = "Usuario o contraseña incorrectos"


class LoginForm(AuthenticationForm):
    """Acceso con el nombre de usuario o el correo del empleado vinculado (spec 003, FR-021).

    El campo es de texto: no se valida formato de correo (FR-035). Todo fallo de credenciales
    dice lo mismo (FR-023); quien resuelve la cuenta es `UsernameOrEmailBackend`.
    """

    username = forms.CharField(
        label="Usuario o correo",
        widget=forms.TextInput(
            attrs={
                "autofocus": True,
                "autocomplete": "username",
                "placeholder": "usuario o nombre@lopezcastro.com",
                "data-ui": "email-input",
                "class": "login-field__input",
            }
        ),
    )
    password = forms.CharField(
        label="Contraseña",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "current-password",
                "placeholder": "••••••••",
                "data-ui": "password-input",
                "class": "login-field__input",
            }
        ),
    )
    error_messages = {
        "invalid_login": GENERIC_LOGIN_ERROR,
        "inactive": GENERIC_LOGIN_ERROR,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Django pone el límite del nombre de usuario (150); aquí también se escribe un correo.
        max_length = Employee._meta.get_field("email").max_length
        self.fields["username"].max_length = max_length
        self.fields["username"].widget.attrs["maxlength"] = max_length

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()


class EmployeeLinkForm(forms.ModelForm):
    """Campo "Empleado": sin usuario y, al editar, el actual (FR-016, research R7).

    El vínculo vive en `Employee.user`, así que el formulario no lo guarda: lo guardan
    `services.create_user` / `services.update_user` con `cleaned_data["employee"]`.
    """

    employee = forms.ModelChoiceField(
        queryset=Employee.objects.none(), required=False, label="Empleado"
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        user = self.instance if self.instance.pk else None
        current = getattr(user, "employee", None) if user else None
        self.fields["employee"].queryset = linkable_employees(user)
        self.fields["employee"].initial = current.pk if current else None


class UserAddForm(EmployeeLinkForm):
    """Alta sin correo ni contraseña: la clave inicial la genera el sistema (FR-019)."""

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name")


class UserChangeForm(EmployeeLinkForm, DjangoUserChangeForm):
    class Meta(DjangoUserChangeForm.Meta):
        model = User
        fields = (
            "username",
            "password",
            "first_name",
            "last_name",
            "is_active",
            "is_staff",
            "is_superuser",
            "groups",
            "user_permissions",
            "last_login",
            "date_joined",
        )
