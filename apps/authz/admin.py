from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.http import HttpResponseRedirect

from . import services
from .forms import RoleForm, RolePermissionFormSet
from .models import Permission, Role, RolePermission


def _is_it(role):
    return role is not None and role.system_key == Role.IT


class RolePermissionInline(admin.TabularInline):
    model = RolePermission
    formset = RolePermissionFormSet
    fields = ("permission", "scope")
    extra = 0

    # Sin esto las filas de TI seguirían siendo editables aunque el rol no lo sea.
    def has_add_permission(self, request, obj):
        return not _is_it(obj) and super().has_add_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        return not _is_it(obj) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return not _is_it(obj) and super().has_delete_permission(request, obj)


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    """Roles de la intranet; todo lo escribe `authz.services` (FR-023, research R8)."""

    form = RoleForm
    inlines = [RolePermissionInline]
    list_display = ("name", "description")
    search_fields = ("name",)

    def get_fields(self, request, obj=None):
        fields = ("name", "description")
        # El estado oculto solo acompaña a lo que se puede volver a guardar.
        if obj is None or _is_it(obj):
            return fields
        return (*fields, "permissions_state")

    def get_readonly_fields(self, request, obj=None):
        if obj is not None and obj.system_key == Role.BASE:
            return ("name", "description")
        return ()

    def has_change_permission(self, request, obj=None):
        return not _is_it(obj) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        """Sin objeto es falso: así no existe la acción de borrado en lote."""
        return obj is not None and not obj.is_system and super().has_delete_permission(request, obj)

    def changeform_view(self, request, *args, **kwargs):
        """Si el servicio rechaza (p. ej. otra persona cambió el rol), avisa sin guardar nada.

        El admin no captura el `ValidationError` del servicio; aquí el guardado ya se deshizo.
        """
        try:
            return super().changeform_view(request, *args, **kwargs)
        except ValidationError as error:
            for message in error.messages:
                messages.error(request, message)
            return HttpResponseRedirect(request.get_full_path())

    def save_model(self, request, obj, form, change):
        """No guarda: el rol y sus permisos van juntos en `save_related`."""

    def save_related(self, request, form, formsets, change):
        (formset,) = formsets
        # No escribe nada; deja anotado lo que cambió para el historial de la consola.
        formset.save(commit=False)
        permissions = {
            row.instance.permission.code: row.instance.scope
            for row in formset.forms
            # Las filas nuevas que quedaron en blanco no cuentan.
            if (row.instance.pk or row.has_changed()) and row not in formset.deleted_forms
        }
        services.save_role(
            request.user,
            form.instance,
            permissions,
            seen_state=form.cleaned_data["permissions_state"],
        )

    def delete_model(self, request, obj):
        services.delete_role(request.user, obj)


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    """Copia del catálogo en código: solo se consulta (FR-024)."""

    list_display = ("code", "description")
    search_fields = ("code", "description")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
