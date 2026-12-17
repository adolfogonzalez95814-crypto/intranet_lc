import pytest
from django.contrib.auth import get_user_model

from apps.audit.models import AuditLog
from apps.org import services
from apps.org.models import Department

pytestmark = pytest.mark.django_db


@pytest.fixture
def actor():
    return get_user_model().objects.create_superuser("ti", "clave-Segura-123")


def test_create_department_logs_values(actor):
    dept = services.save_department(actor, Department(name="Finanzas", receives_tickets=False))
    entry = AuditLog.objects.get(action="departments.create")
    assert (entry.user, entry.entity, entry.entity_id, entry.result) == (
        actor,
        "department",
        str(dept.pk),
        "ALLOW",
    )
    assert entry.data == {"values": {"name": "Finanzas", "receives_tickets": False}}


def test_update_department_logs_only_changed_fields(actor):
    dept = services.save_department(actor, Department(name="Sistemas"))
    dept = Department.objects.get(pk=dept.pk)
    dept.receives_tickets = True
    services.save_department(actor, dept)
    entry = AuditLog.objects.get(action="departments.update")
    assert entry.data == {"changes": {"receives_tickets": {"old": False, "new": True}}}


def test_update_without_changes_logs_nothing(actor):
    dept = services.save_department(actor, Department(name="Sistemas"))
    services.save_department(actor, Department.objects.get(pk=dept.pk))
    assert not AuditLog.objects.filter(action="departments.update").exists()


def test_rename_logs_old_and_new(actor):
    dept = services.save_department(actor, Department(name="Sistemas"))
    dept = Department.objects.get(pk=dept.pk)
    dept.name = "TI"
    services.save_department(actor, dept)
    assert AuditLog.objects.get(action="departments.update").data == {
        "changes": {"name": {"old": "Sistemas", "new": "TI"}}
    }


def test_if_logging_fails_nothing_is_saved(actor, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("audit down")

    monkeypatch.setattr(services, "log_event", boom)
    with pytest.raises(RuntimeError):
        services.save_department(actor, Department(name="Finanzas"))
    assert Department.objects.count() == 0


def test_if_logging_fails_an_edit_is_rolled_back(actor, monkeypatch):
    dept = services.save_department(actor, Department(name="Sistemas"))

    def boom(*args, **kwargs):
        raise RuntimeError("audit down")

    monkeypatch.setattr(services, "log_event", boom)
    dept = Department.objects.get(pk=dept.pk)
    dept.name = "TI"
    with pytest.raises(RuntimeError):
        services.save_department(actor, dept)
    assert Department.objects.get(pk=dept.pk).name == "Sistemas"
