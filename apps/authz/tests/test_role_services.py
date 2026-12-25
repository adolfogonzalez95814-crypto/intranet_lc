"""Alta, edición y borrado de roles (004 T422; US6 escenarios 6 y 8, FR-023, FR-030, SC-006)."""

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.authz import services
from apps.authz.models import Role, RolePermission
from apps.authz.services import set_user_roles

pytestmark = pytest.mark.django_db


def role(name):
    return Role.objects.get(name=name)


def account(username, *names, active=True):
    user = User.objects.create_user(username, is_active=active)
    set_user_roles(user, Role.objects.filter(name__in=names))
    return user


@pytest.fixture
def ti():
    return account("ti", "TI")


def permissions(target):
    return dict(RolePermission.objects.filter(role=target).values_list("permission__code", "scope"))


def stored():
    """Todos los roles y sus permisos, para comprobar que un rechazo no cambia nada."""
    return [(r.pk, r.name, r.description, r.system_key, permissions(r)) for r in Role.objects.all()]


def events():
    return list(
        AuditLog.objects.values_list("user__username", "action", "entity", "entity_id", "data")
    )


def auditor(ti, grants=None, description="Revisa"):
    grants = {"employees.view": "department"} if grants is None else grants
    created = services.save_role(ti, Role(name="Auditor", description=description), grants)
    AuditLog.objects.all().delete()
    return created


def test_create_saves_the_role_and_logs_its_values(ti):
    created = services.save_role(
        ti,
        Role(name="  Auditor ", description="Revisa", system_key=Role.IT),
        {"employees.view": "all"},
    )

    created.refresh_from_db()
    assert (created.name, created.system_key) == ("Auditor", None)
    assert permissions(created) == {"employees.view": "all"}
    values = {"name": "Auditor", "description": "Revisa", "permissions": {"employees.view": "all"}}
    assert events() == [("ti", "roles.create", "role", str(created.pk), {"values": values})]


@pytest.mark.parametrize(
    ("name", "description", "grants", "field"),
    [
        ("Revisor", "Revisa", {"employees.view": "department"}, "name"),
        ("Auditor", "Otra", {"employees.view": "department"}, "description"),
        ("Auditor", "Revisa", {"employees.view": "department", "users.view": "all"}, "permissions"),
        ("Auditor", "Revisa", {}, "permissions"),
        ("Auditor", "Revisa", {"employees.view": "all"}, "permissions"),
    ],
    ids=["rename", "description", "add-permission", "remove-permission", "change-scope"],
)
def test_update_logs_only_what_changed(ti, name, description, grants, field):
    target = auditor(ti)
    old = {"name": "Auditor", "description": "Revisa", "permissions": permissions(target)}
    target.name, target.description = name, description

    services.save_role(ti, target, grants)

    target.refresh_from_db()
    new = {"name": name, "description": description, "permissions": grants}
    assert (target.name, target.description, permissions(target)) == tuple(new.values())
    changes = {field: {"old": old[field], "new": new[field]}}
    assert events() == [("ti", "roles.update", "role", str(target.pk), {"changes": changes})]


def test_several_changes_in_one_save_are_a_single_event(ti):
    target = auditor(ti)
    target.name, target.description = "Revisor", "Otra"

    services.save_role(ti, target, {"users.view": "all"})

    [(_, action, _, _, data)] = events()
    assert action == "roles.update"
    assert set(data["changes"]) == {"name", "description", "permissions"}
    assert data["changes"]["permissions"] == {
        "old": {"employees.view": "department"},
        "new": {"users.view": "all"},
    }


def test_save_without_changes_logs_nothing(ti):
    target = auditor(ti)
    before = stored()

    services.save_role(ti, target, {"employees.view": "department"})

    assert stored() == before
    assert events() == []


