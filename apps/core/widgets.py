"""Controles de formulario comunes a toda la intranet."""

from django import forms

# Fijos y no traducidos por Django: con el idioma activo en inglés saldrían en inglés.
MONTHS = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}


class DateListsWidget(forms.SelectDateWidget):
    """Una fecha con tres listas: día, mes y año (`docs/ARQUITECTURA.md` §9.5).

    El de Django pone primero el mes en inglés, quita la opción vacía si el campo es obligatorio y
    deja en blanco un año guardado que no esté en `years`. Ninguno de los dos valida los límites.
    """

    template_name = "core/widgets/date_lists.html"

    def __init__(self, attrs=None, years=None):
        super().__init__(attrs, years=years, months=MONTHS)

    def get_context(self, name, value, attrs):
        # Se salta el de `SelectDateWidget`, que es el que arma las listas según el idioma.
        context = super(forms.SelectDateWidget, self).get_context(name, value, attrs)
        widget = context["widget"]
        # `data-ui` nombra al conjunto; lo demás (`required`, `aria-invalid`…), a cada lista.
        list_attrs = dict(widget["attrs"])
        widget["data_ui"] = list_attrs.pop("data-ui", None)
        id_ = list_attrs.get("id", f"id_{name}")
        date = widget["value"]
        years = list(self.years)
        if date["year"] and date["year"] not in years:
            years = sorted([*years, date["year"]], reverse=True)
        widget["subwidgets"] = [
            forms.Select(choices=[("", label), *options]).get_context(
                f"{name}_{part}",
                date[part],
                {**list_attrs, "id": f"{id_}_{part}", "aria-label": label},
            )["widget"]
            for part, label, options in (
                ("day", "Día", [(day, day) for day in range(1, 32)]),
                ("month", "Mes", self.months.items()),
                ("year", "Año", [(year, year) for year in years]),
            )
        ]
        return context

    def id_for_label(self, id_):
        return f"{id_}_day" if id_ else id_
