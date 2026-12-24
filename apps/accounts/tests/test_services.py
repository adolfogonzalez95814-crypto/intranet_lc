"""Alta y edición de usuarios con su empleado, auditadas (003 US4, US7-4, US7-5; FR-016–FR-019,
FR-031, FR-032; research R7–R8)."""

import datetime

import pytest
from django.contrib.auth import get_user_model

from apps.accounts import services
from apps.audit.models import AuditLog
from apps.authz.models import Role
from apps.employees.models import Employee
from apps.employees.selectors import linkable_employees

pytestmark = pytest.mark.django_db

User = get_user_model()


def make_employee(number, first, last, email):
    return Employee.objects.create(
        employee_number=number,
        first_name=first,
        last_name=last,
        position="Analista",
        email=email,
        phone="5551234567",
        birth_date=datetime.date(1990, 5, 17),
        hire_date=datetime.date(2020, 1, 6),
    )


@pytest.fixture
def actor():
    return User.objects.create_superuser("ti", "clave-Segura-123")


@pytest.fixture
def ana():
    return make_employee("E-0001", "Ana", "López", "ana.lopez@lopezcastro.com")


@pytest.fixture
def luis():
    return make_employee("E-0002", "Luis", "Pérez", "luis.perez@lopezcastro.com")


def label(employee):
    return {"id": employee.pk, "label": str(employee)}


def events(action):
    return list(AuditLog.objects.filter(action=action).order_by("pk"))


# --- linkable_employees (FR-016, US4-3) ---


def test_linkable_employees_offers_only_employees_without_user(ana, luis):
    ana.user = User.objects.create_user("alopez")
    ana.save()

    assert list(linkable_employees(None)) == [luis]


def test_linkable_employees_includes_the_current_employee_when_editing(ana, luis):
    alopez = User.objects.create_user("alopez")
    ana.user = alopez
    ana.save()

    assert list(linkable_employees(alopez)) == [ana, luis]


def test_linkable_employees_are_ordered_by_last_name(ana, luis):
    zeta = make_employee("E-0003", "Zoe", "Aguilar", "zoe@lopezcastro.com")

    assert list(linkable_employees(None)) == [zeta, ana, luis]


# --- create_user (US4-2, US7-4, FR-019, FR-031) ---


def test_create_user_links_the_employee_and_logs_one_event(actor, luis):
    user = User(username="lperez")

    password = services.create_user(actor, user, luis)

    user.refresh_from_db()
    luis.refresh_from_db()
    assert luis.user == user
    assert user.check_password(password)
    assert not user.is_staff and not user.is_superuser
    [event] = events("users.create")
    assert (event.entity, event.entity_id, event.result) == ("user", str(user.pk), "ALLOW")
    values = {"username": "lperez", "employee": label(luis), "roles": ["Empleado"]}
    assert event.data == {"values": values}


def role_keys(user):
    return list(user.user_roles.values_list("role__system_key", flat=True))


def test_create_user_gives_only_the_base_role_even_if_flags_come_set(actor):
    """US3-1 / FR-017: el rol no se elige y el alta nunca abre la consola."""
    user = User(username="lperez", is_staff=True, is_superuser=True)

    services.create_user(actor, user, None)

    assert role_keys(user) == [Role.BASE]
    assert not user.is_staff and not user.is_superuser
    user.refresh_from_db()
    assert not user.is_staff and not user.is_superuser


def test_if_the_base_role_cannot_be_assigned_nothing_is_saved(actor, luis):
    """US3-7 / FR-017: la cuenta y su rol se guardan juntos o no se guarda ninguno."""
    Role.objects.filter(system_key=Role.BASE).update(system_key=None)

    with pytest.raises(Role.DoesNotExist):
        services.create_user(actor, User(username="lperez"), luis)

    luis.refresh_from_db()
    assert not User.objects.filter(username="lperez").exists()
    assert luis.user is None
    assert not AuditLog.objects.exists()


def test_create_user_without_employee_logs_employee_as_null(actor):
    user = User(username="soporte")

    services.create_user(actor, user, None)

    [event] = events("users.create")
    assert event.data == {
        "values": {"username": "soporte", "employee": None, "roles": ["Empleado"]}
    }


