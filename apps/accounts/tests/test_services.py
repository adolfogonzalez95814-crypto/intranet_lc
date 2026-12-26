"""Alta y edición de usuarios con su empleado, auditadas (003 US4, US7-4, US7-5; FR-016–FR-019,
FR-031, FR-032; research R7–R8)."""

import datetime
from functools import partial

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.accounts import services
from apps.audit.models import AuditLog
from apps.authz.models import Role
from apps.authz.services import set_user_roles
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
    services.update_user(actor, alopez, None, [])

    ana.refresh_from_db()
    assert ana.user is None
    [event] = events("users.update")
    assert event.entity_id == str(alopez.pk)
    assert event.data == {"changes": {"employee": {"old": label(ana), "new": None}}}


def test_update_user_moves_the_link_to_another_employee(actor, ana, luis, alopez):
    services.update_user(actor, alopez, luis, [])

    ana.refresh_from_db()
    luis.refresh_from_db()
    assert ana.user is None
    assert luis.user == alopez
    [event] = events("users.update")
    assert event.data == {"changes": {"employee": {"old": label(ana), "new": label(luis)}}}


def test_update_user_renames_and_logs_old_and_new_username(actor, ana, alopez):
    alopez.username = "ana.lopez"

    services.update_user(actor, alopez, ana, [])

    alopez.refresh_from_db()
    assert alopez.username == "ana.lopez"
    [event] = events("users.update")
    assert event.data == {"changes": {"username": {"old": "alopez", "new": "ana.lopez"}}}


def test_update_user_with_username_and_employee_changed_logs_a_single_event(
    actor, ana, luis, alopez
):
    alopez.username = "luis.perez"

    services.update_user(actor, alopez, luis, [])

    [event] = events("users.update")
    assert event.data == {
        "changes": {
            "username": {"old": "alopez", "new": "luis.perez"},
            "employee": {"old": label(ana), "new": label(luis)},
        }
    }


def test_update_user_without_changes_logs_nothing(actor, ana, alopez):
    services.update_user(actor, alopez, ana, [])

    assert events("users.update") == []


def test_update_user_links_a_migrated_account(actor, ana):
    """US6-4: la cuenta migrada sin empleado se vincula y gana el correo de acceso."""
    migrated = User.objects.create_user("ana", "clave-Segura-123", legacy_email="ana@vieja.com")

    services.update_user(actor, migrated, ana, [])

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
        services.update_user(actor, alopez, luis, [])

    ana.refresh_from_db()
    luis.refresh_from_db()
    assert User.objects.filter(username="alopez").exists()
    assert ana.user_id == alopez.pk
    assert luis.user is None


def test_linking_an_employee_that_already_has_a_user_is_rejected(actor, ana, luis, alopez):
    """FR-016: un empleado tiene a lo sumo un usuario, aunque el formulario quede viejo."""
    other = User.objects.create_user("lperez")

    with pytest.raises(ValidationError):
        services.update_user(actor, other, ana, [])
    with pytest.raises(ValidationError):
        services.create_user(actor, User(username="nuevo"), ana)

    ana.refresh_from_db()
    assert ana.user_id == alopez.pk
    assert not User.objects.filter(username="nuevo").exists()
    assert not AuditLog.objects.exists()


# --- update_user: roles y estado (004 US4; FR-017, FR-021, FR-022, FR-030, FR-034) ---


def role(name):
    return Role.objects.get(name=name)


def account_state(user):
    """Lo que la BD guarda de la cuenta: nada de esto cambia si el servicio rechaza o falla."""
    stored = User.objects.get(pk=user.pk)
    return (
        stored.username,
        stored.first_name,
        stored.is_active,
        stored.is_staff,
        stored.is_superuser,
        sorted(stored.user_roles.values_list("role__name", flat=True)),
        Employee.objects.filter(user_id=user.pk).values_list("pk", flat=True).first(),
    )


@pytest.fixture
def mruiz():
    user = User.objects.create_user("mruiz", "clave-Segura-123")
    set_user_roles(user, [])
    return user


