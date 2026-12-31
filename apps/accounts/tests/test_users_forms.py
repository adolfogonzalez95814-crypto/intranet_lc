"""Formulario del alta de "Usuarios en sistema" (spec 006, US2; FR-013 a FR-017)."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.accounts.forms import AccountForm
from apps.accounts.tests.users_helpers import account, linked
from apps.authz.models import Role
from apps.employees.tests.helpers import employee

pytestmark = pytest.mark.django_db

UNCHOSEN = 'Seleccione un empleado o "Sin empleado".'
TAKEN = "Ese empleado ya tiene usuario."
INACTIVE = "Ese empleado está dado de baja; reactívalo primero en el directorio."
FORMAT = "Use solo letras sin acentos, números y . _ - +, sin espacios ni @."


def data(**changes):
    return {"username": "ana.lopez", "employee": "ninguno", **changes}


def errors(form):
    assert not form.is_valid()
    return {name: list(messages) for name, messages in form.errors.items()}


def valid(form):
    assert form.is_valid(), form.errors
    return form.cleaned_data


def options(form):
    return [(str(value), label) for value, label in form.fields["employee"].widget.choices]


def test_fields_in_the_order_of_the_window():
    assert list(AccountForm().fields) == [
        "username",
        "employee",
        "first_name",
        "last_name",
        "roles",
    ]


@pytest.mark.parametrize(
    ("typed", "expected"),
    [("  ANA.Lopez ", "ana.lopez"), ("a_b-c+1", "a_b-c+1"), ("a" * 150, "a" * 150)],
)
def test_username_comes_out_normalised(typed, expected):
    assert valid(AccountForm(data(username=typed)))["username"] == expected


@pytest.mark.parametrize(
    ("typed", "message"),
    [
        ("", "Este campo es obligatorio."),
        ("   ", "Este campo es obligatorio."),
        ("ana lopez", FORMAT),
        ("ana@lopez", FORMAT),
        ("aná", FORMAT),
    ],
)
def test_username_rules(typed, message):
    assert errors(AccountForm(data(username=typed))) == {"username": [message]}


def test_username_longer_than_150():
    assert list(errors(AccountForm(data(username="a" * 151)))) == ["username"]


def test_username_is_unique_ignoring_case():
    account("ana.lopez", "Empleado")

    form = AccountForm(data(username=" ANA.LOPEZ "))

    assert errors(form) == {"username": ["Ya existe un usuario con ese nombre de usuario."]}


def test_employee_options_are_the_linkable_ones():
    zoe = employee("1025", "Zoe", "Alba")
    ana = employee("1024", "Ana", "López")
    linked("beto", "0002", "Empleado")
    employee("0003", is_active=False)

    assert options(AccountForm()) == [
        ("", "Seleccione un empleado…"),
        ("ninguno", "Sin empleado"),
        (str(zoe.pk), "Zoe Alba (E-1025)"),
        (str(ana.pk), "Ana López (E-1024)"),
    ]


def test_employee_chosen_or_none():
    ana = employee("1024")

    assert valid(AccountForm(data(employee=str(ana.pk))))["employee"] == ana
    assert valid(AccountForm(data(employee="ninguno")))["employee"] is None


@pytest.mark.parametrize("sent", [{}, {"employee": ""}])
def test_employee_must_be_chosen(sent):
    form = AccountForm({"username": "ana.lopez", **sent})

    assert errors(form) == {"employee": [UNCHOSEN]}


def test_employee_that_got_an_account_with_the_window_open():
    ana = employee("1024")
    ana.user = account("otra", "Empleado")
    ana.save()

    assert errors(AccountForm(data(employee=str(ana.pk)))) == {"employee": [TAKEN]}


def test_employee_deactivated_with_the_window_open():
    ana = employee("1024", is_active=False)

    assert errors(AccountForm(data(employee=str(ana.pk)))) == {"employee": [INACTIVE]}


@pytest.mark.parametrize("sent", ["abc", "999999", "-1", "²"])
def test_unknown_employee_is_an_invalid_choice(sent):
    messages = errors(AccountForm(data(employee=sent)))["employee"]

    assert len(messages) == 1
    assert messages[0].startswith("Escoja una opción válida.")


def test_names_are_optional_and_kept_without_employee():
    empty = valid(AccountForm(data()))
    assert (empty["first_name"], empty["last_name"]) == ("", "")

    typed = valid(AccountForm(data(first_name=" Pedro ", last_name="Externo")))
    assert (typed["first_name"], typed["last_name"]) == ("Pedro", "Externo")


def test_names_are_validated_without_employee():
    form = AccountForm(data(first_name="a" * 151))

    assert list(errors(form)) == ["first_name"]


@pytest.mark.parametrize("sent", ["Otro", "a" * 151])
def test_names_are_ignored_with_an_employee(sent):
    ana = employee("1024")

    cleaned = valid(AccountForm(data(employee=str(ana.pk), first_name=sent, last_name=sent)))

    assert (cleaned["first_name"], cleaned["last_name"]) == ("", "")


def test_hidden_names_never_add_errors():
    form = AccountForm(data(employee="", first_name="a" * 151))

    assert list(errors(form)) == ["employee"]


def test_roles_are_optional_and_never_the_base_one():
    offered = [label for _, label in AccountForm().fields["roles"].choices]

    assert offered == list(
        Role.objects.exclude(system_key=Role.BASE).order_by("name").values_list("name", flat=True)
    )
    assert "Empleado" not in offered
    assert list(valid(AccountForm(data()))["roles"]) == []


def test_chosen_roles():
    chosen = [Role.objects.get(name="Jefe"), Role.objects.get(name="RH")]

    cleaned = valid(AccountForm(data(roles=[str(r.pk) for r in chosen])))

    assert sorted(r.name for r in cleaned["roles"]) == ["Jefe", "RH"]


def test_base_role_cannot_be_sent():
    base = Role.objects.get(system_key=Role.BASE)

    assert list(errors(AccountForm(data(roles=[str(base.pk)])))) == ["roles"]


def test_queries_do_not_grow_with_the_options():
    def count():
        with CaptureQueriesContext(connection) as queries:
            form = AccountForm()
            str(form["employee"])
            str(form["roles"])
        return len(queries)

    employee("0001")
    few = count()
    for number in range(2, 12):
        employee(f"{number:04}")

    assert count() == few
