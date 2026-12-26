"""Escrituras de cuentas de la intranet, con su permiso y su auditoría (006 FR-014 a FR-017, FR-021,
FR-029 y FR-030; research R4).
"""

import json

import pytest
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.accounts import services
from apps.accounts.models import User
from apps.accounts.tests.users_helpers import account, save_window, shown
from apps.audit.models import AuditLog
from apps.authz.authorize import AccessDenied, authorize
from apps.authz.models import Permission, Role, RolePermission, UserRole
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.employees.tests.helpers import PASSWORD, employee

pytestmark = pytest.mark.django_db


@pytest.fixture
def ti():
    return account("ti", "TI")


@pytest.fixture
def auditor():
    return Role.objects.create(name="Auditor")


def role(name):
    return Role.objects.get(name=name)


def data_for(username="mruiz", employee=None, first_name="", last_name=""):
    return {
        "username": username,
        "employee": employee,
        "first_name": first_name,
        "last_name": last_name,
    }


def role_names(user):
    return sorted(UserRole.objects.filter(user=user).values_list("role__name", flat=True))


def snapshot():
    """Todo lo que un alta escribe: si es igual antes y después, no quedó nada."""
    return (
        list(User.objects.order_by("pk").values()),
        list(UserRole.objects.order_by("pk").values_list("user_id", "role_id")),
        list(Employee.objects.order_by("pk").values_list("pk", "user_id")),
        list(AuditLog.objects.order_by("pk").values()),
    )


def assert_field_error(actor, data, field, message):
    before = snapshot()
    with pytest.raises(ValidationError) as error:
        services.create_account(actor, data, [])
    assert error.value.message_dict == {field: [message]}
    assert snapshot() == before


# --- alta ---


def test_the_password_works_and_is_neither_stored_readable_nor_audited(ti):
    password = services.create_account(ti, data_for(), [])

    stored = User.objects.get(username="mruiz")
    assert stored.check_password(password)
    assert password not in json.dumps(list(User.objects.values()), default=str)
    assert password not in json.dumps(list(AuditLog.objects.values()), default=str)


def test_a_creation_leaves_one_record_with_every_role_and_the_employee(ti, auditor):
    ana = employee("1024")

    services.create_account(ti, data_for(employee=ana), [auditor])

    stored = User.objects.get(username="mruiz")
    [event] = AuditLog.objects.all()
    assert (event.user_id, event.action, event.entity) == (ti.pk, "users.create", "user")
    assert (event.entity_id, event.result) == (str(stored.pk), "ALLOW")
    assert event.data == {
        "values": {
            "username": "mruiz",
            "employee": {"id": ana.pk, "label": str(ana)},
            "roles": ["Auditor", "Empleado"],
        }
    }
    assert role_names(stored) == ["Auditor", "Empleado"]
    assert Employee.objects.get(pk=ana.pk).user_id == stored.pk
    assert (stored.is_active, stored.is_staff, stored.is_superuser) == (True, False, False)


def test_the_it_role_gives_the_console_flags(ti):
    services.create_account(ti, data_for(), [role("TI")])

    stored = User.objects.get(username="mruiz")
    assert role_names(stored) == ["Empleado", "TI"]
    assert (stored.is_staff, stored.is_superuser) == (True, True)


def test_without_an_employee_the_names_are_saved(ti):
    services.create_account(ti, data_for(first_name="María", last_name="Ruiz"), [])

    stored = User.objects.get(username="mruiz")
    assert (stored.first_name, stored.last_name) == ("María", "Ruiz")
    [event] = AuditLog.objects.all()
    assert event.data["values"]["employee"] is None


def test_with_an_employee_the_names_received_are_ignored(ti):
    data = data_for(employee=employee("1024"), first_name="Otra", last_name="Persona")

    services.create_account(ti, data, [])

    stored = User.objects.get(username="mruiz")
    assert (stored.first_name, stored.last_name) == ("", "")


def test_the_username_is_saved_without_spaces_and_in_lowercase(ti):
    services.create_account(ti, data_for("  MRuiz "), [])

    assert User.objects.exclude(pk=ti.pk).get().username == "mruiz"
    [event] = AuditLog.objects.all()
    assert event.data["values"]["username"] == "mruiz"


# --- errores de campo ---