def test_initial_password_is_not_in_the_audit(actor, luis):
    password = services.create_user(actor, User(username="lperez"), luis)

    for event in AuditLog.objects.all():
        assert password not in str(event.data)


def test_if_logging_fails_the_user_is_not_created(actor, luis, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("auditoría caída")

    monkeypatch.setattr(services, "log_event", boom)

    with pytest.raises(RuntimeError):
        services.create_user(actor, User(username="lperez"), luis)

    luis.refresh_from_db()
    assert not User.objects.filter(username="lperez").exists()
    assert luis.user is None


# --- update_user (US4-6, US4-7, US4-9, US7-3, US7-5, FR-017, FR-018) ---


@pytest.fixture
def alopez(ana):
    user = User.objects.create_user("alopez", "clave-Segura-123")
    ana.user = user
    ana.save()
    return user


def test_update_user_removes_the_employee(actor, ana, alopez):
    services.update_user(actor, alopez, None)

    ana.refresh_from_db()
    assert ana.user is None
    [event] = events("users.update")
    assert event.entity_id == str(alopez.pk)
    assert event.data == {"changes": {"employee": {"old": label(ana), "new": None}}}


def test_update_user_moves_the_link_to_another_employee(actor, ana, luis, alopez):
    services.update_user(actor, alopez, luis)

    ana.refresh_from_db()
    luis.refresh_from_db()
    assert ana.user is None
    assert luis.user == alopez
    [event] = events("users.update")
    assert event.data == {"changes": {"employee": {"old": label(ana), "new": label(luis)}}}


def test_update_user_renames_and_logs_old_and_new_username(actor, ana, alopez):
    alopez.username = "ana.lopez"

    services.update_user(actor, alopez, ana)

    alopez.refresh_from_db()
    assert alopez.username == "ana.lopez"
    [event] = events("users.update")
    assert event.data == {"changes": {"username": {"old": "alopez", "new": "ana.lopez"}}}


def test_update_user_with_username_and_employee_changed_logs_a_single_event(
    actor, ana, luis, alopez
):
    alopez.username = "luis.perez"

    services.update_user(actor, alopez, luis)

    [event] = events("users.update")
    assert event.data == {
        "changes": {
            "username": {"old": "alopez", "new": "luis.perez"},
            "employee": {"old": label(ana), "new": label(luis)},
        }
    }


def test_update_user_without_changes_logs_nothing(actor, ana, alopez):
    services.update_user(actor, alopez, ana)

    assert events("users.update") == []


def test_update_user_links_a_migrated_account(actor, ana):
    """US6-4: la cuenta migrada sin empleado se vincula y gana el correo de acceso."""
    migrated = User.objects.create_user("ana", "clave-Segura-123", legacy_email="ana@vieja.com")

    services.update_user(actor, migrated, ana)

    migrated.refresh_from_db()
    assert migrated.login_email == "ana.lopez@lopezcastro.com"
    [event] = events("users.update")
    assert event.data == {"changes": {"employee": {"old": None, "new": label(ana)}}}


def test_if_logging_fails_neither_user_nor_link_change(actor, ana, luis, alopez, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("auditoría caída")

    monkeypatch.setattr(services, "log_event", boom)
    alopez.username = "otro"

    with pytest.raises(RuntimeError):
        services.update_user(actor, alopez, luis)

    ana.refresh_from_db()
    luis.refresh_from_db()
    assert User.objects.filter(username="alopez").exists()
    assert ana.user_id == alopez.pk
    assert luis.user is None


def test_deleting_a_linked_user_frees_its_employee(ana, alopez):
    alopez.delete()

    ana.refresh_from_db()
    assert ana.user is None
    assert ana in linkable_employees(None)


def test_linking_an_employee_that_already_has_a_user_is_rejected(actor, ana, luis, alopez):
    """FR-016: un empleado tiene a lo sumo un usuario, aunque el formulario quede viejo."""
    from django.core.exceptions import ValidationError

    other = User.objects.create_user("lperez")

    with pytest.raises(ValidationError):
        services.update_user(actor, other, ana)
    with pytest.raises(ValidationError):
        services.create_user(actor, User(username="nuevo"), ana)

    ana.refresh_from_db()
    assert ana.user_id == alopez.pk
    assert not User.objects.filter(username="nuevo").exists()
    assert not AuditLog.objects.exists()
