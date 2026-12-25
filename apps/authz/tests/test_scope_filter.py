"""`scope_filter()`: los listados coinciden con `authorize()` registro por registro (FR-011)."""

import logging

import pytest
from django.db.models import Q

from apps.authz import rules
from apps.authz.authorize import authorize
from apps.authz.permissions import PERMISSIONS
from apps.authz.scope_filter import scope_filter
from apps.employees.models import Employee

pytestmark = pytest.mark.django_db

VIEW = "employees.view"


def listed(user, perm=VIEW):
    """Claves de prueba de los empleados que trae el filtro."""
    records = Employee.objects.filter(scope_filter(user, perm, "employee"))
    return sorted(record.first_name for record in records)


def block_systems(org):
    """Regla de bloqueo de ejemplo sobre un campo que admite nulos."""
    systems = org.systems.pk
    return rules.Rule(
        VIEW,
        "employee",
        lambda user, record: record.department_id == systems,
        lambda user: Q(department_id=systems),
    )


@pytest.mark.parametrize("blocked", [False, True], ids=["without_block", "with_block"])
def test_equivalence_with_authorize(org, monkeypatch, blocked):
    if blocked:
        monkeypatch.setattr(rules, "BLOCK_RULES", [block_systems(org)])
    records = list(Employee.objects.all())
    differences, results = [], set()
    for who, user in org.users.items():
        for perm in [*PERMISSIONS, "tickets.delete"]:
            expected = sorted(r.first_name for r in records if authorize(user, perm, r))
            found = listed(user, perm)
            if found != expected:
                differences.append((who, perm, expected, found))
            results.add(len(expected))
    assert differences == []
    # Los datos deben ejercitar los tres casos: nada, una parte y todo.
    assert 0 in results
    assert any(0 < total < len(records) for total in results)
    assert blocked or len(records) in results


def test_department_scope_lists_the_department_and_the_direct_reports(org):
    assert listed(org.users["boss_a"]) == sorted(
        ["boss_a", "boss_b", "eva", "inactive_boss", "luis", "no_account_a", "rh"]
        + ["roleless_boss"]
    )


def test_manager_without_any_role_still_lists_their_reports(org):
    assert listed(org.users["roleless_boss"]) == ["pepe"]


def test_inactive_account_and_unknown_permission_list_nothing(org, caplog):
    with caplog.at_level(logging.ERROR):
        assert listed(org.users["ti_inactive"]) == []
        assert listed(org.users["inactive_boss"]) == []
        assert not caplog.records
        assert listed(org.users["ti"], "tickets.delete") == []
    assert "tickets.delete" in caplog.text
    assert not Employee.objects.filter(scope_filter(None, VIEW, "employee")).exists()


def test_block_rule_removes_records_even_with_scope_all(org, monkeypatch):
    monkeypatch.setattr(rules, "BLOCK_RULES", [block_systems(org)])
    found = listed(org.users["ti"])
    assert "no_department" in found and "luis" in found
    assert not {"ti", "ana", "pepe", "boss_b"} & set(found)


def test_a_user_already_loaded_is_not_queried_again(org, django_assert_num_queries):
    user = org.users["boss_a"]
    with django_assert_num_queries(2):
        scope_filter(user, VIEW, "employee")
    with django_assert_num_queries(0):
        scope_filter(user, VIEW, "employee")
