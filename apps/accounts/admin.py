from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.core.exceptions import ValidationError
from django.http import HttpResponseRedirect
from django.views.decorators.debug import sensitive_variables

from . import services
from .forms import UserAddForm, UserChangeForm
from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ("username",)
    list_display = ("username", "full_name", "employee_label", "login_email", "is_ti", "is_active")
    list_select_related = ("employee",)
    search_fields = ("username", "first_name", "last_name", "employee__email", "legacy_email")
    form = UserChangeForm
    readonly_fields = ("legacy_email",)
    fieldsets = (
        (None, {"fields": ("username", "password", "employee", "legacy_email")}),
        ("Datos personales", {"fields": ("first_name", "last_name")}),
        ("Permisos", {"fields": ("is_active", "roles")}),
        ("Fechas importantes", {"fields": ("last_login", "date_joined")}),
    )
    actions = ["reset_password"]
    add_form = UserAddForm
    add_fieldsets = (
        (
            None,
            {"classes": ("wide",), "fields": ("username", "employee", "first_name", "last_name")},
        ),
    )

    @admin.display(description="Nombre", ordering="last_name")
    def full_name(self, user):
        return user.get_full_name()

    @admin.display(description="Empleado")
    def employee_label(self, user):
        return str(user.employee) if hasattr(user, "employee") else "—"

    @admin.display(description="Correo de acceso")
    def login_email(self, user):
        return user.login_email or "—"

    @admin.display(description="TI", boolean=True, ordering="is_staff")
    def is_ti(self, user):
        return user.is_staff

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        # La clase se crea en cada petición: la marca no pasa a otras cuentas.
        form.own_account = obj is not None and obj.pk == request.user.pk
        return form

    def changeform_view(self, request, *args, **kwargs):
        """Si otro TI vinculó al empleado con el formulario abierto, avisa en vez de fallar.

        El admin no captura el `ValidationError` del servicio; aquí el guardado ya se deshizo.
        """
        try:
            return super().changeform_view(request, *args, **kwargs)
        except ValidationError as error:
            for message in error.messages:
                messages.error(request, message)
            return HttpResponseRedirect(request.get_full_path())

    @sensitive_variables("password")
    def save_model(self, request, obj, form, change):
        employee = form.cleaned_data.get("employee")
        if change:
            services.update_user(request.user, obj, employee, form.cleaned_data["roles"])
            return
        password = services.create_user(request.user, obj, employee)
        messages.warning(
            request,
            f"Contraseña inicial de {obj.username}: {password}. Se muestra una sola vez; "
            "entréguela a la persona de forma segura.",
        )

    @admin.action(description="Restablecer contraseña", permissions=["change"])
    @sensitive_variables("password")
    def reset_password(self, request, queryset):
        for user in queryset:
            password = services.reset_password(request.user, user)
            messages.warning(
                request,
                f"Nueva contraseña de {user.username}: {password}. Se muestra una sola vez; "
                "entréguela a la persona de forma segura.",
            )
