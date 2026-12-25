"""`sync_permissions`, escenarios 1 a 5 de la historia 1 (FR-004)."""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.audit.models import AuditLog
from apps.authz.models import Permission, Role, RolePermission
from apps.authz.permissions import PERMISSIONS, SCOPE_RANK, Perm

pytestmark = pytest.mark.django_db


def sync():
    out = StringIO()
    call_command("sync_permissions", stdout=out)
    return out.getvalue()


def scopes_of(name):
    items = Role.objects.get(name=name).role_permissions
    return dict(items.values_list("permission__code", "scope"))


def snapshot():
    return (
        list(Permission.objects.values_list("pk", "code", "description")),
        list(Role.objects.values_list("pk", "name", "description", "system_key")),
        sorted(RolePermission.objects.values_list("pk", "role_id", "permission_id", "scope")),
    )


def test_right_after_installing_it_changes_nothing_and_reports_the_total():
    before = snapshot()
    assert sync() == "Permisos en el catálogo: 6. Retirados: ninguno.\n"
    assert snapshot() == before
    assert sync() == "Permisos en el catálogo: 6. Retirados: ninguno.\n"
    assert snapshot() == before


def test_new_permission_goes_only_to_it_with_its_widest_scope(monkeypatch):
    others = {name: scopes_of(name) for name in ("Empleado", "Jefe", "RH")}
    monkeypatch.setitem(PERMISSIONS, "tickets.view", Perm("Ver tickets", ("own", "department")))
    assert sync() == "Permisos en el catálogo: 7. Retirados: ninguno.\n"
    assert Permission.objects.get(code="tickets.view").description == "Ver tickets"
    assert scopes_of("TI")["tickets.view"] == "department"
    assert {name: scopes_of(name) for name in others} == others


def test_retired_permission_disappears_from_every_role(monkeypatch):
    monkeypatch.delitem(PERMISSIONS, "documents.view")
    monkeypatch.delitem(PERMISSIONS, "users.view")
    assert sync() == "Permisos en el catálogo: 4. Retirados: documents.view, users.view.\n"
    assert set(Permission.objects.values_list("code", flat=True)) == set(PERMISSIONS)
    assert scopes_of("Empleado") == {"employees.view": "all"}
    assert not {"documents.view", "users.view"} & set(scopes_of("TI"))
    assert "documents.view" not in scopes_of("RH")


def test_adjustments_made_by_it_in_other_roles_are_kept():
    boss = Role.objects.get(name="Jefe")
    boss.role_permissions.update(scope="own")
    manage = Permission.objects.get(code="documents.manage")
    RolePermission.objects.create(role=boss, permission=manage, scope="department")
    Role.objects.get(name="RH").delete()
    sync()
    assert scopes_of("Jefe") == {"employees.view": "own", "documents.manage": "department"}
    assert not Role.objects.filter(name="RH").exists()


def test_changed_description_is_updated(monkeypatch):
    monkeypatch.setitem(PERMISSIONS, "users.view", Perm("Otra descripción", ("all",)))
    sync()
    assert Permission.objects.get(code="users.view").description == "Otra descripción"


def test_it_role_gets_every_permission_with_its_widest_scope():
    """Test de rol TI de docs/PERMISOS.md §12, aunque alguien haya tocado sus filas."""
    items = RolePermission.objects.filter(role__system_key=Role.IT)
    items.filter(permission__code="users.view").delete()
    items.filter(permission__code="employees.view").update(scope="own")
    sync()
    assert scopes_of("TI") == {
        code: max(perm.scopes, key=SCOPE_RANK.get) for code, perm in PERMISSIONS.items()
    }


def test_it_is_not_audited(monkeypatch):
    monkeypatch.delitem(PERMISSIONS, "users.view")
    sync()
    assert not AuditLog.objects.exists()


def test_if_it_fails_nothing_is_left_halfway(monkeypatch):
    before = snapshot()
    monkeypatch.delitem(PERMISSIONS, "documents.view")

    def fail(*args, **kwargs):
        raise RuntimeError("sin conexión")

    monkeypatch.setattr(RolePermission.objects, "update_or_create", fail)
    with pytest.raises(RuntimeError):
        sync()
    assert snapshot() == before


def test_it_role_is_recognized_even_if_its_name_changes(monkeypatch):
    Role.objects.filter(system_key=Role.IT).update(name="Sistemas")
    monkeypatch.setitem(PERMISSIONS, "tickets.view", Perm("Ver tickets", ("own", "department")))
    sync()
    assert scopes_of("Sistemas")["tickets.view"] == "department"
