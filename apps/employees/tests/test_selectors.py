from datetime import date

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.paginator import Paginator

from apps.accounts.models import User
from apps.authz.models import Permission, Role, RolePermission
from apps.authz.services import set_user_roles
from apps.employees import selectors
from apps.employees.models import Employee
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db


def account(username, *roles):
    user = User.objects.create_user(username)
    set_user_roles(user, Role.objects.filter(name__in=roles))
    return user


def employee(number, first_name="Ana", last_name="Prueba", **extra):
    data = {
        "position": "Puesto",
        # Sin apellidos en el dominio, para que la búsqueda no acierte por el correo.
        "email": f"e{number}@empresa.test",
        "phone": "555",
        "birth_date": date(1990, 1, 1),
        "hire_date": date(2020, 1, 1),
    }
    data.update(extra)
    return Employee.objects.create(
        employee_number=f"E-{number}", first_name=first_name, last_name=last_name, **data
    )


def set_base_view_scope(scope):
    """Lo que haría TI en `/admin` al ajustar el rol base."""
    RolePermission.objects.update_or_create(
        role=Role.objects.get(system_key=Role.BASE),
        permission=Permission.objects.get(code="employees.view"),
        defaults={"scope": scope},
    )


def ids(queryset):
    return [e.pk for e in queryset]


@pytest.fixture
def reader():
    """Cuenta solo con el rol base y sin empleado, para no salir en sus propios listados."""
    return account("lector")


# --- quién ve qué ---


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_who_manages_employees_also_sees_the_inactive_ones(role):
    active = employee(1)
    inactive = employee(2, is_active=False)

    assert set(ids(selectors.visible_employees(account("gestor", role)))) == {
        active.pk,
        inactive.pk,
    }


def test_without_manage_inactive_employees_are_never_visible(reader):
    active = employee(1)
    employee(2, is_active=False)

    assert ids(selectors.visible_employees(reader)) == [active.pk]


@pytest.mark.parametrize("role", ["RH", "TI"])
def test_directory_lists_only_active_employees_even_for_who_manages(role):
    active = employee(1)
    employee(2, is_active=False)

    assert ids(selectors.directory(account("gestor", role))) == [active.pk]


def test_without_view_permission_nothing_is_listed():
    user = User.objects.create_user("sin_rol")
    employee(1, user=user)

    assert ids(selectors.visible_employees(user)) == []
    assert ids(selectors.directory(user)) == []
    assert ids(selectors.directory(AnonymousUser())) == []


def test_removing_view_from_the_base_role_empties_the_directory(reader):
    employee(1)
    RolePermission.objects.filter(
        role__system_key=Role.BASE, permission__code="employees.view"
    ).delete()

    assert ids(selectors.directory(reader)) == []


def test_base_role_adjusted_to_department_only_sees_that_department(reader):
    finance = Department.objects.create(name="Finanzas")
    systems = Department.objects.create(name="Sistemas")
    own = employee(1, "Ana", user=reader, department=systems)
    mate = employee(2, "Beto", department=systems)
    employee(3, department=finance)
    employee(4)
    employee(5, department=systems, is_active=False)
    set_base_view_scope("department")

    assert ids(selectors.directory(reader)) == [own.pk, mate.pk]
    assert ids(selectors.visible_employees(reader)) == [own.pk, mate.pk]


def test_base_role_adjusted_to_own_only_sees_oneself(reader):
    systems = Department.objects.create(name="Sistemas")
    own = employee(1, user=reader, department=systems)
    employee(2, department=systems)
    set_base_view_scope("own")

    assert ids(selectors.directory(reader)) == [own.pk]
    assert ids(selectors.visible_employees(reader)) == [own.pk]


# --- búsqueda ---


@pytest.fixture
def people():
    return {
        "lopez": employee(1, "Ana", "López"),
        "maria": employee(2, "Ana María", "López Pérez"),
        "luis": employee(
            3, "Luis", "Gómez", position="Contador general", email="tesoreria@empresa.test"
        ),
        "rosa": employee(4, "Rosa", "Díaz"),
    }


def found(user, people, **filters):
    by_pk = {e.pk: key for key, e in people.items()}
    return [by_pk[pk] for pk in ids(selectors.directory(user, **filters))]


@pytest.mark.parametrize("text", ["LOPEZ", "lópez", " López "])
def test_search_ignores_case_accents_and_extra_spaces(reader, people, text):
    assert found(reader, people, q=text) == ["lopez", "maria"]