@pytest.mark.parametrize("username", ["mruiz", " MRUIZ "])
def test_a_taken_username_is_an_error_of_its_field(ti, username):
    account("mruiz")

    assert_field_error(
        ti,
        data_for(username, employee=employee("1024")),
        "username",
        "Ya existe un usuario con ese nombre de usuario.",
    )


def test_an_employee_with_an_account_is_an_error_of_its_field(ti):
    ana = employee("1024", user=account("alopez"))

    assert_field_error(ti, data_for(employee=ana), "employee", "Ese empleado ya tiene usuario.")


def test_an_employee_who_left_is_an_error_of_its_field(ti):
    ana = employee("1024", is_active=False)

    assert_field_error(
        ti,
        data_for(employee=ana),
        "employee",
        "Ese empleado está dado de baja; reactívalo primero en el directorio.",
    )


@pytest.mark.parametrize("failure", [RuntimeError, IntegrityError])
def test_if_the_audit_fails_nothing_is_left(ti, monkeypatch, failure):
    """Un `IntegrityError` que no es del nombre de usuario sale tal cual."""
    ana = employee("1024")
    before = snapshot()
    error = failure("otra causa")

    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(services, "log_event", fail)

    with pytest.raises(failure) as raised:
        services.create_account(ti, data_for(employee=ana), [role("TI")])

    assert raised.value is error
    assert snapshot() == before


# --- negaciones ---


# Cada escritura prepara sus datos y devuelve cómo intentarla y cómo reconocer su recurso.


def creation():
    data = data_for(employee=employee("1024"))

    def is_the_new_account(resource):
        assert isinstance(resource, User)
        assert (resource.pk, resource.username) == (None, "mruiz")

    return lambda actor: services.create_account(actor, data, [role("TI")]), is_the_new_account


def edition():
    target = account("mruiz")
    window = shown(target)
    person = employee("1024")

    def write(actor):
        save_window(actor, target, window, [role("TI")], username="otro", employee=person)

    def is_the_target(resource):
        assert resource is target

    return write, is_the_target


def reset():
    target = account("mruiz")

    def is_the_target(resource):
        assert resource is target

    return lambda actor: services.reset_account_password(actor, target), is_the_target


def deactivation():
    target = account("mruiz")

    def is_the_target(resource):
        assert resource is target

    return lambda actor: services.set_account_active(actor, target, False), is_the_target


WRITES = [creation, edition, reset, deactivation]


def assert_denied(actor, operation):
    write, check_resource = operation()
    before = snapshot()
    with pytest.raises(AccessDenied) as denied:
        write(actor)
    assert denied.value.perm == "users.manage"
    check_resource(denied.value.resource)
    assert snapshot() == before


@pytest.mark.parametrize("operation", WRITES)
def test_a_person_without_the_it_role_is_denied(operation):
    assert_denied(account("lperez"), operation)


@pytest.mark.parametrize("operation", WRITES)
def test_the_permission_from_another_role_is_not_enough(auditor, operation):
    """B6: quien administra cuentas puede dar el rol TI."""
    permission = Permission.objects.get(code="users.manage")
    RolePermission.objects.create(role=auditor, permission=permission, scope="all")

    assert_denied(account("lperez", "Auditor"), operation)


@pytest.mark.parametrize("operation", WRITES)
def test_the_permission_decides_not_only_the_it_role(operation):
    """FR-027: sin `users.manage`, el rol TI solo no basta."""
    RolePermission.objects.filter(permission__code="users.manage").delete()

    assert_denied(account("ti", "TI"), operation)


def lose_the_it_role(actor):
    set_user_roles(User.objects.get(pk=actor.pk), [])


def be_deactivated(actor):
    User.objects.filter(pk=actor.pk).update(is_active=False)


@pytest.mark.parametrize("operation", WRITES)
@pytest.mark.parametrize("change", [lose_the_it_role, be_deactivated])
def test_an_actor_who_changed_after_being_loaded_is_denied(ti, change, operation):
    actor = User.objects.get(pk=ti.pk)
    assert authorize(actor, "users.manage")  # sus permisos quedan cargados
    change(ti)

    assert_denied(actor, operation)


# --- edición (006 FR-016, FR-018, FR-020, FR-029, FR-037) ---


def value(person):
    return {"id": person.pk, "label": str(person)} if person else None


