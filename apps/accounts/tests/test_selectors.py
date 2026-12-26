"""Lectura del catálogo de cuentas (006, research R9; FR-004, FR-008 y FR-009)."""

from datetime import date

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.accounts import selectors
from apps.accounts.models import User
from apps.authz.models import Permission, Role, RolePermission
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db


def account(username, *roles, **extra):
    user = User.objects.create_user(username, **extra)
    # Uno por uno: un nombre mal escrito debe fallar, no dejar la cuenta sin ese rol.
    set_user_roles(user, [Role.objects.get(name=name) for name in roles])
    return user


def employee(number, first_name="Zoe", last_name="Prueba", **extra):
    data = {
        "position": "Puesto",
        "email": f"e{number}@empresa.test",
        "phone": "555",
        "birth_date": date(1990, 1, 1),
        "hire_date": date(2020, 1, 1),
    }
    data.update(extra)
    return Employee.objects.create(
        employee_number=f"E-{number}", first_name=first_name, last_name=last_name, **data
    )


def linked(username, number, *roles, **data):
    user = account(username, *roles)
    employee(number, user=user, **data)
    return user


def names(viewer, **filters):
    return [user.username for user in selectors.account_directory(viewer, **filters)]


@pytest.fixture
def viewer():
    """Persona de TI que consulta; sin empleado y la última en el orden."""
    return account("zzti", "TI")


# --- permiso ---


@pytest.mark.parametrize("roles", [("RH",), ("Jefe",), ()])
def test_without_users_view_the_list_is_empty(viewer, roles):
    assert names(account("otra", *roles)) == []


def test_a_user_without_roles_sees_nothing(viewer):
    assert names(User.objects.create_user("sinrol")) == []


def test_it_sees_every_account(viewer):
    account("ana")

    assert names(viewer) == ["ana", "zzti"]


def test_an_inactive_it_user_sees_nothing(viewer):
    viewer.is_active = False
    viewer.save(update_fields=["is_active"])

    assert names(viewer) == []


def test_another_role_granted_users_view_sees_the_accounts(viewer):
    RolePermission.objects.create(
        role=Role.objects.get(name="RH"),
        permission=Permission.objects.get(code="users.view"),
        scope="all",
    )

    assert names(account("rh", "RH")) == ["rh", "zzti"]


# --- orden ---


def test_the_order_is_by_username_not_by_name(viewer):
    linked("carla", 1, first_name="Alba")
    linked("alberto", 2, first_name="Zulema")
    account("beto")

    assert names(viewer) == ["alberto", "beto", "carla", "zzti"]


# --- búsqueda ---


@pytest.mark.parametrize("q", ["LOPEZ", "lópez", " López "])
def test_search_ignores_case_accents_and_outer_spaces(viewer, q):
    linked("uno", 1, last_name="López")
    linked("dos", 2, last_name="Lopez")
    linked("tres", 3, last_name="Pérez")

    assert names(viewer, q=q) == ["dos", "uno"]


@pytest.mark.parametrize("q", ["Ana López", "lópez  ana"])
def test_every_word_must_match_in_any_field(viewer, q):
    linked("uno", 1, first_name="Ana María", last_name="López Pérez")
    linked("dos", 2, first_name="Ana", last_name="Ruiz")
    linked("tres", 3, first_name="Luis", last_name="López")

    assert names(viewer, q=q) == ["uno"]


def test_search_by_part_of_the_username(viewer):
    linked("mgarcia", 1)
    account("garciaz")
    account("otro")

    assert names(viewer, q="arci") == ["garciaz", "mgarcia"]


def test_search_by_employee_email(viewer):
    linked("uno", 1, email="compras@empresa.test")
    linked("dos", 2)

    assert names(viewer, q="compras@") == ["uno"]


def test_search_never_uses_the_employee_number(viewer):
    linked("uno", "777", email="uno@empresa.test")

    assert names(viewer, q="E-777") == []
    assert names(viewer, q="777") == []


def test_search_never_uses_the_legacy_email(viewer):
    account("uno", legacy_email="viejo@correo.test")

    assert names(viewer, q="viejo") == []


def test_the_stored_name_of_an_account_with_employee_is_hidden(viewer):
    user = account("uno", first_name="Oculto", last_name="Guardado")
    employee(1, user=user)

    assert names(viewer, q="oculto") == []
    assert names(viewer, q="guardado") == []