def test_update_user_assigns_roles_and_logs_sorted_names(actor, mruiz):
    services.update_user(actor, mruiz, None, [role("RH"), role("Jefe")])

    assert account_state(mruiz)[5] == ["Empleado", "Jefe", "RH"]
    [event] = events("users.update")
    assert (event.user, event.entity_id, event.result) == (actor, str(mruiz.pk), "ALLOW")
    assert event.data == {
        "changes": {"roles": {"old": ["Empleado"], "new": ["Empleado", "Jefe", "RH"]}}
    }


def test_update_user_gives_and_takes_the_console_with_the_it_role(actor, mruiz):
    services.update_user(actor, mruiz, None, [role("TI")])
    assert account_state(mruiz)[3:5] == (True, True)

    services.update_user(actor, mruiz, None, [])
    assert account_state(mruiz)[3:6] == (False, False, ["Empleado"])


@pytest.mark.parametrize("roles", [[], ["Empleado"]], ids=["sin-ids", "con-empleado"])
def test_update_user_never_removes_the_base_role(actor, mruiz, roles):
    services.update_user(actor, mruiz, None, [role(name) for name in roles])

    assert account_state(mruiz)[5] == ["Empleado"]
    assert events("users.update") == []


def test_update_user_ignores_console_flags_set_on_the_object(actor, mruiz):
    """FR-022: las marcas de consola salen solo del rol TI."""
    mruiz.is_staff = mruiz.is_superuser = True

    services.update_user(actor, mruiz, None, [])

    assert account_state(mruiz)[3:5] == (False, False)


def test_update_user_logs_the_previous_state_from_the_database(actor, mruiz):
    mruiz.is_active = False  # así llega desde el formulario: el objeto ya viene modificado

    services.update_user(actor, mruiz, None, [])

    [event] = events("users.update")
    assert event.data == {"changes": {"is_active": {"old": True, "new": False}}}


def test_update_user_with_every_field_changed_logs_a_single_event(actor, mruiz, luis):
    mruiz.username = "maria.ruiz"
    mruiz.is_active = False

    services.update_user(actor, mruiz, luis, [role("Jefe")])

    [event] = events("users.update")
    assert event.data == {
        "changes": {
            "username": {"old": "mruiz", "new": "maria.ruiz"},
            "employee": {"old": None, "new": label(luis)},
            "roles": {"old": ["Empleado"], "new": ["Empleado", "Jefe"]},
            "is_active": {"old": True, "new": False},
        }
    }


def test_deactivated_account_keeps_its_roles(actor, mruiz):
    set_user_roles(mruiz, [role("Jefe")])
    mruiz.is_active = False

    services.update_user(actor, mruiz, None, [role("Jefe")])

    assert account_state(mruiz)[5] == ["Empleado", "Jefe"]


@pytest.mark.parametrize(
    ("roles", "active"),
    [([], True), (["TI", "RH"], True), (["TI"], False)],
    ids=["quitarse-ti", "agregarse-rh", "desactivarse"],
)
def test_update_user_rejects_changing_own_roles_or_state(actor, luis, roles, active):
    """US4-3, US4-4 y US4-9: la regla no depende del formulario (B2, FR-034)."""
    before = account_state(actor)
    actor.first_name = "Otro"
    actor.is_active = active

    with pytest.raises(PermissionDenied):
        services.update_user(actor, actor, luis, [role(name) for name in roles])

    assert account_state(actor) == before
    assert not AuditLog.objects.exists()


def test_update_user_saves_other_fields_of_the_own_account(actor, luis):
    actor.first_name = "Teresa"

    services.update_user(actor, actor, luis, [role("TI")])

    assert account_state(actor)[1] == "Teresa"
    assert account_state(actor)[3:6] == (True, True, ["Empleado", "TI"])
    [event] = events("users.update")
    assert event.data == {
        "changes": {
            "first_name": {"old": "", "new": "Teresa"},
            "employee": {"old": None, "new": label(luis)},
        }
    }


# --- update_user: el nombre propio de la cuenta (006 FR-029) ---


