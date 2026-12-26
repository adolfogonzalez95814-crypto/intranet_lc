"""Fechas con tres listas: día, mes y año (spec 005, FR-036 y research R6)."""

import datetime
import re
from html import unescape

import pytest
from django import forms
from django.contrib.auth.decorators import login_not_required
from django.http import HttpResponse
from django.urls import path
from django.utils import translation

from apps.core.widgets import DateListsWidget

MONTHS = [
    "Enero",
    "Febrero",
    "Marzo",
    "Abril",
    "Mayo",
    "Junio",
    "Julio",
    "Agosto",
    "Septiembre",
    "Octubre",
    "Noviembre",
    "Diciembre",
]


class DateForm(forms.Form):
    born = forms.DateField(widget=DateListsWidget(years=range(1992, 1988, -1)))


@login_not_required
def show(request):
    return HttpResponse(str(DateForm()["born"]))


urlpatterns = [path("fecha/", show)]


def lists_of(html):
    """Cada lista: nombre, atributos, opciones y lo elegido, en el orden en que se ven."""
    result = []
    for attrs, body in re.findall(r"<select ([^>]*)>(.*?)</select>", html, re.S):
        options = re.findall(r'<option value="([^"]*)"( selected)?>([^<]*)</option>', body)
        result.append(
            {
                "attrs": dict(re.findall(r'([\w-]+)="([^"]*)"', attrs)),
                "options": [(value, unescape(text)) for value, _, text in options],
                "chosen": [unescape(text) for _, selected, text in options if selected],
            }
        )
    return result


def chosen(form):
    return [entry["chosen"] for entry in lists_of(str(form["born"]))]


def sent(day, month, year):
    return DateForm({"born_day": day, "born_month": month, "born_year": year})


def assert_day_month_year_in_spanish(html):
    day, month, year = lists_of(html)
    assert [d["attrs"]["name"] for d in (day, month, year)] == [
        "born_day",
        "born_month",
        "born_year",
    ]
    assert day["options"] == [("", "Día"), *((str(n), str(n)) for n in range(1, 32))]
    assert month["options"] == [("", "Mes"), *((str(n), m) for n, m in enumerate(MONTHS, 1))]
    assert year["options"] == [("", "Año"), *((str(n), str(n)) for n in (1992, 1991, 1990, 1989))]


@pytest.mark.parametrize("language", ["es-mx", "en"])
def test_order_and_texts_do_not_depend_on_the_active_language(language):
    with translation.override(language):
        assert_day_month_year_in_spanish(str(DateForm()["born"]))


@pytest.mark.urls(__name__)
def test_order_and_texts_do_not_depend_on_the_browser(client, settings):
    # `LocaleMiddleware` no está en el proyecto; si un día entra, las fechas no deben cambiar.
    settings.MIDDLEWARE = ["django.middleware.locale.LocaleMiddleware", *settings.MIDDLEWARE]

    response = client.get("/fecha/", headers={"Accept-Language": "en"})

    assert response.headers["Content-Language"] == "en"
    assert_day_month_year_in_spanish(response.content.decode())


def test_each_list_has_its_own_accessible_name_and_id():
    lists = lists_of(str(DateForm()["born"]))
    assert [entry["attrs"]["aria-label"] for entry in lists] == ["Día", "Mes", "Año"]
    assert [entry["attrs"]["id"] for entry in lists] == [
        "id_born_day",
        "id_born_month",
        "id_born_year",
    ]
    assert DateForm()["born"].id_for_label == "id_born_day"


def test_the_ui_name_goes_on_the_group_and_the_rest_on_each_list():
    class NamedForm(forms.Form):
        born = forms.DateField(
            widget=DateListsWidget(years=[1990], attrs={"data-ui": "birth-date-input"})
        )

    html = str(NamedForm({"born_day": "", "born_month": "", "born_year": ""})["born"])

    assert html.count('data-ui="birth-date-input"') == 1
    assert re.match(r'\s*<div class="date-lists" data-ui="birth-date-input">', html)
    for entry in lists_of(html):
        assert entry["attrs"]["aria-invalid"] == "true"


@pytest.mark.parametrize("language", ["es-mx", "en"])
def test_a_valid_date_is_read_as_chosen(language):
    with translation.override(language):
        form = sent("5", "3", "1990")
        assert form.is_valid(), form.errors
    assert form.cleaned_data["born"] == datetime.date(1990, 3, 5)


@pytest.mark.parametrize("language", ["es-mx", "en"])
@pytest.mark.parametrize(
    ("parts", "kept"),
    [
        (("31", "2", "1990"), [["31"], ["Febrero"], ["1990"]]),
        (("5", "", "1990"), [["5"], ["Mes"], ["1990"]]),
        (("", "3", "1990"), [["Día"], ["Marzo"], ["1990"]]),
        (("5", "3", ""), [["5"], ["Marzo"], ["Año"]]),
    ],
    ids=["31-de-febrero", "sin-mes", "sin-dia", "sin-año"],
)
def test_impossible_or_incomplete_dates_are_rejected_and_keep_what_was_chosen(
    language, parts, kept
):
    with translation.override(language):
        form = sent(*parts)
        assert form.errors.as_data()["born"][0].code == "invalid"
        assert "born" not in form.cleaned_data
        assert chosen(form) == kept


def test_an_empty_date_is_reported_as_required():
    form = sent("", "", "")
    assert form.errors.as_data()["born"][0].code == "required"
    assert chosen(form) == [["Día"], ["Mes"], ["Año"]]


@pytest.mark.parametrize(
    ("year", "years"),
    [
        (1910, ["Año", "1992", "1991", "1990", "1989", "1910"]),
        (2030, ["Año", "2030", "1992", "1991", "1990", "1989"]),
    ],
)
def test_a_stored_year_out_of_the_list_is_shown(year, years):
    form = DateForm(initial={"born": datetime.date(year, 3, 5)})

    assert chosen(form) == [["5"], ["Marzo"], [str(year)]]
    assert [text for _, text in lists_of(str(form["born"]))[2]["options"]] == years
    # No se queda para el siguiente formulario.
    assert len(lists_of(str(DateForm()["born"]))[2]["options"]) == 5
