from django import forms
from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.views.decorators.debug import sensitive_variables

from . import services
from .models import User
from .passwords import generate_password


class UserAddForm(forms.ModelForm):
    """Alta sin contraseña: la clave inicial la genera el sistema (FR-016, FR-017)."""

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name")


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ("username",)
    list_display = ("username", "first_name", "last_name", "is_staff", "is_active")
    search_fields = ("username", "first_name", "last_name")
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Datos personales", {"fields": ("first_name", "last_name")}),
        (
            "Permisos",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Fechas importantes", {"fields": ("last_login", "date_joined")}),
    )
    actions = ["reset_password"]
    add_form = UserAddForm
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("username", "first_name", "last_name")}),
    )

    @sensitive_variables("password")
    def save_model(self, request, obj, form, change):
        if change:
            super().save_model(request, obj, form, change)
            return
        password = generate_password()
        obj.set_password(password)
        obj.is_staff = False
        obj.is_superuser = False
        super().save_model(request, obj, form, change)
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