@pytest.fixture
def named(mruiz):
    mruiz.first_name, mruiz.last_name = "María", "Ruiz"
    mruiz.save()
    return mruiz


def test_changing_only_the_name_leaves_one_record(actor, named):
    named.first_name, named.last_name = "Mariana", ""

    services.update_user(actor, named, None, [])

    [event] = AuditLog.objects.all()
    assert (event.user, event.action, event.entity, event.entity_id, event.result) == (
        actor,
        "users.update",
        "user",
        str(named.pk),
        "ALLOW",
    )
    assert event.data == {
        "changes": {
            "first_name": {"old": "María", "new": "Mariana"},
            "last_name": {"old": "Ruiz", "new": ""},
        }
    }


def test_name_and_roles_changed_together_leave_a_single_record(actor, named):
    named.last_name = "Ruiz Peña"

    services.update_user(actor, named, None, [role("RH")])

    [event] = AuditLog.objects.all()
    assert event.data == {
        "changes": {
            "last_name": {"old": "Ruiz", "new": "Ruiz Peña"},
            "roles": {"old": ["Empleado"], "new": ["Empleado", "RH"]},
        }
    }


def test_saving_an_account_with_a_name_without_changes_logs_nothing(actor, named):
    services.update_user(actor, named, None, [])

    assert not AuditLog.objects.exists()