@pytest.mark.parametrize("operation", ["create", "update", "delete"])
def test_nothing_is_saved_if_the_audit_cannot_be_written(ti, monkeypatch, operation):
    target = auditor(ti)
    before = stored()

    def fail(*args, **kwargs):
        raise RuntimeError("sin auditoría")

    monkeypatch.setattr(services, "log_event", fail)

    with pytest.raises(RuntimeError):
        if operation == "create":
            services.save_role(ti, Role(name="Otro"), {"users.view": "all"})
        elif operation == "update":
            target.name = "Revisor"
            services.save_role(ti, target, {"users.view": "all"})
        else:
            services.delete_role(ti, target)

    assert stored() == before


def test_delete_logs_the_values_the_role_had(ti):
    target = auditor(ti)
    pk = target.pk

    services.delete_role(ti, target)

    assert not Role.objects.filter(pk=pk).exists()
    assert not RolePermission.objects.filter(role_id=pk).exists()
    values = {
        "name": "Auditor",
        "description": "Revisa",
        "permissions": {"employees.view": "department"},
    }
    assert events() == [("ti", "roles.delete", "role", str(pk), {"values": values})]


def test_empleado_accepts_changes_to_its_permissions(ti):
    base = role("Empleado")
    grants = {**permissions(base), "users.view": "all"}

    services.save_role(ti, base, grants)

    assert permissions(base) == grants
    [(_, action, _, _, data)] = events()
    assert action == "roles.update"
    assert set(data["changes"]) == {"permissions"}


# --- Rechazos del propio servicio, sin formulario ---


def assert_rejected(error, call, match=None):
    before = stored()
    with pytest.raises(error, match=match):
        call()
    assert stored() == before
    assert events() == []


@pytest.mark.parametrize(
    "change",
    [{"name": "Sistemas"}, {"description": "Otra"}, {"permissions": {}}, {}],
    ids=["rename", "description", "permissions", "unchanged"],
)
def test_it_role_cannot_be_changed(ti, change):
    target = role("TI")
    grants = change.get("permissions", permissions(target))
    target.name = change.get("name", target.name)
    target.description = change.get("description", target.description)

    assert_rejected(
        ValidationError, lambda: services.save_role(ti, target, grants), "El rol TI no se edita"
    )


def test_system_key_of_the_instance_is_ignored(ti):
    """Quien llama no puede hacer pasar TI por un rol común."""
    target = role("TI")
    target.system_key = None

    assert_rejected(ValidationError, lambda: services.save_role(ti, target, {}))


@pytest.mark.parametrize(
    ("field", "value"),
    [("name", "Personal"), ("name", "EMPLEADO"), ("description", "Otra")],
)
def test_empleado_keeps_its_name_and_description(ti, field, value):
    target = role("Empleado")
    grants = permissions(target)
    setattr(target, field, value)

    assert_rejected(
        ValidationError,
        lambda: services.save_role(ti, target, grants),
        "solo se editan los permisos",
    )


@pytest.mark.parametrize("name", ["TI", "Empleado"])
def test_system_roles_cannot_be_deleted(ti, name):
    target = role(name)
    target.system_key = None

    assert_rejected(
        ValidationError, lambda: services.delete_role(ti, target), "Un rol de sistema no se borra"
    )


def test_a_role_in_use_cannot_be_deleted(ti):
    target = auditor(ti)
    set_user_roles(account("mruiz"), [target])

    assert_rejected(ValidationError, lambda: services.delete_role(ti, target), "está en uso")


@pytest.mark.parametrize(
    ("grants", "match"),
    [
        ({"employees.manage": "department"}, "employees.manage solo admite: Todos"),
        ({"documents.manage": "own"}, "documents.manage solo admite: Departamento, Todos"),
        ({"employees.view": "galaxy"}, "galaxy"),
        ({"employees.view": ""}, "scope"),
        ({"tickets.view": "all"}, "tickets.view no está en el catálogo"),
    ],
)
@pytest.mark.parametrize("new", [True, False], ids=["create", "update"])
def test_invalid_permissions_are_rejected(ti, new, grants, match):
    target = Role(name="Otro") if new else auditor(ti)

    assert_rejected(ValidationError, lambda: services.save_role(ti, target, grants), match)


