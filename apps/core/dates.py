"""Cálculos con fechas. El día de referencia llega de fuera: aquí no se lee "hoy"."""


def age_on(birth_date, day):
    """Años cumplidos en `day`.

    Comparar (mes, día) hace que quien nació un 29 de febrero cumpla el 1 de marzo en los años no
    bisiestos.
    """
    pending = (day.month, day.day) < (birth_date.month, birth_date.day)
    return day.year - birth_date.year - pending


def add_years(day, years):
    """El mismo día `years` años después (antes, si es negativo).

    Un 29 de febrero que cae en un año no bisiesto pasa al 1 de marzo, igual que en `age_on`.
    """
    year = day.year + years
    try:
        return day.replace(year=year)
    except ValueError:
        return day.replace(year=year, month=3, day=1)
