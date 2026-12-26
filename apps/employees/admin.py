from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.http import HttpResponseRedirect

from . import selectors, services
from .forms import EmployeeAdminForm
from .models import Employee


class ManagerFilter(admin.SimpleListFilter):
    title = "jefe directo"
    parameter_name = "manager"

    def lookups(self, request, model_admin):
        return [(e.pk, str(e)) for e in selectors.managers_with_subordinates()]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(manager_id=self.value())
        return queryset


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    form = EmployeeAdminForm
    list_display = (
        "employee_number",
        "full_name",
        "email",
        "position",
        "department",
        "branch",
        "manager",
        "is_active",
    )
    list_select_related = ("department", "branch", "manager")
    list_filter = ("department", "branch", "is_active", ManagerFilter)
    search_fields = ("employee_number", "first_name", "last_name", "email")
    autocomplete_fields = ["manager"]
    # El vínculo con el usuario se edita desde el usuario (FR-016); el estado, con la 005 (FR-013).
    fields = (
        "employee_number",
        "first_name",
        "last_name",
        "position",
        "email",
        "phone",
        "birth_date",
        "hire_date",
        "department",
        "branch",
        "manager",
        "is_active",
    )
    readonly_fields = ("is_active",)

    @admin.display(description="nombre", ordering="last_name")
    def full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}"

    def has_delete_permission(self, request, obj=None):
        # Sin borrado ni en lote: sacar a alguien es una baja de la 005 (FR-011).
        return False

    def changeform_view(self, request, *args, **kwargs):
        """Si otra persona tomó el número, el correo o el jefe con el formulario abierto, avisa.

        El admin no captura el `ValidationError` del servicio; aquí el guardado ya se deshizo.
        """
        try:
            return super().changeform_view(request, *args, **kwargs)
        except ValidationError as error:
            for message in error.messages:
                messages.error(request, message)
            return HttpResponseRedirect(request.get_full_path())

    def save_model(self, request, obj, form, change):
        services.save_employee(request.user, obj)
