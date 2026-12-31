from django.contrib.auth import views as auth_views
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import path, reverse_lazy

from .forms import LoginForm
from .views import with_locked_account


class PasswordChangeView(SuccessMessageMixin, auth_views.PasswordChangeView):
    """Cambio voluntario; la vista nativa conserva la sesión actual (FR-012, FR-013)."""

    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("core:home")
    success_message = "Su contraseña se cambió correctamente."


app_name = "accounts"
urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="accounts/login.html",
            authentication_form=LoginForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("contrasena/", with_locked_account(PasswordChangeView.as_view()), name="password_change"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
]
