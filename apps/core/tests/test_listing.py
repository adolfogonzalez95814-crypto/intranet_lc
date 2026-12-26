"""Piezas comunes de los listados con filtros y paginación (spec 006, research R11)."""

import pytest
from django import forms
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.core.listing import DEFAULT_PAGE_SIZE, PAGE_SIZES, ListedChoiceField
from apps.org.models import Branch
from apps.org.selectors import all_branches


class FilterForm(forms.Form):
    sucursal = ListedChoiceField(queryset=all_branches(), required=False)


@pytest.fixture
def branch(db):
    return Branch.objects.create(name="Sucursal de prueba")


def test_page_sizes():
    assert PAGE_SIZES == (6, 12, 24, 48)
    assert DEFAULT_PAGE_SIZE == 12


def test_a_listed_value_gives_its_record_without_another_query(branch):
    form = FilterForm({"sucursal": str(branch.pk)})
    # La pantalla dibuja la lista de todos modos: validar no debe costar una consulta más.
    list(form.fields["sucursal"].queryset)

    with CaptureQueriesContext(connection) as queries:
        assert form.is_valid()

    assert form.cleaned_data["sucursal"] == branch
    assert len(queries) == 0


@pytest.mark.parametrize("value", ["999999", "abc"])
def test_an_unlisted_value_is_invalid(branch, value):
    form = FilterForm({"sucursal": value})

    assert not form.is_valid()
    assert [e.code for e in form.errors.as_data()["sucursal"]] == ["invalid_choice"]
    assert "sucursal" not in form.cleaned_data


@pytest.mark.parametrize("data", [{}, {"sucursal": ""}])
def test_an_empty_value_is_none(branch, data):
    form = FilterForm(data)

    assert form.is_valid()
    assert form.cleaned_data["sucursal"] is None
