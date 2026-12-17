from django.contrib import admin

from . import services
from .models import Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "receives_tickets")
    search_fields = ("name",)
    fields = ("name", "receives_tickets")

    def save_model(self, request, obj, form, change):
        services.save_department(request.user, obj)
