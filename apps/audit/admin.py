from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Solo consulta: la auditoría no se crea, edita ni borra desde la consola."""

    list_display = ("created_at", "user", "action", "entity", "entity_id", "result")
    list_filter = ("result", "action")
    search_fields = ("action", "entity", "entity_id", "user__username")
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
