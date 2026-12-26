"""Lo que comparten los listados con filtros y paginación (spec 006, research R11)."""

from django import forms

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
