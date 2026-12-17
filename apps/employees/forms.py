from django import forms

from apps.org.selectors import assignable_branches

from .models import Employee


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