def records():
    return [
        (e.user_id, e.action, e.entity, e.entity_id, e.result, e.data)
        for e in AuditLog.objects.order_by("pk")
    ]


def updated(actor, target, **changes):
    return (actor.pk, "users.update", "user", str(target.pk), "ALLOW", {"changes": changes})


def reset_done(actor, target):
    return (actor.pk, "users.reset_password", "user", str(target.pk), "ALLOW", {})


def signed_in(target):
    """Un navegador con la sesión de la cuenta abierta."""
    browser = Client()
    browser.force_login(User.objects.get(pk=target.pk))
    return browser


def still_in(browser):
    return browser.get(reverse("employees:directory")).status_code == 200


def link_of(target):
    return Employee.objects.filter(user=target).values_list("pk", flat=True).first()


@pytest.mark.parametrize("active", [True, False], ids=["activa", "desactivada"])
@pytest.mark.parametrize("moves_to", ["otro", "ninguno"])
def test_changing_or_removing_the_employee_resets_the_password(ti, moves_to, active):
    target = account("mruiz", is_active=active)
    old = employee("1024", user=target)
    new = employee("2048") if moves_to == "otro" else None
    browser = signed_in(target) if active else None

    password = save_window(ti, target, employee=new)

    stored = User.objects.get(pk=target.pk)
    assert stored.check_password(password) and not stored.check_password(PASSWORD)
    assert stored.is_active is active
    assert link_of(target) == (new.pk if new else None)
    assert Employee.objects.get(pk=old.pk).user_id is None
    assert records() == [
        updated(ti, target, employee={"old": value(old), "new": value(new)}),
        reset_done(ti, target),
    ]
    assert password not in json.dumps(list(AuditLog.objects.values()), default=str)
    if browser:
        assert not still_in(browser)


@pytest.mark.parametrize("own", [False, True], ids=["ajena", "propia"])
def test_linking_an_employee_for_the_first_time_keeps_password_and_session(ti, own):
    target = ti if own else account("mruiz")
    person = employee("1024")
    browser = signed_in(target)

    assert save_window(ti, target, employee=person) is None

    assert User.objects.get(pk=target.pk).check_password(PASSWORD)
    assert still_in(browser)
    assert link_of(target) == person.pk
    assert records() == [updated(ti, target, employee={"old": None, "new": value(person)})]


def test_changing_username_and_roles_keeps_password_and_session(ti, auditor):
    target = account("mruiz")
    person = employee("1024", user=target)
    browser = signed_in(target)

    assert save_window(ti, target, roles=[auditor], username=" MLopez ") is None

    stored = User.objects.get(pk=target.pk)
    assert stored.username == "mlopez" and stored.check_password(PASSWORD)
    assert still_in(browser)
    assert link_of(target) == person.pk
    assert records() == [
        updated(
            ti,
            target,
            username={"old": "mruiz", "new": "mlopez"},
            roles={"old": ["Empleado"], "new": ["Auditor", "Empleado"]},
        )
    ]


def test_without_an_employee_changing_only_the_name_is_recorded(ti):
    target = account("mruiz", first_name="María", last_name="Ruiz")

    assert save_window(ti, target, last_name="López") is None

    assert User.objects.get(pk=target.pk).last_name == "López"
    assert records() == [updated(ti, target, last_name={"old": "Ruiz", "new": "López"})]


def test_with_an_employee_the_names_sent_are_neither_saved_nor_recorded(ti):
    target = account("mruiz", first_name="María", last_name="Ruiz")
    employee("1024", user=target)

    assert save_window(ti, target, first_name="Otra", last_name="Persona") is None

    stored = User.objects.get(pk=target.pk)
    assert (stored.first_name, stored.last_name) == ("María", "Ruiz")
    assert records() == []


def test_saving_without_changes_leaves_no_record(ti, auditor):
    target = account("mruiz", "Auditor")
    employee("1024", user=target)
    before = snapshot()

    assert save_window(ti, target) is None

    assert snapshot() == before


