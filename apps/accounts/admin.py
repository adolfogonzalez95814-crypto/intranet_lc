import copy
from functools import partial

from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.http import HttpResponseRedirect
from django.urls import reverse_lazy
from django.views.decorators.debug import sensitive_variables

from . import services
from .forms import PasswordSetForm, UserAddForm, UserChangeForm
from .models import User
from .views import with_locked_account

# El acceso se da solo con roles (004 FR-005). Lo registra `django.contrib.auth.admin`.
admin.site.unregister(Group)
# "Ver sitio" lleva a la pantalla de cuentas (006 FR-034).
admin.site.site_url = reverse_lazy("users:directory")
# La consola tiene su propia pantalla para cambiar la contraseña de quien entró.
admin.site.password_change = with_locked_account(admin.site.password_change)


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ("username",)
    list_display = (
        "username",
        "full_name",
        "employee_label",
        "login_email",
        "role_names",
        "is_active",
    )
    list_select_related = ("employee",)
    list_filter = ("user_roles__role", "is_active")
    search_fields = ("username", "first_name", "last_name", "employee__email", "legacy_email")
    form = UserChangeForm
    readonly_fields = ("legacy_email",)
    fieldsets = (
        (None, {"fields": ("username", "password", "employee", "legacy_email")}),
        ("Datos personales", {"fields": ("first_name", "last_name")}),
        ("Permisos", {"fields": ("is_active", "roles", "access_state")}),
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

    @admin.display(description="Roles")
    def role_names(self, user):
        # Recorre lo precargado, sin una consulta por fila; mismo orden que en la auditoría.
        return ", ".join(sorted(link.role.name for link in user.user_roles.all())) or "—"

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("user_roles__role")

    def has_delete_permission(self, request, obj=None):
        """Las cuentas no se borran, solo se desactivan (004 FR-034)."""
        return False

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        # La clase se crea en cada petición: la marca no pasa a otras cuentas.
        form.own_account = obj is not None and obj.pk == request.user.pk
        return form

    def user_change_password(self, request, id, form_url=""):
        # Django crea el formulario sin la petición. La consola comparte esta instancia entre
        # hilos, así que quien actúa va en una copia de esta petición.
        per_request = copy.copy(self)
        per_request.change_password_form = partial(PasswordSetForm, actor=request.user)
        return super(UserAdmin, per_request).user_change_password(request, id, form_url)

    def changeform_view(self, request, *args, **kwargs):
        """Si otro TI cambió la cuenta o tomó el empleado con el formulario abierto, avisa.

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
            services.update_user(
                request.user,
                obj,
                employee,
                form.cleaned_data["roles"],
                seen_state=form.cleaned_data["access_state"],
            )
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