def test_if_logging_fails_the_name_stays(actor, named, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("auditoría caída")

    monkeypatch.setattr(services, "log_event", boom)
    named.first_name, named.last_name = "Otra", "Persona"

    with pytest.raises(RuntimeError):
        services.update_user(actor, named, None, [])

    stored = User.objects.get(pk=named.pk)
    assert (stored.first_name, stored.last_name) == ("María", "Ruiz")


def test_the_creation_record_does_not_carry_the_name(actor):
    user = User(username="soporte", first_name="Mesa", last_name="de Ayuda")

    services.create_user(actor, user)

    [event] = AuditLog.objects.all()
    assert set(event.data["values"]) == {"username", "employee", "roles"}


@pytest.mark.parametrize("lost", ["role", "active"])
def test_update_user_rejects_an_actor_without_it_role_or_inactive(actor, mruiz, luis, lost):
    """El objeto de la petición puede estar viejo: se comprueba lo que dice la BD."""
    if lost == "role":
        set_user_roles(User.objects.get(pk=actor.pk), [role("RH")])
    else:
        User.objects.filter(pk=actor.pk).update(is_active=False)
    before = account_state(mruiz)
    mruiz.username = "otro"

    with pytest.raises(PermissionDenied):
        services.update_user(actor, mruiz, luis, [role("Jefe")])

    assert account_state(mruiz) == before
    assert not AuditLog.objects.exists()


def test_if_logging_fails_roles_flags_and_state_do_not_change(actor, mruiz, luis, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("auditoría caída")

    monkeypatch.setattr(services, "log_event", boom)
    before = account_state(mruiz)
    mruiz.username = "otro"
    mruiz.is_active = False

    with pytest.raises(RuntimeError):
        services.update_user(actor, mruiz, luis, [role("TI")])

    assert account_state(mruiz) == before


# --- update_user: las marcas de consola en memoria (004 T416) ---


def stored_flags(user):
    stored = User.objects.get(pk=user.pk)
    return stored.is_staff, stored.is_superuser


@pytest.mark.parametrize("grant", [True, False], ids=["dar-ti", "quitar-ti"])
@pytest.mark.parametrize("failure", ["auditoria", "transaccion-exterior"])
def test_a_rollback_leaves_no_console_flags_to_be_saved_later(
    actor, mruiz, monkeypatch, grant, failure
):
    """El rollback no deshace lo puesto en el objeto: un `save()` posterior no debe guardarlo."""
    set_user_roles(mruiz, [] if grant else [role("TI")])
    roles = [role("TI")] if grant else []

    def boom(*args, **kwargs):
        raise RuntimeError("fallo")

    if failure == "auditoria":
        monkeypatch.setattr(services, "log_event", boom)

    with pytest.raises(RuntimeError), transaction.atomic():
        services.update_user(actor, mruiz, None, roles)
        boom()

    assert (mruiz.is_staff, mruiz.is_superuser) == (not grant, not grant)
    mruiz.save()
    assert stored_flags(mruiz) == (not grant, not grant)


# --- update_user: formulario viejo y contraseña (004 T418) ---


def test_update_user_saves_when_the_seen_state_matches(actor, mruiz):
    seen = services.access_state(True, [])

    services.update_user(actor, mruiz, None, [role("RH")], seen_state=seen)

    assert account_state(mruiz)[5] == ["Empleado", "RH"]


@pytest.mark.parametrize("seen", ["", "basura", "0:"])
def test_update_user_rejects_a_state_that_is_not_the_stored_one(actor, mruiz, seen):
    before = account_state(mruiz)
    mruiz.username = "otro"

    with pytest.raises(ValidationError, match="cambiaron mientras la editaba"):
        services.update_user(actor, mruiz, None, [role("RH")], seen_state=seen)

    assert account_state(mruiz) == before
    assert not AuditLog.objects.exists()


def test_update_user_does_not_write_back_an_old_password(actor, mruiz):
    stale = User.objects.get(pk=mruiz.pk)
    new = services.reset_password(actor, mruiz)
    stale.first_name = "María"

    services.update_user(actor, stale, None, [])

    stored = User.objects.get(pk=mruiz.pk)
    assert stored.first_name == "María" and stored.check_password(new)


def test_editing_saves_every_model_field_the_console_lets_change():
    """La edición guarda una lista fija: un campo que falte en ella se perdería sin aviso."""
    from apps.accounts.forms import UserChangeForm

    model_fields = {field.name for field in User._meta.concrete_fields}
    editable = model_fields & set(UserChangeForm.base_fields)
    assert set(services.EDITED_FIELDS) == editable - {"password"}  # la clave tiene su pantalla


@pytest.mark.parametrize("lost", ["rol", "estado"])
def test_create_user_rejects_an_actor_without_it_role_or_inactive(actor, lost):
    """Le retiraron el acceso con el formulario de alta ya enviado."""
    if lost == "rol":
        set_user_roles(actor, [])
    else:
        User.objects.filter(pk=actor.pk).update(is_active=False)

    with pytest.raises(PermissionDenied):
        services.create_user(actor, User(username="lperez"))

    assert not User.objects.filter(username="lperez").exists()
    assert not AuditLog.objects.exists()


# --- desactivar la cuenta en la baja de su empleado (005 FR-019, research R2) ---


def test_lock_accounts_returns_the_stored_accounts_by_id(actor, mruiz):
    mruiz.is_active = False  # lo que traiga la instancia no cuenta

    with transaction.atomic():
        locked = services.lock_accounts([mruiz.pk, None, actor.pk])

    assert list(locked) == sorted([actor.pk, mruiz.pk])
    assert locked[mruiz.pk].is_active is True


def test_deactivate_account_only_changes_the_state_and_logs_it(actor, mruiz):
    before = User.objects.values().get(pk=mruiz.pk)
    roles = account_state(mruiz)[5]
    mruiz.username = "otro"
    mruiz.is_staff = True

    services.deactivate_account(actor, mruiz)

    assert User.objects.values().get(pk=mruiz.pk) == {**before, "is_active": False}
    assert account_state(mruiz)[5] == roles
    [event] = AuditLog.objects.all()
    assert (event.user, event.action, event.entity, event.entity_id, event.result, event.data) == (
        actor,
        "users.update",
        "user",
        str(mruiz.pk),
        "ALLOW",
        {"changes": {"is_active": {"old": True, "new": False}}},
    )


def test_if_logging_fails_the_account_stays_active(actor, mruiz, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("auditoría caída")

    monkeypatch.setattr(services, "log_event", boom)

    with pytest.raises(RuntimeError):
        services.deactivate_account(actor, mruiz)

    assert User.objects.get(pk=mruiz.pk).is_active is True


# --- FR-025 de la 005: nadie activa ni vincula la cuenta de un empleado dado de baja (T525) ---

ACTIVATION_BLOCKED = (
    "El empleado de esta cuenta está dado de baja; reactívalo primero en el directorio."
)
LINK_BLOCKED = "Ese empleado está dado de baja; reactívalo primero en el directorio."


def leave(employee):
    """Como queda tras una baja: el empleado y, si la tiene, su cuenta."""
    Employee.objects.filter(pk=employee.pk).update(is_active=False)
    User.objects.filter(employee=employee).update(is_active=False)


def rejected_messages(change):
    """Errores del servicio, tras comprobar que no quedó nada guardado."""

    def saved():
        return [list(model.objects.order_by("pk").values()) for model in (User, Employee)]

    before = saved()
    with pytest.raises(ValidationError) as error:
        change()
    assert saved() == before
    assert not AuditLog.objects.exists()
    return error.value.messages


def test_linkable_employees_leaves_out_who_left_except_the_current_one(ana, luis, alopez):
    leave(ana)
    leave(luis)
    zoe = make_employee("E-0003", "Zoe", "Zapata", "zoe@lopezcastro.com")

    assert list(linkable_employees(None)) == [zoe]
    assert list(linkable_employees(alopez)) == [ana, zoe]


def test_the_account_of_an_employee_who_left_cannot_be_activated(actor, ana, alopez):
    shown = Employee.objects.get(pk=ana.pk)  # leído antes de la baja: decide la BD, no esto
    leave(ana)
    user = User.objects.get(pk=alopez.pk)
    user.is_active, user.username = True, "otro"

    change = partial(services.update_user, actor, user, shown, [role("RH")])

    assert rejected_messages(change) == [ACTIVATION_BLOCKED]
    assert account_state(alopez) == ("alopez", "", False, False, False, [], ana.pk)


@pytest.mark.parametrize("activate", [False, True], ids=["cuenta-activa", "activandola"])
def test_an_employee_who_left_cannot_be_linked_to_an_account(actor, ana, luis, alopez, activate):
    shown = Employee.objects.get(pk=luis.pk)
    leave(luis)
    if activate:
        User.objects.filter(pk=alopez.pk).update(is_active=False)

    change = partial(services.update_user, actor, alopez, shown, [])

    assert rejected_messages(change) == [LINK_BLOCKED]


def test_an_account_cannot_be_created_for_an_employee_who_left(actor, luis):
    shown = Employee.objects.get(pk=luis.pk)
    leave(luis)

    change = partial(services.create_user, actor, User(username="nuevo"), shown)

    assert rejected_messages(change) == [LINK_BLOCKED]


def test_other_changes_to_the_account_of_who_left_are_saved(actor, ana, alopez):
    leave(ana)
    user = User.objects.get(pk=alopez.pk)
    user.username = "ana.lopez"

    services.update_user(actor, user, ana, [role("Jefe")])

    state = ("ana.lopez", "", False, False, False, ["Empleado", "Jefe"], ana.pk)
    assert account_state(alopez) == state
    [event] = events("users.update")
    assert set(event.data["changes"]) == {"username", "roles"}


@pytest.mark.parametrize("target", ["ninguno", "activo"])
def test_an_account_released_from_who_left_can_be_activated(actor, ana, luis, alopez, target):
    """La cuenta ya no es de quien se fue: se decide por el empleado con el que queda."""
    leave(ana)
    new = luis if target == "activo" else None
    user = User.objects.get(pk=alopez.pk)
    user.is_active = True

    services.update_user(actor, user, new, [])

    assert (account_state(alopez)[2], account_state(alopez)[6]) == (True, new.pk if new else None)
    ana.refresh_from_db()
    assert (ana.is_active, ana.user_id) == (False, None)


def test_after_reactivating_the_employee_the_account_can_be_activated(actor, ana, alopez):
    leave(ana)
    Employee.objects.filter(pk=ana.pk).update(is_active=True)
    user = User.objects.get(pk=alopez.pk)
    user.is_active = True

    services.update_user(actor, user, ana, [])

    assert account_state(alopez)[2] is True
    [event] = events("users.update")
    assert event.data == {"changes": {"is_active": {"old": False, "new": True}}}