def test_the_stored_account_is_edited_not_the_one_loaded_by_the_form(ti):
    """Un acceso ocurrido entre medias conserva su fecha, y el estado no se toca aquí."""
    target = account("mruiz")
    loaded = User.objects.get(pk=target.pk)
    window = shown(target)
    login = timezone.now().replace(microsecond=0)
    User.objects.filter(pk=target.pk).update(last_login=login)
    loaded.is_active, loaded.first_name = False, "Sobrante"

    save_window(ti, loaded, window, username="mlopez")

    stored = User.objects.get(pk=target.pk)
    assert (stored.last_login, stored.is_active, stored.first_name) == (login, True, "")
    assert records() == [updated(ti, target, username={"old": "mruiz", "new": "mlopez"})]


def rename(target):
    User.objects.filter(pk=target.pk).update(username="cambiado")


def move_employee(target):
    Employee.objects.filter(user=target).update(user=None)


def rename_person(target):
    User.objects.filter(pk=target.pk).update(first_name="Cambiado")


def change_roles(target):
    set_user_roles(User.objects.get(pk=target.pk), [role("TI")])


def change_state(target):
    User.objects.filter(pk=target.pk).update(is_active=False)


STALE = (
    "Los datos de esta cuenta cambiaron mientras la editaba. No se guardó nada: revise los datos "
    "actuales y vuelva a intentarlo."
)


@pytest.mark.parametrize(
    "meanwhile", [rename, move_employee, rename_person, change_roles, change_state]
)
def test_a_window_that_is_no_longer_current_saves_nothing(ti, meanwhile):
    target = account("mruiz")
    employee("1024", user=target)
    window = shown(target)
    meanwhile(target)
    before = snapshot()

    with pytest.raises(ValidationError) as error:
        save_window(ti, target, window, username="nuevo", employee=employee("2048"))

    assert not hasattr(error.value, "error_dict")
    assert error.value.messages == [STALE]
    assert snapshot()[0:2] == before[0:2] and snapshot()[3] == []
    assert link_of(target) != Employee.objects.get(employee_number="E-2048").pk


def test_a_window_with_an_old_last_name_saves_nothing(ti):
    target = account("mruiz")
    window = shown(target)
    User.objects.filter(pk=target.pk).update(last_name="Cambiado")

    with pytest.raises(ValidationError) as error:
        save_window(ti, target, window, username="nuevo")

    assert error.value.messages == [STALE]
    assert records() == []


def test_a_stale_window_on_the_own_account_is_not_a_manipulation(ti):
    """Otra persona le vinculó un empleado: su ventana todavía decía "Sin empleado"."""
    window = shown(ti)
    employee("1024", user=ti)

    with pytest.raises(ValidationError) as error:
        save_window(ti, ti, window, first_name="Teresa")

    assert error.value.messages == [STALE]
    assert records() == []


def test_own_roles_are_denied_even_with_a_forged_window_state(ti):
    """La ventana no envía los roles propios: si llegan otros, un estado falso no lo disimula."""
    _, data, _ = shown(ti)
    before = snapshot()

    with pytest.raises(AccessDenied) as denied:
        services.update_account(ti, ti, data, [], "falso")

    assert (denied.value.perm, denied.value.resource) == ("users.manage", ti)
    assert snapshot() == before


def test_an_employee_renamed_meanwhile_is_not_a_change_of_employee(ti):
    """RH corrige el nombre con la ventana abierta: guardar sin cambios no deja registro."""
    target = account("mruiz")
    person = employee("1024", user=target)
    window = shown(target)
    Employee.objects.filter(pk=person.pk).update(last_name="Corregido")

    assert save_window(ti, target, window) is None

    assert records() == []


def test_the_window_state_cannot_be_confused_by_the_text_of_the_names():
    one = User(username="a", first_name='Ana", "B', last_name="C")
    other = User(username="a", first_name="Ana", last_name='B", "C')

    assert services.edit_state(one, None, []) != services.edit_state(other, None, [])


@pytest.mark.parametrize("change", ["roles", "otro-empleado", "sin-empleado"])
def test_nobody_changes_their_own_roles_or_their_own_employee(ti, auditor, change):
    employee("1024", user=ti)
    options = {
        "roles": {"roles": [role("TI"), auditor]},
        "otro-empleado": {"employee": employee("2048")},
        "sin-empleado": {"employee": None},
    }[change]
    before = snapshot()

    with pytest.raises(AccessDenied) as denied:
        save_window(ti, ti, **options)

    assert (denied.value.perm, denied.value.resource) == ("users.manage", ti)
    assert snapshot() == before