def test_every_word_must_appear_in_any_of_the_fields(reader, people):
    assert found(reader, people, q="Ana López") == ["lopez", "maria"]
    assert found(reader, people, q="Ana   Pérez") == ["maria"]
    assert found(reader, people, q="Ana Gómez") == []


def test_search_by_position_and_by_any_part_of_the_text(reader, people):
    assert found(reader, people, q="contador") == ["luis"]
    assert found(reader, people, q="ntado") == ["luis"]


def test_search_by_email(reader, people):
    assert found(reader, people, q="tesoreria@") == ["luis"]


@pytest.mark.parametrize("text", ["", "   "])
def test_empty_search_lists_everyone(reader, people, text):
    assert found(reader, people, q=text) == ["lopez", "maria", "luis", "rosa"]


@pytest.mark.parametrize("sign", ["%", "_"])
def test_like_wildcards_are_plain_text(reader, sign):
    employee(1, "Ana", position="Analista")
    marked = employee(2, "Beto", position=f"Turno{sign}A")

    assert ids(selectors.directory(reader, q=sign)) == [marked.pk]


# --- filtros ---


def test_filters_combine_with_each_other_and_with_the_search(reader):
    finance = Department.objects.create(name="Finanzas")
    systems = Department.objects.create(name="Sistemas")
    main = Branch.objects.create(name="Matriz")
    closed = Branch.objects.create(name="Cerrada", is_active=False)
    a = employee(1, "Ana", department=finance, branch=main)
    b = employee(2, "Beto", department=finance, branch=closed)
    c = employee(3, "Carla", department=systems, branch=main)

    assert ids(selectors.directory(reader, branch=main)) == [a.pk, c.pk]
    assert ids(selectors.directory(reader, department=finance)) == [a.pk, b.pk]
    assert ids(selectors.directory(reader, branch=closed)) == [b.pk]
    assert ids(selectors.directory(reader, branch=main, department=finance)) == [a.pk]
    assert ids(selectors.directory(reader, q="carla", branch=main, department=systems)) == [c.pk]
    assert ids(selectors.directory(reader, q="carla", department=finance)) == []


def test_employee_without_department_or_branch_is_listed(reader):
    dept = Department.objects.create(name="Finanzas")
    branch = Branch.objects.create(name="Matriz")
    no_department = employee(1, "Ana", branch=branch)
    no_branch = employee(2, "Beto", department=dept)
    neither = employee(3, "Carla")

    assert ids(selectors.directory(reader)) == [no_department.pk, no_branch.pk, neither.pk]


# --- orden y consultas ---


def test_order_is_first_name_then_last_name_then_pk(reader):
    zeta = employee(1, "Ana", "Zúñiga")
    beto = employee(2, "Beto", "Álvarez")
    first_twin = employee(3, "Ana", "Mora")
    second_twin = employee(4, "Ana", "Mora")

    queryset = selectors.directory(reader)

    assert ids(queryset) == [first_twin.pk, second_twin.pk, zeta.pk, beto.pk]
    assert queryset.query.order_by == ("first_name", "last_name", "pk")
    assert Employee._meta.ordering == ["last_name", "first_name"]


def test_homonyms_split_across_pages_are_neither_repeated_nor_missed(reader):
    twins = [employee(n, "Ana", "López").pk for n in range(1, 8)]

    paginator = Paginator(selectors.directory(reader), 3)
    pages = [ids(paginator.page(number)) for number in paginator.page_range]

    assert [len(page) for page in pages] == [3, 3, 1]
    assert [pk for page in pages for pk in page] == twins


def test_department_and_branch_come_in_the_same_query(reader, django_assert_num_queries):
    dept = Department.objects.create(name="Finanzas")
    branch = Branch.objects.create(name="Matriz")
    for n in range(1, 4):
        employee(n, department=dept, branch=branch)
    queryset = selectors.directory(reader)

    with django_assert_num_queries(1):
        names = [(e.department.name, e.branch.name) for e in queryset]

    assert names == [("Finanzas", "Matriz")] * 3


# --- jefes asignables ---


def test_assignable_managers_are_active_plus_the_current_one_and_never_oneself():
    zoe = employee(1, "Zoe")
    ana_ruiz = employee(2, "Ana", "Ruiz", is_active=False)
    ana_mora = employee(3, "Ana", "Mora")
    employee(4, "Beto", is_active=False)
    person = employee(5, "Carla", manager=ana_ruiz)

    assert ids(selectors.assignable_managers(person)) == [ana_mora.pk, ana_ruiz.pk, zoe.pk]
    assert ids(selectors.assignable_managers()) == [ana_mora.pk, person.pk, zoe.pk]
