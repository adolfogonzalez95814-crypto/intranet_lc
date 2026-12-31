"""Formulario de alta y edición de "Usuarios en sistema" (spec 006, US2 y US3; FR-013 a FR-018)."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.accounts.forms import AccountForm
from apps.accounts.tests.users_helpers import account, linked, shown
from apps.authz.models import Role
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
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


# --- edición (T624) ---

NOTICE = "Si lo cambia o lo quita, se generará una contraseña nueva."


def role_id(name):
    return Role.objects.get(name=name).pk


def person_of(user):
    return Employee.objects.get(user=user)


def edit_form(target, sent=None, own=False):
    return AccountForm(sent, instance=type(target).objects.get(pk=target.pk), own=own)


def opened(target, **changes):
    """Lo que enviaría la ventana recién abierta, con esos cambios."""
    seen, person, roles = shown(target)
    return {
        "username": person["username"],
        "employee": str(person["employee"].pk) if person["employee"] else "ninguno",
        "first_name": person["first_name"],
        "last_name": person["last_name"],
        "roles": [str(r.pk) for r in roles],
        "seen_state": seen,
        **changes,
    }


def test_edit_form_comes_loaded():
    ana = linked("ana.lopez", "1024", "Empleado", "Jefe")

    form = edit_form(ana)

    assert form["username"].value() == "ana.lopez"
    assert form["employee"].value() == str(person_of(ana).pk)
    assert form["roles"].value() == [role_id("Jefe")]
    assert form["seen_state"].value() == shown(ana)[0]


def test_account_without_employee_comes_with_its_name():
    user = account("proveedor", "Empleado", first_name="Pedro", last_name="Externo")

    form = edit_form(user)

    assert form["employee"].value() == "ninguno"
    assert (form["first_name"].value(), form["last_name"].value()) == ("Pedro", "Externo")


@pytest.mark.parametrize(("active", "suffix"), [(True, ""), (False, " · Dado de baja")])
def test_the_current_employee_is_offered_and_stays_valid(active, suffix):
    ana = linked("ana.lopez", "1024", "Empleado", is_active=active)
    free = employee("2000", "Zoe", "Zavala")
    person = person_of(ana)

    assert options(edit_form(ana))[2:] == [
        (str(person.pk), f"Ana Prueba (E-1024){suffix}"),
        (str(free.pk), "Zoe Zavala (E-2000)"),
    ]
    assert valid(edit_form(ana, opened(ana)))["employee"] == person


def test_its_own_username_is_not_taken():
    ana = linked("ana.lopez", "1024", "Empleado")
    account("beto", "Empleado")

    assert valid(edit_form(ana, opened(ana, username="ANA.Lopez")))["username"] == "ana.lopez"
    assert list(errors(edit_form(ana, opened(ana, username="Beto")))) == ["username"]


@pytest.mark.parametrize("sent", ["Otro", "a" * 151])
def test_stored_names_survive_an_account_with_employee(sent):
    ana = linked("ana.lopez", "1024", "Empleado")
    ana.first_name, ana.last_name = "Anita", "López"
    ana.save()

    assert edit_form(ana)["first_name"].value() == "Anita"
    cleaned = valid(edit_form(ana, opened(ana, first_name=sent, last_name=sent)))

    assert (cleaned["first_name"], cleaned["last_name"]) == ("Anita", "López")


def test_redrawn_window_keeps_the_state_it_was_opened_with():
    ana = linked("ana.lopez", "1024", "Empleado")
    sent = opened(ana, username="")
    ana.first_name = "Cambiado"
    ana.save()

    form = edit_form(ana, sent)

    assert list(errors(form)) == ["username"]
    assert form["seen_state"].value() == sent["seen_state"] != shown(ana)[0]


def test_employee_of_the_opened_window_reaches_the_service():
    """Aunque ya no se pueda vincular: el servicio avisa de que los datos cambiaron."""
    ana = linked("ana.lopez", "1024", "Empleado")
    sent = opened(ana)
    person = person_of(ana)
    Employee.objects.filter(pk=person.pk).update(user=account("otra", "Empleado"))

    assert valid(edit_form(ana, sent))["employee"] == person


def test_employee_taken_in_between_is_rejected_under_its_field():
    ana = linked("ana.lopez", "1024", "Empleado")
    other = linked("beto", "0002", "Empleado")

    form = edit_form(ana, opened(ana, employee=str(person_of(other).pk)))

    assert errors(form) == {"employee": [TAKEN]}


@pytest.mark.parametrize("state", ["", "x", "[]", "{}", "1", '["a", "b"]'])
def test_garbage_state_does_not_break_the_form(state):
    ana = linked("ana.lopez", "1024", "Empleado")

    assert valid(edit_form(ana, opened(ana, seen_state=state)))["seen_state"] == state


def disabled(form, name):
    """Los controles del campo van deshabilitados en la página."""
    assert not form.fields[name].disabled  # Django descartaría en silencio lo enviado
    html = str(form[name])
    controls = html.count("<input") + html.count("<select")
    assert html.count(" disabled") in (0, controls)
    return " disabled" in html


def test_own_account_cannot_change_roles_nor_employee():
    own = linked("yo", "0001", "TI")
    other = linked("beto", "0002", "Empleado")

    assert disabled(edit_form(own, own=True), "roles")
    assert disabled(edit_form(own, own=True), "employee")
    assert not disabled(edit_form(other), "roles")
    assert not disabled(edit_form(other), "employee")


def test_own_account_without_employee_can_choose_one():
    own = account("yo", "TI")

    form = edit_form(own, own=True)

    assert disabled(form, "roles")
    assert not disabled(form, "employee")


def test_own_values_not_sent_are_the_stored_ones():
    own = linked("yo", "0001", "TI")
    sent = opened(own)
    del sent["employee"], sent["roles"]
    set_user_roles(own, [Role.objects.get(name="TI"), Role.objects.get(name="Jefe")])

    form = edit_form(own, sent, own=True)
    cleaned = valid(form)

    assert cleaned["employee"] == person_of(own)
    assert sorted(r.name for r in cleaned["roles"]) == ["Jefe", "TI"]
    assert form["employee"].value() == str(person_of(own).pk)


def test_own_values_sent_different_reach_the_service():
    own = linked("yo", "0001", "TI")
    sent = opened(own, employee="ninguno", roles=[str(role_id("Jefe"))])

    cleaned = valid(edit_form(own, sent, own=True))

    assert cleaned["employee"] is None
    assert [r.name for r in cleaned["roles"]] == ["Jefe"]


def test_values_not_sent_for_another_account_are_not_filled_in():
    ana = linked("ana.lopez", "1024", "Empleado", "Jefe")
    sent = opened(ana)
    del sent["roles"]

    assert list(valid(edit_form(ana, sent))["roles"]) == []
    del sent["employee"]
    assert errors(edit_form(ana, sent)) == {"employee": [UNCHOSEN]}


def test_password_notice_only_when_the_employee_can_be_changed():
    own = linked("yo", "0001", "TI")
    ana = linked("ana.lopez", "1024", "Empleado")
    loose = account("proveedor", "Empleado")

    assert edit_form(ana).fields["employee"].help_text == NOTICE
    assert edit_form(own, own=True).fields["employee"].help_text == ""
    assert edit_form(loose).fields["employee"].help_text == ""
    assert AccountForm().fields["employee"].help_text == ""
