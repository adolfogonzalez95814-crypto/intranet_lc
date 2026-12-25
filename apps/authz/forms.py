"""Formularios de roles para la consola de TI."""

from django import forms
from django.forms.models import BaseInlineFormSet

from .models import Role
from .selectors import permissions_of
from .services import permissions_state


class RoleForm(forms.ModelForm):
    # Lo que mostró la página: el servicio rechaza el envío si ya no es así.
    permissions_state = forms.CharField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = Role
        fields = ("name", "description")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["permissions_state"].initial = permissions_state(
                permissions_of(self.instance)
            )


class RolePermissionFormSet(BaseInlineFormSet):
    def clean(self):
        """Señala el permiso repetido en su campo; Django lo diría arriba de la tabla (FR-002)."""
        seen = set()
        for form in self.forms:
            permission = form.cleaned_data.get("permission")
            # `deleted_forms` queda vacía si otra fila tiene un error: se pregunta fila por fila.
            if permission is None or self._should_delete_form(form):
                continue
            if permission in seen:
                form.add_error("permission", "Cada permiso aparece una sola vez por rol.")
            seen.add(permission)
        super().clean()
