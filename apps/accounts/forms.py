from django import forms
from django.contrib.auth.forms import AdminPasswordChangeForm, AuthenticationForm
from django.contrib.auth.forms import UserChangeForm as DjangoUserChangeForm
from django.http import QueryDict
from django.views.decorators.debug import sensitive_variables

from apps.authz.models import Role
from apps.authz.selectors import all_roles, assignable_roles, roles_of
from apps.core.listing import DEFAULT_PAGE_SIZE, PAGE_SIZES, ListedChoiceField
from apps.employees.models import Employee
from apps.employees.selectors import linkable_employees
from apps.org.selectors import all_branches, all_departments

from .models import User, join_name
from .services import access_state, edit_state, link_block, seen_employee, set_password

GENERIC_LOGIN_ERROR = "Usuario o contraseña incorrectos"
# Valor de "Sin empleado": la opción sin valor es la de no haber elegido (006 research R7).
NO_EMPLOYEE = "ninguno"
NEW_PASSWORD_NOTICE = "Si lo cambia o lo quita, se generará una contraseña nueva."
# El primero es el inicial.
ACCOUNT_STATUS_CHOICES = (("activas", "Activas"), ("desactivadas", "Desactivadas"))


class LoginForm(AuthenticationForm):
    """Acceso con el nombre de usuario o el correo del empleado vinculado (spec 003, FR-021).

    El campo es de texto: no se valida formato de correo (FR-035). Todo fallo de credenciales
    dice lo mismo (FR-023); quien resuelve la cuenta es `UsernameOrEmailBackend`.
    """

    username = forms.CharField(
        label="Usuario o correo",
        widget=forms.TextInput(
            attrs={
                "autofocus": True,
                "autocomplete": "username",
                "placeholder": "usuario o nombre@lopezcastro.com",
                "data-ui": "email-input",
                "class": "login-field__input",
            }
        ),
    )
    password = forms.CharField(
        label="Contraseña",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "current-password",
                "placeholder": "••••••••",
                "data-ui": "password-input",
                "class": "login-field__input",
            }
        ),
    )
    error_messages = {
        "invalid_login": GENERIC_LOGIN_ERROR,
        "inactive": GENERIC_LOGIN_ERROR,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Django pone el límite del nombre de usuario (150); aquí también se escribe un correo.
        max_length = Employee._meta.get_field("email").max_length
        self.fields["username"].max_length = max_length
        self.fields["username"].widget.attrs["maxlength"] = max_length

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()


class AccountFilterForm(forms.Form):
    """Lo que viaja en la dirección de "Usuarios en sistema" (006 FR-008 a FR-010).

    No se dibuja: un formulario con datos repetiría el valor inválido. La plantilla pinta los
    controles con `effective()`, que es lo mismo que se aplica a la lista.
    """

    q = forms.CharField(max_length=100, required=False)
    rol = ListedChoiceField(queryset=all_roles(), required=False)
    sucursal = ListedChoiceField(queryset=all_branches(), required=False)
    departamento = ListedChoiceField(queryset=all_departments(), required=False)
    estado = forms.ChoiceField(choices=ACCOUNT_STATUS_CHOICES, required=False)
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
            "role": data.get("rol"),
            "branch": data.get("sucursal"),
            "department": data.get("departamento"),
            "page_size": data.get("mostrar", DEFAULT_PAGE_SIZE),
            "deactivated": data.get("estado") == "desactivadas",
        }

    def link_params(self):
        """Lo que conservan los enlaces de página: solo valores efectivos, nada más."""
        values = self.effective()
        params = QueryDict(mutable=True)
        if values["q"]:
            params["q"] = values["q"]
        if values["role"]:
            params["rol"] = values["role"].pk
        if values["branch"]:
            params["sucursal"] = values["branch"].pk
        if values["department"]:
            params["departamento"] = values["department"].pk
        if values["deactivated"]:
            params["estado"] = "desactivadas"
        params["mostrar"] = values["page_size"]
        return params


