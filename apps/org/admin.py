from django.contrib import admin

from . import services
from .models import Branch, Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "receives_tickets")
    search_fields = ("name",)
    fields = ("name", "receives_tickets")

    def save_model(self, request, obj, form, change):
        services.save_department(request.user, obj)


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name",)
    fields = ("name", "is_active")

    def save_model(self, request, obj, form, change):
        services.save_branch(request.user, obj)