@pytest.mark.parametrize("name", ["auditor", "  AUDITOR  ", "rh", "   ", "x" * 101])
def test_invalid_or_repeated_name_is_rejected(ti, name):
    auditor(ti)

    assert_rejected(ValidationError, lambda: services.save_role(ti, Role(name=name), {}), "name")


def test_renaming_to_a_repeated_name_is_rejected(ti):
    target = auditor(ti)
    target.name = " jefe "

    assert_rejected(ValidationError, lambda: services.save_role(ti, target, {}), "Ya existe un rol")


def _not_it():
    return account("mruiz", "RH")


def _inactive_it():
    return account("baja", "TI", active=False)


def _it_that_just_lost_the_role():
    user = account("exti", "TI")
    set_user_roles(User.objects.get(pk=user.pk), [])
    return user  # en memoria conserva las marcas de consola


@pytest.mark.parametrize("make", [_not_it, _inactive_it, _it_that_just_lost_the_role])
@pytest.mark.parametrize("operation", ["create", "update", "delete"])
def test_only_an_active_it_actor_changes_roles(ti, make, operation):
    target = auditor(ti)
    actor = make()
    calls = {
        "create": lambda: services.save_role(actor, Role(name="Otro"), {}),
        "update": lambda: services.save_role(actor, target, {"users.view": "all"}),
        "delete": lambda: services.delete_role(actor, target),
    }

    assert_rejected(PermissionDenied, calls[operation])


# --- Formulario viejo ---


def test_stale_permissions_are_rejected(ti):
    target = auditor(ti)
    seen = services.permissions_state({"employees.view": "department"})
    services.save_role(ti, target, {"employees.view": "own"})
    AuditLog.objects.all().delete()

    assert_rejected(
        ValidationError,
        lambda: services.save_role(ti, target, {"employees.view": "all"}, seen_state=seen),
        "cambiaron mientras",
    )


def test_current_state_is_accepted(ti):
    target = auditor(ti)
    seen = services.permissions_state({"employees.view": "department"})

    services.save_role(ti, target, {"employees.view": "all"}, seen_state=seen)

    assert permissions(target) == {"employees.view": "all"}


def test_empleado_is_recognized_by_its_stored_key(ti):
    target = role("Empleado")
    target.system_key, target.name = None, "Personal"
    assert_rejected(
        ValidationError,
        lambda: services.save_role(ti, target, permissions(target)),
        "solo se editan los permisos",
    )


# Lo mismo con dos conexiones reales está en apps/accounts/tests/test_concurrency.py.


@pytest.mark.parametrize("change", ["editar", "borrar"])
def test_a_role_deleted_meanwhile_is_rejected_with_a_notice(ti, change):
    target = Role.objects.create(name="Auditor")
    stale = Role.objects.get(pk=target.pk)
    target.delete()
    changes = {
        "editar": lambda: services.save_role(ti, stale, {}),
        "borrar": lambda: services.delete_role(ti, stale),
    }
    assert_rejected(ValidationError, changes[change], "ya no existe")


def test_a_name_taken_after_validating_is_rejected_with_a_notice(ti, monkeypatch):
    Role.objects.create(name="Auditor")
    monkeypatch.setattr(Role, "clean", lambda self: None)  # como si aún no existiera al validar
    assert_rejected(
        ValidationError,
        lambda: services.save_role(ti, Role(name="AUDITOR"), {}),
        "Ya existe un rol con ese nombre.",
    )


def test_assigning_a_role_deleted_meanwhile_keeps_the_previous_ones(ti):
    stale = Role.objects.create(name="Auditor")
    Role.objects.filter(pk=stale.pk).delete()
    with pytest.raises(ValidationError, match="ya no existe"), transaction.atomic():
        services.set_user_roles(ti, [stale])
    keys = ti.user_roles.values_list("role__system_key", flat=True)
    assert set(keys) == {Role.BASE, Role.IT}
