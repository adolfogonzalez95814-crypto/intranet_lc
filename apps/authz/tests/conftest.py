"""Personas y empleados para la tabla de decisión y la prueba de equivalencia.

Dos departamentos (Finanzas y Sistemas), jefes cruzados entre ellos, empleados sin cuenta y sin
departamento, un jefe directo sin ningún rol y cuentas inactivas.
"""

from datetime import date
from types import SimpleNamespace

import pytest
from django.db.models import Q

from apps.accounts.models import User
from apps.authz import rules
from apps.authz.models import Permission, Role, RolePermission
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.org.models import Department


def make_account(username, *roles, active=True):
    """Cuenta con esos roles; con `roles=(None,)`, sin ninguno (creada fuera de la consola)."""
    user = User.objects.create_user(username, is_active=active)
    if roles != (None,):
        set_user_roles(user, Role.objects.filter(name__in=roles))
    return user


def make_employee(key, department, user=None, manager=None):
    return Employee.objects.create(
        user=user,
        employee_number=f"E-{key}",
        first_name=key,
        last_name="Prueba",
        position="Puesto",
        email=f"{key}@lopezcastro.test",
        phone="555",
        birth_date=date(1990, 1, 1),
        hire_date=date(2020, 1, 1),
        department=department,
        manager=manager,
    )


@pytest.fixture
def base_role_004(db):
    """Devuelve el rol base a los valores de la 004: alcances propio en los dos permisos.

    Con ellos se siguen probando los alcances propio y departamento, que el rol inicial ya no
    recorre.
    """
    base = Role.objects.get(system_key=Role.BASE)
    for code in ("employees.view", "documents.view"):
        RolePermission.objects.update_or_create(
            role=base,
            permission=Permission.objects.get(code=code),
            defaults={"scope": "own"},
        )


@pytest.fixture
def only_it(monkeypatch):
    """Deja como único bloqueo una regla de ejemplo sin tipo: `perm` solo le sirve a TI."""

    def activate(perm):
        rule = rules.Rule(
            perm,
            None,
            lambda user, record: not user.is_it,
            lambda user: Q(pk__in=[]) if user.is_it else Q(pk__isnull=False),
        )
        monkeypatch.setattr(rules, "BLOCK_RULES", [rule])

    return activate


@pytest.fixture
def org(db):
    finance = Department.objects.create(name="Finanzas")
    systems = Department.objects.create(name="Sistemas")
    users, employees = {}, {}

    def person(key, *roles, department, manager=None, active=True):
        users[key] = make_account(key, *roles, active=active)
        employees[key] = make_employee(key, department, users[key], employees.get(manager))

    person("ti", "TI", department=systems)
    person("ti_inactive", "TI", department=systems, active=False)
    person("rh", "RH", department=finance)
    person("boss_a", "Jefe", department=finance)
    person("boss_b", "Jefe", department=systems, manager="boss_a")
    person("ana", department=systems)
    person("luis", department=finance, manager="ana")
    person("roleless_boss", None, department=finance)
    person("pepe", department=systems, manager="roleless_boss")
    person("inactive_boss", "Jefe", department=finance, active=False)
    person("boss_nodept", "Jefe", department=None)
    person("eva", department=finance, manager="boss_a")

    # Sin cuenta: nadie los ve por alcance "propio".
    employees["no_account_a"] = make_employee("no_account_a", finance)
    employees["no_account_b"] = make_employee("no_account_b", systems, manager=employees["eva"])
    employees["no_department"] = make_employee(
        "no_department", None, manager=employees["inactive_boss"]
    )

    # Cuentas sin empleado.
    users["technical"] = make_account("technical", "TI")
    users["boss_no_employee"] = make_account("boss_no_employee", "Jefe")
    users["no_roles"] = make_account("no_roles", None)
    users["console_flags"] = make_account("console_flags", None)
    User.objects.filter(pk=users["console_flags"].pk).update(is_staff=True, is_superuser=True)
    users["console_flags"].refresh_from_db()

    return SimpleNamespace(finance=finance, systems=systems, users=users, employees=employees)
