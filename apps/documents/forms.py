from django import forms
from django.http import QueryDict

from .files import NO_FILE
from .selectors import PENDING, PERSONAL, RESPONSIVE, UPLOADED

TAB_CHOICES = ((PERSONAL, "Personales"), (RESPONSIVE, "Responsivas"))
STATUS_CHOICES = ((UPLOADED, "Subido"), (PENDING, "Pendiente de subir"))


class SeenForm(forms.Form):
    """El archivo actual que la persona tenía a la vista al abrir la ventana (FR-014)."""

    visto = forms.CharField(required=False, widget=forms.HiddenInput)

    def seen(self):
        """El id visto, `None` si estaba pendiente y -1 (ninguno) si llegó alterado."""
        self.is_valid()
        # Django descarta un valor con caracteres nulos: también llegó alterado.
        value = self.cleaned_data.get("visto", "-1")
        if not value:
            return None
        try:
            return int(value)
        except ValueError:
            return -1


class UploadForm(SeenForm):
    """El archivo de la ventana de subir. No lo valida: lo hace el servicio, con los textos de
    data-model.md.
    """

    # `Field` y no `FileField`: este rechaza un archivo vacío con su propio mensaje.
    archivo = forms.Field(
        label="Archivo", widget=forms.FileInput, error_messages={"required": NO_FILE}
    )

    def __init__(self, *args, photo=False, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields["archivo"]
        field.widget.attrs["autofocus"] = True
        field.widget.attrs["accept"] = ".jpg,.jpeg,.png" if photo else ".pdf,.jpg,.jpeg,.png"
        field.help_text = "JPG o PNG de hasta 2 MB." if photo else "PDF, JPG o PNG de hasta 10 MB."


class RecordFilterForm(forms.Form):
    """Pestaña, búsqueda, estado y documento abierto que viajan en la dirección del expediente.

    No se dibuja, como el del directorio: la plantilla pinta los controles con `effective()`.
    """

    lista = forms.ChoiceField(choices=TAB_CHOICES, required=False)
    q = forms.CharField(max_length=100, required=False)
    estado = forms.ChoiceField(choices=STATUS_CHOICES, required=False)
    documento = forms.IntegerField(min_value=1, max_value=2**63 - 1, required=False)

    def effective(self):
        """Los valores que valen: un campo inválido se descarta solo, sin arrastrar a los demás."""
        self.is_valid()
        data = self.cleaned_data
        return {
            "tab": data.get("lista") or PERSONAL,
            "q": data.get("q", ""),
            "status": data.get("estado", ""),
            "document": data.get("documento"),
        }


def record_query(**values):
    """La parte `?…` de un enlace del expediente; lo vacío no viaja."""
    params = QueryDict(mutable=True)
    for name, value in values.items():
        if value:
            params[name] = value
    return params.urlencode()