class AccountForm(forms.ModelForm):
    """Alta y edición desde "Usuarios en sistema" (006 FR-013 a FR-018).

    Es un `ModelForm` para que valgan la normalización, las reglas y la unicidad del modelo. No
    guarda: `cleaned_data` va a `services.create_account` o `services.update_account`. Con una
    cuenta guardada en `instance` es la edición; `own` dice que es la de quien edita.
    """

    # La elección se comprueba en `clean_employee`, con sus propios mensajes: un `ChoiceField`
    # diría "opción no válida" de un empleado que dejó de estar libre con la ventana abierta.
    employee = forms.CharField(
        label="Empleado",
        widget=forms.Select(attrs={"data-ui": "employee-input"}),
        error_messages={"required": 'Seleccione un empleado o "Sin empleado".'},
    )
    roles = forms.ModelMultipleChoiceField(
        queryset=Role.objects.none(),
        required=False,
        label="Roles",
        widget=forms.CheckboxSelectMultiple,
    )
    # Solo al editar: lo que mostró la ventana al abrirse (FR-020).
    seen_state = forms.CharField(required=False, widget=forms.HiddenInput)
    field_order = ("username", "employee", "first_name", "last_name", "roles")
    # En la cuenta propia llegó algo que su ventana no envía: la vista lo niega (FR-018).
    own_tampered = False

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name")
        labels = {
            "username": "Nombre de usuario",
            "first_name": "Nombre",
            "last_name": "Apellidos",
        }

    def __init__(self, *args, own=False, **kwargs):
        super().__init__(*args, **kwargs)
        account = self.instance if self.instance.pk else None
        self._linkable = {str(person.pk): person for person in linkable_employees(account)}
        self.fields["roles"].queryset = assignable_roles()
        if account is None:
            del self.fields["seen_state"]
        else:
            self._load(account, own)
        self.fields["employee"].widget.choices = [
            ("", "Seleccione un empleado…"),
            (NO_EMPLOYEE, "Sin empleado"),
            *((pk, self._employee_label(person)) for pk, person in self._linkable.items()),
        ]
        for name in ("username", "first_name", "last_name"):
            self.fields[name].widget.attrs.update(
                {"data-ui": f"{name.replace('_', '-')}-input", "autocomplete": "off"}
            )
        self.fields["username"].widget.attrs.update(
            autofocus=True, autocapitalize="none", spellcheck="false"
        )

    def _load(self, account, own):
        """Datos de la edición. El empleado y los roles se leen una sola vez: lo que se ve y el
        estado que lo acompaña no pueden diferir."""
        current = next((p for p in self._linkable.values() if p.user_id == account.pk), None)
        roles = list(roles_of(account))
        chosen = [role.pk for role in roles if role.system_key != Role.BASE]
        self.initial.update(
            employee=str(current.pk) if current else NO_EMPLOYEE,
            roles=chosen,
            seen_state=edit_state(account, current, roles),
        )
        if current and not own:
            self.fields["employee"].help_text = NEW_PASSWORD_NOTICE
        if own:
            self._lock_own_fields(current, chosen)
        if self.is_bound:
            # El de la ventana puede haber dejado de ser el suyo: que llegue al servicio, que
            # avisa de que los datos cambiaron, y que no se pierda al volver a dibujar.
            seen = seen_employee(self.data.get("seen_state"))
            if seen and self.data.get("employee") == str(seen.pk):
                self._linkable.setdefault(str(seen.pk), seen)

    def _lock_own_fields(self, current, chosen):
        """Roles y empleado propios: se ven y no se editan (research R8).

        Solo en el HTML: con `disabled=True`, Django descartaría en silencio un envío manipulado.
        El navegador no envía un control deshabilitado, así que lo ausente es lo guardado. Lo que
        llega distinto se anota en `own_tampered` antes de validar: un valor que el formulario
        rechazaría es una manipulación igual.
        """
        stored = {"roles": [str(pk) for pk in chosen]}
        if current:
            stored["employee"] = str(current.pk)
        for name in stored:
            self.fields[name].widget.attrs["disabled"] = True
        if self.is_bound:
            data = self.data.copy()
            sent = {
                name: self.fields[name].widget.value_from_datadict(data, {}, name)
                for name in stored
                if name in data
            }
            # Con una ventana vieja, otro empleado no es una manipulación: el servicio avisa.
            same_window = data.get("seen_state") == self.initial["seen_state"]
            self.own_tampered = (
                "roles" in sent and set(sent["roles"]) != set(stored["roles"])
            ) or (same_window and "employee" in sent and sent["employee"] != stored["employee"])
            for name, value in stored.items():
                if name not in data:
                    # Un `QueryDict` guarda las listas con `setlist`.
                    put = data.__setitem__
                    if isinstance(value, list):
                        put = getattr(data, "setlist", put)
                    put(name, value)
            self.data = data

    def _employee_label(self, person):
        label = f"{join_name(person.first_name, person.last_name)} ({person.employee_number})"
        # Solo el que la cuenta ya tiene puede estar dado de baja.
        return label if person.is_active else f"{label} · Dado de baja"

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()

    def clean_employee(self):
        value = self.cleaned_data["employee"]
        if value == NO_EMPLOYEE:
            return None
        if value in self._linkable:
            return self._linkable[value]
        # Solo dígitos ASCII, y no miles: cualquier otra cosa no puede ser un id.
        is_id = value.isascii() and value.isdigit() and len(value) < 20
        reason = link_block(value) if is_id else None
        raise forms.ValidationError(reason or "Escoja una opción válida.")

    def clean(self):
        data = super().clean()
        # Sin "Sin empleado", nombre y apellidos ni se ven: se ignoran, también si no valen, y
        # quedan los que la cuenta ya tenía.
        if self["employee"].value() != NO_EMPLOYEE:
            for name in ("first_name", "last_name"):
                self.errors.pop(name, None)
                data[name] = self.initial.get(name) or ""
        return data


