from django import forms
from django.http import QueryDict

from .selectors import PENDING, PERSONAL, RESPONSIVE, UPLOADED

TAB_CHOICES = ((PERSONAL, "Personales"), (RESPONSIVE, "Responsivas"))
STATUS_CHOICES = ((UPLOADED, "Subido"), (PENDING, "Pendiente de subir"))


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
