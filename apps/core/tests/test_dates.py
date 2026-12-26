from datetime import date

import pytest

from apps.core.dates import add_years, age_on


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 3, 4), 35),  # víspera
        (date(2026, 3, 5), 36),  # el día del cumpleaños
        (date(2026, 3, 6), 36),  # día siguiente
    ],
)
def test_age_changes_on_the_birthday(day, expected):
    assert age_on(date(1990, 3, 5), day) == expected


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 2, 28), 25),  # no bisiesto: todavía no cumple
        (date(2026, 3, 1), 26),  # no bisiesto: cumple el 1 de marzo
        (date(2028, 2, 28), 27),  # bisiesto: espera al 29
        (date(2028, 2, 29), 28),
    ],
)
def test_age_of_someone_born_on_february_29(day, expected):
    assert age_on(date(2000, 2, 29), day) == expected


@pytest.mark.parametrize(
    ("day", "years", "expected"),
    [
        (date(2008, 3, 5), 18, date(2026, 3, 5)),
        (date(2026, 3, 5), -18, date(2008, 3, 5)),
        (date(2026, 3, 5), 0, date(2026, 3, 5)),
        (date(2000, 2, 29), 26, date(2026, 3, 1)),
        (date(2000, 2, 29), 28, date(2028, 2, 29)),
        (date(2028, 2, 29), -18, date(2010, 3, 1)),
        (date(2028, 2, 29), -28, date(2000, 2, 29)),
        (date(2026, 2, 28), 2, date(2028, 2, 28)),  # el 28 no se convierte en 29
    ],
)
def test_add_years(day, years, expected):
    assert add_years(day, years) == expected


@pytest.mark.parametrize("years", [1, 2, 3, 4, 18])
def test_both_functions_agree_on_the_birthday_of_february_29(years):
    """El día que da `add_years` es el primero en que `age_on` cuenta ese año."""
    birth = date(2000, 2, 29)
    birthday = add_years(birth, years)

    assert age_on(birth, birthday) == years
    assert age_on(birth, date.fromordinal(birthday.toordinal() - 1)) == years - 1