class EmployeeLinkForm(forms.ModelForm):
    """Campo "Empleado": sin usuario y, al editar, el actual (FR-016, research R7).

    El vínculo vive en `Employee.user`, así que el formulario no lo guarda: lo guardan
    `services.create_user` / `services.update_user` con `cleaned_data["employee"]`.
    """

    employee = forms.ModelChoiceField(
        queryset=Employee.objects.none(), required=False, label="Empleado"
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        user = self.instance if self.instance.pk else None
        current = getattr(user, "employee", None) if user else None
        self.fields["employee"].queryset = linkable_employees(user)
        self.fields["employee"].initial = current.pk if current else None


class UserAddForm(EmployeeLinkForm):
    """Alta sin correo ni contraseña: la clave inicial la genera el sistema (FR-019)."""

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name")


class UserChangeForm(EmployeeLinkForm, DjangoUserChangeForm):
    """Edición con "Roles" en casillas; el acceso se da solo con roles (004 FR-005, FR-020).

    Las marcas de consola no aparecen: las deriva el rol TI. Los roles no son un campo del
    modelo: los guarda `services.update_user` con `cleaned_data["roles"]`.
    """

    roles = forms.ModelMultipleChoiceField(
        queryset=Role.objects.none(),
        required=False,
        label="Roles",
        widget=forms.CheckboxSelectMultiple,
        help_text=(
            "El rol Empleado lo tienen todas las cuentas y no se puede quitar; "
            "por eso no está en la lista."
        ),
    )
    # Lo que mostró la página: el servicio rechaza el envío si ya no es así.
    access_state = forms.CharField(required=False, widget=forms.HiddenInput)
    # La consola lo activa cuando quien edita es el dueño de la cuenta (B2, FR-034).
    own_account = False

    class Meta(DjangoUserChangeForm.Meta):
        model = User
        fields = (
            "username",
            "password",
            "first_name",
            "last_name",
            "is_active",
            "last_login",
            "date_joined",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["roles"].queryset = assignable_roles()
        if self.instance.pk:
            # Una sola lectura: las casillas y el estado que las acompaña no pueden diferir.
            current = list(roles_of(self.instance))
            self.fields["roles"].initial = [
                role.pk for role in current if role.system_key != Role.BASE
            ]
            self.fields["access_state"].initial = access_state(self.instance.is_active, current)
        if self.own_account:
            # Django ignora lo que se envíe en un campo deshabilitado.
            for name in ("roles", "is_active"):
                self.fields[name].disabled = True


class PasswordSetForm(AdminPasswordChangeForm):
    """Pantalla de contraseña de la consola, guardada por el servicio para que se audite."""

    def __init__(self, user, *args, actor, **kwargs):
        super().__init__(user, *args, **kwargs)
        self.actor = actor

    @sensitive_variables("password")
    def save(self, commit=True):
        usable = self.cleaned_data["set_usable_password"]
        password = self.cleaned_data["password1"] if usable else None
        set_password(self.actor, self.user, password)
        return self.user