@pytest.mark.parametrize("q", ["Bruno", "salas", "bruno salas", "portero", "portero salas"])
def test_an_account_without_employee_is_found_by_own_name_or_username(viewer, q):
    account("portero", first_name="Bruno", last_name="Salas")
    account("otro")

    assert names(viewer, q=q) == ["portero"]


@pytest.mark.parametrize("q, expected", [("%", ["pct"]), ("_", ["con_guion"])])
def test_like_wildcards_are_literal(viewer, q, expected):
    account("pct", last_name="100%")
    account("con_guion")
    account("normal")

    assert names(viewer, q=q) == expected


# --- filtros ---


def test_filter_by_a_role_does_not_repeat_accounts_with_several(viewer):
    account("ambos", "RH", "Jefe")
    account("solorh", "RH")
    account("base")

    assert names(viewer, role=Role.objects.get(name="RH")) == ["ambos", "solorh"]


@pytest.mark.parametrize("base_name", ["Empleado", "Colaborador"])
def test_filter_by_the_base_role_brings_only_accounts_without_another(viewer, base_name):
    Role.objects.filter(system_key=Role.BASE).update(name=base_name)
    account("base")
    account("conrh", "RH")
    User.objects.create_user("sinrol")

    assert names(viewer, role=Role.objects.get(system_key=Role.BASE)) == ["base"]


def test_filter_by_branch_and_department_leaves_out_accounts_without_employee(viewer):
    main, north = Branch.objects.create(name="Matriz"), Branch.objects.create(name="Norte")
    finance = Department.objects.create(name="Finanzas")
    systems = Department.objects.create(name="Sistemas")
    linked("uno", 1, branch=main, department=finance)
    linked("dos", 2, branch=north, department=systems)
    linked("tres", 3)
    account("sinempleado")

    assert names(viewer) == ["dos", "sinempleado", "tres", "uno", "zzti"]
    assert names(viewer, branch=main) == ["uno"]
    assert names(viewer, department=systems) == ["dos"]


def test_filter_by_state_of_the_account(viewer):
    account("activa")
    account("baja", is_active=False)

    assert names(viewer) == ["activa", "zzti"]
    assert names(viewer, active=False) == ["baja"]


def test_all_filters_combine(viewer):
    main, north = Branch.objects.create(name="Matriz"), Branch.objects.create(name="Norte")
    finance = Department.objects.create(name="Finanzas")
    systems = Department.objects.create(name="Sistemas")
    here = {"branch": main, "department": finance, "last_name": "López"}
    linked("buena", 1, "RH", "TI", **here)
    linked("sinrolrh", 2, **here)
    linked("otrasucursal", 3, "RH", **{**here, "branch": north})
    linked("otrodepto", 4, "RH", **{**here, "department": systems})
    linked("otronombre", 5, "RH", **{**here, "last_name": "Ruiz"})
    off = linked("desactivada", 6, "RH", **here)
    off.is_active = False
    off.save(update_fields=["is_active"])

    assert names(
        viewer,
        q="lopez",
        role=Role.objects.get(name="RH"),
        branch=main,
        department=finance,
        active=True,
    ) == ["buena"]


# --- consultas ---


def read_cards(viewer):
    """Todo lo que muestra una tarjeta, con la cuenta de consultas que costó."""
    with CaptureQueriesContext(connection) as queries:
        cards = []
        for user in selectors.account_directory(viewer):
            person = getattr(user, "employee", None)
            cards.append(
                (
                    user.username,
                    user.display_name,
                    person and person.department and person.department.name,
                    person and person.branch and person.branch.name,
                    [link.role.name for link in user.user_roles.all()],
                )
            )
    return cards, len(queries)


def test_reading_the_cards_costs_the_same_queries_for_any_number(viewer):
    branch = Branch.objects.create(name="Matriz")
    department = Department.objects.create(name="Finanzas")
    linked("a0", 0, "TI", "RH", first_name="Ana", branch=branch, department=department)
    names(viewer)  # los permisos de quien consulta se cargan una sola vez
    two, queries_for_two = read_cards(viewer)

    for number in range(1, 9):
        if number % 2:
            linked(f"a{number}", number, "RH", branch=branch, department=department)
        else:
            account(f"a{number}", first_name="Sin", last_name="Empleado")
    ten, queries_for_ten = read_cards(viewer)

    assert (len(two), len(ten)) == (2, 10)
    assert two[0] == ("a0", "Ana Prueba", "Finanzas", "Matriz", ["Empleado", "RH", "TI"])
    assert ten[2] == ("a2", "Sin Empleado", None, None, ["Empleado"])
    assert queries_for_two == queries_for_ten == 2