def test_the_own_username_can_be_changed(ti):
    person = employee("1024", user=ti)
    browser = signed_in(ti)

    assert save_window(ti, ti, username="jefa.ti") is None

    assert still_in(browser)
    assert link_of(ti) == person.pk
    assert records() == [updated(ti, ti, username={"old": "ti", "new": "jefa.ti"})]


@pytest.mark.parametrize(
    ("case", "field", "message"),
    [
        ("usuario", "username", "Ya existe un usuario con ese nombre de usuario."),
        ("con-cuenta", "employee", "Ese empleado ya tiene usuario."),
        ("de-baja", "employee", "Ese empleado está dado de baja; reactívalo primero en el "
         "directorio."),
    ],
)  # fmt: skip
def test_an_edition_that_collides_is_an_error_of_its_field(ti, case, field, message):
    target = account("mruiz")
    employee("1024", user=target)
    other = account("lperez")
    changes = {
        "usuario": lambda: {"username": " LPerez ", "employee": employee("2048")},
        "con-cuenta": lambda: {"employee": employee("2048", user=other)},
        "de-baja": lambda: {"employee": employee("2048", is_active=False)},
    }[case]()
    before = snapshot()

    with pytest.raises(ValidationError) as error:
        save_window(ti, target, **changes)

    assert error.value.message_dict == {field: [message]}
    assert snapshot() == before


@pytest.mark.parametrize(
    ("failing", "failure"),
    [
        ("users.update", RuntimeError),
        ("users.reset_password", RuntimeError),
        ("users.reset_password", IntegrityError),
    ],
)
def test_if_an_audit_write_fails_the_edition_leaves_everything(ti, monkeypatch, failing, failure):
    target = account("mruiz")
    employee("1024", user=target)
    browser = signed_in(target)
    new = employee("2048")
    before = snapshot()
    error = failure("otra causa")
    log_event = services.log_event

    def fail(actor, action, *args, **kwargs):
        if action == failing:
            raise error
        return log_event(actor, action, *args, **kwargs)

    monkeypatch.setattr(services, "log_event", fail)

    with pytest.raises(failure) as raised:
        save_window(ti, target, employee=new, username="nuevo", roles=[role("TI")])

    assert raised.value is error
    assert snapshot() == before
    assert still_in(browser)


# --- restablecer contraseña (006 FR-022, FR-025, FR-029) ---


def test_a_reset_gives_a_password_that_works_and_kills_the_previous_one_and_the_session(ti):
    target = account("mruiz")
    browser = signed_in(target)

    password = services.reset_account_password(ti, target)

    stored = User.objects.get(pk=target.pk)
    assert stored.check_password(password) and not stored.check_password(PASSWORD)
    assert not still_in(browser)
    assert records() == [reset_done(ti, target)]
    assert password not in json.dumps(list(User.objects.values()), default=str)
    assert password not in json.dumps(list(AuditLog.objects.values()), default=str)


def test_nobody_resets_their_own_password(ti):
    """B7: sin pedir la actual, una sesión abierta bastaría para quedarse con la cuenta."""
    before = snapshot()

    with pytest.raises(AccessDenied) as denied:
        services.reset_account_password(ti, ti)

    assert (denied.value.perm, denied.value.resource) == ("users.manage", ti)
    assert snapshot() == before


@pytest.mark.parametrize("when", ["antes", "despues-de-cargarla"])
def test_the_password_of_a_deactivated_account_is_not_reset(ti, when):
    target = account("mruiz")
    if when == "antes":
        change_state(target)
    loaded = User.objects.get(pk=target.pk)
    if when != "antes":
        change_state(target)
    before = snapshot()

    with pytest.raises(ValidationError) as error:
        services.reset_account_password(ti, loaded)

    assert not hasattr(error.value, "error_dict")
    assert error.value.messages == ["Esta cuenta está desactivada; actívela primero."]
    assert snapshot() == before


def test_the_stored_state_decides_not_the_one_loaded(ti):
    target = account("mruiz")
    target.is_active = False  # solo en memoria

    password = services.reset_account_password(ti, target)

    stored = User.objects.get(pk=target.pk)
    assert stored.is_active and stored.check_password(password)


