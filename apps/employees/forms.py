from django import forms
from django.http import QueryDict
from django.utils import timezone

from apps.authz.authorize import authorize
from apps.core.listing import DEFAULT_PAGE_SIZE, PAGE_SIZES, ListedChoiceField
from apps.core.widgets import DateListsWidget
from apps.org.selectors import all_branches, all_departments, assignable_branches

from .models import Employee
from .selectors import assignable_managers

# El primero es el inicial.
STATUS_CHOICES = (("activos", "Activos"), ("bajas", "Dados de baja"))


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

    def __init__(self, data, *, user):
        super().__init__(data)
        # Sin `employees.manage` el campo no existe: un `?estado=` escrito a mano no hace nada.
        if authorize(user, "employees.manage"):
            self.fields["estado"] = forms.ChoiceField(choices=STATUS_CHOICES, required=False)

    def effective(self):
        """Los valores que valen: un campo inválido se descarta solo, sin arrastrar a los demás."""
        self.is_valid()
        data = self.cleaned_data
        return {
            "q": data.get("q", ""),
            "branch": data.get("sucursal"),
            "department": data.get("departamento"),
            "page_size": data.get("mostrar", DEFAULT_PAGE_SIZE),
            "deactivated": data.get("estado") == "bajas",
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
        if values["deactivated"]:
            params["estado"] = "bajas"
        params["mostrar"] = values["page_size"]
        return params


# Lo que puede traer una vuelta al directorio. Más largo que esto no lo arma la intranet: la
# búsqueda admite 100 caracteres.
BACK_PARAMS = ("q", "sucursal", "departamento", "estado", "mostrar", "pagina")
MAX_BACK_LENGTH = 2000


def back_to_directory(values, *, user):
    """La consulta con la que se vuelve al directorio, rehecha desde los `volver` recibidos.

    Solo pasan filtros válidos, así que nunca lleva a otra dirección ni crece al arrastrarla.
    Cadena vacía: el directorio sin nada.
    """
    if len(values) != 1 or len(values[0]) > MAX_BACK_LENGTH:
        return ""
    # Antes de interpretarla: con más separadores que parámetros hay algo repetido o ajeno.
    if values[0].count("&") >= len(BACK_PARAMS):
        return ""
    data = QueryDict(values[0])
    if data.keys().isdisjoint(BACK_PARAMS) or any(len(found) > 1 for _, found in data.lists()):
        return ""
    params = DirectoryFilterForm(data, user=user).link_params()
    page = data.get("pagina", "")
    if page.isascii() and page.isdigit() and len(page) <= 9 and int(page):
        params["pagina"] = int(page)
    return params.urlencode()


class EmployeeBaseForm(forms.ModelForm):
    """Lo común a la consola y a la intranet: los campos y las sucursales asignables (FR-007)."""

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


class EmployeeAdminForm(EmployeeBaseForm):
    """Formulario de la consola."""


class ManagerChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        label = f"{obj.first_name} {obj.last_name} ({obj.employee_number})"
        return label if obj.is_active else f"{label} · Dado de baja"


class EmployeeForm(EmployeeBaseForm):
    """Alta y edición desde la intranet (005 research R12)."""

    PLACEHOLDERS = {
        "employee_number": "1024",
        "position": "Puesto del empleado",
        "first_name": "Nombre del empleado",
        "last_name": "Apellidos del empleado",
        "email": "correo@empresa.com",
        "phone": "+00 000 000 000",
    }

    class Meta(EmployeeBaseForm.Meta):
        # El orden de la ventana, por filas; no es el de la consola.
        fields = [
            "employee_number",
            "position",
            "first_name",
            "last_name",
            "email",
            "phone",
            "birth_date",
            "hire_date",
            "department",
            "branch",
            "manager",
        ]
        labels = {"email": "Correo empresarial", "phone": "Teléfono empresarial"}
        help_texts = {"email": "Es el correo con el que la persona entra a la intranet."}
        widgets = {"phone": forms.TelInput}
        field_classes = {"manager": ManagerChoiceField}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Obligatorios solo aquí: el modelo y la consola los dejan opcionales.
        for name, empty_label in (
            ("department", "Seleccione un departamento"),
            ("branch", "Seleccione una sucursal"),
        ):
            self.fields[name].required = True
            self.fields[name].empty_label = empty_label
        self.fields["department"].queryset = all_departments()
        self.fields["manager"].empty_label = "Sin jefe directo"
        self.fields["manager"].queryset = assignable_managers(self.instance)

        # Los años salen de hoy, así que no pueden fijarse al declarar la clase.
        year = timezone.localdate().year
        for name, newest, oldest in (
            ("birth_date", year - 17, year - 100),
            ("hire_date", year + 1, year - 82),
        ):
            self.fields[name].widget = DateListsWidget(years=range(newest, oldest - 1, -1))
            self.fields[name].widget.is_required = self.fields[name].required

        for name, field in self.fields.items():
            field.widget.attrs["data-ui"] = f"{name.replace('_', '-')}-input"
        for name, placeholder in self.PLACEHOLDERS.items():
            self.fields[name].widget.attrs.update(placeholder=placeholder, autocomplete="off")
        self.fields["employee_number"].widget.attrs["autofocus"] = True
