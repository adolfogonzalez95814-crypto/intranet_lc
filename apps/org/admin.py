from django.contrib import admin
from django.utils.html import format_html

from . import services
from .models import Branch, Department


class BlockedByEmployeesMixin:
    """Borrar con empleados asignados se impide y la consola lo dice con claridad (FR-003, FR-007).

    Sin esto, como a los empleados no se les puede borrar, Django explica el bloqueo con
    "no tiene permiso para eliminar empleado", que no dice qué pasa.
    """

    def get_deleted_objects(self, objs, request):
        to_delete, model_count, perms_needed, protected = super().get_deleted_objects(objs, request)
        if protected:
            perms_needed = set()
            protected = [
                format_html(
                    "{}: tiene {} empleado(s) asignado(s).",
                    obj,
                    obj.employee_set.count(),
                )
                for obj in objs
                if obj.employee_set.exists()
            ]
        return to_delete, model_count, perms_needed, protected


@admin.register(Department)
class DepartmentAdmin(BlockedByEmployeesMixin, admin.ModelAdmin):
    list_display = ("name", "receives_tickets")
    search_fields = ("name",)
    fields = ("name", "receives_tickets")

    def save_model(self, request, obj, form, change):
        services.save_department(request.user, obj)


@admin.register(Branch)
class BranchAdmin(BlockedByEmployeesMixin, admin.ModelAdmin):
    list_display = ("name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)
    fields = ("name", "is_active")

    def save_model(self, request, obj, form, change):
        services.save_branch(request.user, obj)