def test_if_the_audit_fails_the_previous_password_keeps_working(ti, monkeypatch):
    target = account("mruiz")
    browser = signed_in(target)
    before = snapshot()

    def fail(*args, **kwargs):
        raise RuntimeError("sin auditoría")

    monkeypatch.setattr(services, "log_event", fail)

    with pytest.raises(RuntimeError):
        services.reset_account_password(ti, target)

    assert snapshot() == before
    assert still_in(browser)


# --- activar y desactivar (006 FR-023 a FR-025, FR-029) ---


def switched(actor, target, active):
    return updated(actor, target, is_active={"old": not active, "new": active})


def test_deactivating_keeps_roles_link_and_password_and_closes_the_session(ti, auditor):
    target = account("mruiz", "Auditor", first_name="María")
    person = employee("1024", user=target)
    browser = signed_in(target)
    before = User.objects.values().get(pk=target.pk)
    # Lo que traiga la instancia recibida no se escribe.
    target.username, target.first_name, target.is_staff = "sobrante", "Sobrante", True

    assert services.set_account_active(ti, target, False) is True

    assert User.objects.values().get(pk=target.pk) == before | {"is_active": False}
    assert role_names(target) == ["Auditor", "Empleado"]
    assert link_of(target) == person.pk
    assert not still_in(browser)
    assert records() == [switched(ti, target, False)]


def test_activating_keeps_the_password_and_does_not_revive_an_old_session(ti):
    target = account("mruiz")
    browser = signed_in(target)
    change_state(target)  # sin cerrar sesiones: alguien pudo entrar mientras se desactivaba

    assert services.set_account_active(ti, target, True) is True

    stored = User.objects.get(pk=target.pk)
    assert stored.is_active and stored.check_password(PASSWORD)
    assert not still_in(browser)
    assert Client().login(username="mruiz", password=PASSWORD)
    assert records() == [switched(ti, target, True)]


@pytest.mark.parametrize("active", [True, False], ids=["activar", "desactivar"])
@pytest.mark.parametrize("when", ["antes", "despues-de-cargarla"])
def test_an_account_already_in_that_state_is_left_alone(ti, when, active):
    target = account("mruiz", is_active=not active)

    def already():
        User.objects.filter(pk=target.pk).update(is_active=active)

    if when == "antes":
        already()
    loaded = User.objects.get(pk=target.pk)
    if when != "antes":
        already()
    before = snapshot()

    assert services.set_account_active(ti, loaded, active) is False

    assert snapshot() == before


def test_the_account_of_an_employee_who_left_is_not_activated(ti):
    target = account("mruiz", is_active=False)
    employee("1024", user=target, is_active=False)
    before = snapshot()

    with pytest.raises(ValidationError) as error:
        services.set_account_active(ti, target, True)

    assert error.value.messages == [
        "El empleado de esta cuenta está dado de baja; reactívalo primero en el directorio."
    ]
    assert snapshot() == before


def test_an_account_without_employee_is_deactivated_and_activated(ti):
    target = account("soporte")

    assert services.set_account_active(ti, target, False) is True
    assert services.set_account_active(ti, target, True) is True

    assert User.objects.get(pk=target.pk).is_active
    assert records() == [switched(ti, target, False), switched(ti, target, True)]


def test_nobody_deactivates_their_own_account(ti):
    """B7."""
    before = snapshot()

    with pytest.raises(AccessDenied) as denied:
        services.set_account_active(ti, ti, False)

    assert (denied.value.perm, denied.value.resource) == ("users.manage", ti)
    assert snapshot() == before


def test_activating_the_own_account_changes_nothing(ti):
    before = snapshot()

    assert services.set_account_active(ti, ti, True) is False

    assert snapshot() == before


@pytest.mark.parametrize("active", [True, False], ids=["activar", "desactivar"])
def test_if_the_audit_fails_the_state_and_the_sessions_stay(ti, monkeypatch, active):
    target = account("mruiz")
    browser = signed_in(target)
    if active:
        change_state(target)
    before = snapshot()
    sessions = list(Session.objects.order_by("pk").values_list("pk", flat=True))

    def fail(*args, **kwargs):
        raise RuntimeError("sin auditoría")

    monkeypatch.setattr(services, "log_event", fail)

    with pytest.raises(RuntimeError):
        services.set_account_active(ti, target, active)

    assert snapshot() == before
    assert list(Session.objects.order_by("pk").values_list("pk", flat=True)) == sessions
    if not active:
        assert still_in(browser)
