from django import forms
from django.contrib.auth.forms import AuthenticationForm

GENERIC_LOGIN_ERROR = "Correo o contraseña incorrectos"


class LoginForm(AuthenticationForm):
    """Acceso con el correo corporativo; todo fallo de credenciales dice lo mismo (FR-003)."""

    username = forms.EmailField(
        label="Correo electrónico",
        widget=forms.EmailInput(
            attrs={
                "autofocus": True,
                "autocomplete": "username",
                "placeholder": "nombre@lopezcastro.com",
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
