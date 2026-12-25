import pytest

from apps.org import selectors
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db


def test_all_departments_are_listed_by_name():
    for name in ("Sistemas", "Finanzas", "Ventas"):
        Department.objects.create(name=name)

    assert [d.name for d in selectors.all_departments()] == ["Finanzas", "Sistemas", "Ventas"]


def test_all_branches_are_listed_by_name_including_inactive_ones():
    """En los filtros entran las inactivas: todavía pueden tener empleados."""
    Branch.objects.create(name="Norte")
    Branch.objects.create(name="Cerrada", is_active=False)
    Branch.objects.create(name="Matriz")

    assert [b.name for b in selectors.all_branches()] == ["Cerrada", "Matriz", "Norte"]
