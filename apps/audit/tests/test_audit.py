import pytest
from django.contrib import admin
from django.contrib.auth import get_user_model

from apps.audit.models import AuditLog
from apps.audit.services import log_event

pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return get_user_model().objects.create_user("ana", "clave-Segura-123")


def test_log_event_stores_all_fields(user):
    entry = log_event(
        user, "users.reset_password", "user", "7", result="ALLOW", data={"motivo": "olvido"}
    )

    entry.refresh_from_db()
    assert (entry.user, entry.action, entry.entity, entry.entity_id) == (
        user,
        "users.reset_password",
        "user",
        "7",
    )
    assert entry.result == "ALLOW"
    assert entry.data == {"motivo": "olvido"}
    assert entry.created_at is not None


def test_log_event_defaults(user):
    entry = log_event(None, "users.reset_password", "user")

    assert entry.user is None
    assert entry.entity_id == ""
    assert entry.result == "ALLOW"
    assert entry.data == {}


def test_log_event_accepts_deny(user):
    assert log_event(user, "users.reset_password", "user", result="DENY").result == "DENY"


def test_log_event_rejects_unknown_result(user):
    with pytest.raises(ValueError):
        log_event(user, "users.reset_password", "user", result="MAYBE")
    assert AuditLog.objects.count() == 0


def test_entries_are_ordered_newest_first(user):
    first = log_event(user, "a.one", "user")
    second = log_event(user, "a.two", "user")

    assert list(AuditLog.objects.all()) == [second, first]


def test_deleting_the_user_keeps_the_entry(user):
    entry = log_event(user, "users.reset_password", "user")
    user.delete()

    entry.refresh_from_db()
    assert entry.user is None


def test_table_name_and_indexes():
    assert AuditLog._meta.db_table == "audit_log"
    assert AuditLog._meta.get_field("action").db_index
    assert AuditLog._meta.get_field("created_at").db_index


def test_admin_is_registered_and_read_only(rf, user):
    model_admin = admin.site._registry[AuditLog]
    request = rf.get("/")
    request.user = get_user_model().objects.create_superuser("ti", "clave-Segura-123")

    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_change_permission(request)
    assert not model_admin.has_delete_permission(request)
    assert model_admin.has_view_permission(request)


def test_admin_lists_entries_for_it_console(client, user):
    log_event(user, "users.reset_password", "user", "7")
    client.force_login(get_user_model().objects.create_superuser("ti", "clave-Segura-123"))

    response = client.get("/admin/audit/auditlog/")

    assert response.status_code == 200
    assert "users.reset_password" in response.content.decode()
    assert client.get("/admin/audit/auditlog/add/").status_code == 403


# --- Ayudantes de cambios (spec 003, T302) ---------------------------------


class _Related:
    pk = 4

    def __str__(self):
        return "Sistemas"


class _Thing:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def test_audit_values_serializes_plain_fk_none_and_dates():
    from datetime import date, datetime

    from apps.audit.services import audit_values

    thing = _Thing(
        name="Ana",
        active=True,
        department=_Related(),
        manager=None,
        hired=date(2024, 3, 1),
        stamp=datetime(2024, 3, 1, 8, 30),
    )
    assert audit_values(thing, ["name", "active", "department", "manager", "hired", "stamp"]) == {
        "name": "Ana",
        "active": True,
        "department": {"id": 4, "label": "Sistemas"},
        "manager": None,
        "hired": "2024-03-01",
        "stamp": "2024-03-01T08:30:00",
    }


def test_audit_values_only_returns_requested_fields():
    from apps.audit.services import audit_values

    assert audit_values(_Thing(a=1, b=2), ["a"]) == {"a": 1}


def test_audit_changes_returns_old_and_new_only_for_changed_fields():
    from apps.audit.services import audit_changes

    before = {"name": "Ana", "department": {"id": 1, "label": "RH"}, "active": True}
    after = {"name": "Ana", "department": {"id": 4, "label": "Sistemas"}, "active": True}
    assert audit_changes(before, after) == {
        "department": {"old": {"id": 1, "label": "RH"}, "new": {"id": 4, "label": "Sistemas"}}
    }


def test_audit_changes_without_differences_is_empty():
    from apps.audit.services import audit_changes

    same = {"name": "Ana", "manager": None}
    assert audit_changes(same, dict(same)) == {}


def test_audit_changes_handles_fk_to_none():
    from apps.audit.services import audit_changes

    assert audit_changes({"manager": {"id": 2, "label": "Luis"}}, {"manager": None}) == {
        "manager": {"old": {"id": 2, "label": "Luis"}, "new": None}
    }


def test_console_shows_the_audit_in_spanish(client):
    """004, criterio visual 8: TI revisa aquí quién cambió qué."""
    ti = get_user_model().objects.create_superuser("ti", "clave-Segura-123")
    log_event(ti, "roles.create", "role", "1")
    client.force_login(ti)

    index = client.get("/admin/").content.decode()
    listed = client.get("/admin/audit/auditlog/").content.decode()
    entry = AuditLog.objects.get()
    detail = client.get(f"/admin/audit/auditlog/{entry.pk}/change/").content.decode()

    assert "Cuentas" in index and "Auditoría" in index and "Registros de auditoría" in index
    for label in ("Usuario", "Acción", "Entidad", "Clave", "Resultado"):
        assert label in listed
        assert label in detail
    assert "Fecha" in listed
    assert "Datos" in detail
    for english in ("Audit log", "audit log", "Created at", "Entity", "Accounts"):
        assert english not in index + listed + detail
