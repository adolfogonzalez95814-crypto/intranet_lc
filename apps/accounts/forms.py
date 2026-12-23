from django import forms
from django.contrib.auth.forms import AuthenticationForm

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

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()
