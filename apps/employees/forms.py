from django import forms
from django.http import QueryDict

from apps.org.selectors import all_branches, all_departments, assignable_branches

from .models import Employee

PAGE_SIZES = (6, 12, 24, 48)
DEFAULT_PAGE_SIZE = 12


class ListedChoiceField(forms.ModelChoiceField):
    """Valida contra la lista que la pantalla dibuja de todos modos.

    `ModelChoiceField` haría otra consulta por cada filtro puesto y se pasaría del tope de 10.
    """

    def to_python(self, value):
        if value in self.empty_values:
            return None
        for record in self.queryset:  # el queryset guarda lo leído
            if str(record.pk) == value:
                return record
        raise forms.ValidationError(self.error_messages["invalid_choice"], code="invalid_choice")


class DirectoryFilterForm(forms.Form):
    """Búsqueda, filtros y tamaño de página que viajan en la dirección del directorio.

    No se dibuja: un formulario con datos repetiría el valor inválido. La plantilla pinta los
    controles con `effective()`, que es lo mismo que se aplica a la lista.
    """

    q = forms.CharField(max_length=100, required=False)
    sucursal = ListedChoiceField(queryset=all_branches(), required=False)
    departamento = ListedChoiceField(queryset=all_departments(), required=False)
    mostrar = forms.TypedChoiceField(
        choices=[(size, size) for size in PAGE_SIZES],
        coerce=int,
        empty_value=DEFAULT_PAGE_SIZE,
        required=False,
    )

    def effective(self):
        """Los valores que valen: un campo inválido se descarta solo, sin arrastrar a los demás."""
        self.is_valid()
        data = self.cleaned_data
        return {
            "q": data.get("q", ""),
            "branch": data.get("sucursal"),
            "department": data.get("departamento"),
            "page_size": data.get("mostrar", DEFAULT_PAGE_SIZE),
        }

    def link_params(self):
        """Lo que conservan los enlaces de página: solo valores efectivos, nada más."""
        values = self.effective()
        params = QueryDict(mutable=True)
        if values["q"]:
            params["q"] = values["q"]
        if values["branch"]:
            params["sucursal"] = values["branch"].pk
        if values["department"]:
            params["departamento"] = values["department"].pk
        params["mostrar"] = values["page_size"]
        return params


class EmployeeAdminForm(forms.ModelForm):
    """Formulario de la consola: solo ofrece sucursales activas y la que ya tiene (FR-007)."""

    class Meta:
        model = Employee
        # Sin `user` (se vincula desde el usuario, FR-016) ni `is_active` (solo lectura, FR-013).
        fields = [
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
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "branch" in self.fields:
            current = self.instance.branch if self.instance.branch_id else None
            self.fields["branch"].queryset = assignable_branches(current)
