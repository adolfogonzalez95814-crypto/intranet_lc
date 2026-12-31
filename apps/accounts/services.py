import json
from contextlib import contextmanager

from django.contrib.auth import SESSION_KEY
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from apps.audit.services import log_event
from apps.authz.authorize import AccessDenied, require
from apps.authz.models import Role
from apps.authz.selectors import has_it_role, roles_of
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.employees.selectors import lock_employees

from .models import User
from .passwords import generate_password


def _employee_value(employee):
    return {"id": employee.pk, "label": str(employee)} if employee is not None else None


EMPLOYEE_TAKEN = "Ese empleado ya tiene usuario."
EMPLOYEE_INACTIVE = "Ese empleado está dado de baja; reactívalo primero en el directorio."


def link_block(employee_pk):
    """Por qué el empleado ya no se puede vincular a una cuenta, o `None` si no hay motivo."""
    row = Employee.objects.filter(pk=employee_pk).values_list("user_id", "is_active").first()
    if row is None:
        return None
    user_id, is_active = row
    if user_id is not None:
        return EMPLOYEE_TAKEN
    return None if is_active else EMPLOYEE_INACTIVE


def _move_link(user, old, new):
    """Quita el usuario de su empleado anterior y lo pone en el nuevo (research R7).

    El nuevo debe estar activo y sin usuario (005 FR-025).
    """
    old_pk = old.pk if old is not None else None
    new_pk = new.pk if new is not None else None
    if old_pk == new_pk:
        return
    if old_pk is not None:
        Employee.objects.filter(pk=old_pk).update(user=None)
    if new_pk is not None:
        # Se comprueba al escribir: después de abrir el formulario, otro TI pudo vincularlo o RH
        # pudo darlo de baja.
        free = Employee.objects.filter(pk=new_pk, user__isnull=True)
        if not free.filter(is_active=True).update(user=user):
            message = EMPLOYEE_INACTIVE if free.exists() else EMPLOYEE_TAKEN
            raise ValidationError({"employee": message})
        new.user = user


def _role_names(user):
    return sorted(role.name for role in roles_of(user))


def _chosen_role_ids(roles):
    """Roles que se eligen a mano: el base no cuenta, se pone siempre."""
    return {role.pk for role in roles if role.system_key != Role.BASE}


def access_state(is_active, roles):
    """Lo que el formulario de edición mostró del acceso: estado y roles elegidos."""
    ids = ",".join(str(pk) for pk in sorted(_chosen_role_ids(roles)))
    return f"{int(is_active)}:{ids}"


def edit_state(account, employee, roles):
    """Todo lo que mostró la ventana de edición de la intranet, para un campo oculto (006 FR-020).

    En JSON, así ningún nombre puede pasar por el límite entre dos datos.
    """
    return json.dumps(
        [
            account.username,
            employee.pk if employee is not None else None,
            account.first_name,
            account.last_name,
            sorted(_chosen_role_ids(roles)),
            account.is_active,
        ]
    )


def seen_employee(state):
    """El empleado que mostró la ventana según su `edit_state`, o `None` si no se puede saber.

    `state` llega del navegador: sirve para volver a dibujarlo, nunca para decidir.
    """
    try:
        pk = json.loads(state)[1]
    except (ValueError, TypeError, LookupError, RecursionError):
        return None
    return Employee.objects.filter(pk=pk).first() if isinstance(pk, int) else None


def lock_accounts(pks):
    """Bloquea las cuentas indicadas y las devuelve como `{id: cuenta}`, leídas de la BD.

    Siempre en orden de id: dos operaciones que cruzan las mismas cuentas piden las filas en el
    mismo orden, así que la segunda espera sin interbloqueo y ve lo que confirmó la primera. Quien
    necesite además un empleado lo bloquea después. Solo dentro de una transacción.
    """
    pks = {pk for pk in pks if pk is not None}
    rows = User.objects.select_for_update().filter(pk__in=pks).order_by("pk")
    return {row.pk: row for row in rows}


def lock_own_account(user):
    """Bloquea la cuenta de la petición y la relee en la misma instancia.

    Conserva sus permisos ya cargados. Solo dentro de una transacción.
    """
    user.refresh_from_db(from_queryset=User.objects.select_for_update())


def _lock_accounts_as_it_actor(actor, user):
    """Bloquea las cuentas de quien actúa y la editada, y devuelve la editada como está en la BD.

    En un alta `user` aún no existe: solo se bloquea a quien actúa y devuelve `None`.

    Dos personas de TI que se editan una a la otra se esperan (`lock_accounts`, 004 research R9).
    `PermissionDenied` si quien actúa ya no está activo o perdió el rol TI.
    """
    locked = lock_accounts([actor.pk, user.pk])
    if not (locked[actor.pk].is_active and has_it_role(actor, for_update=True)):
        raise PermissionDenied("Solo una persona de TI activa puede cambiar cuentas.")
    return locked.get(user.pk)


def _lock_employees_of(user, new):
    """Bloquea juntos el empleado actual de la cuenta y `new`, y devuelve el actual o `None`.

    Con la cuenta ya bloqueada nadie más cambia su empleado: basta leer cuál es y bloquearlo junto
    con el nuevo, en orden.
    """
    old_pk = Employee.objects.filter(user_id=user.pk).values_list("pk", flat=True).first()
    new_pk = new.pk if new is not None else None
    old = lock_employees([old_pk, new_pk]).get(old_pk)
    if old is not None and old.user_id != user.pk:
        return None  # la lectura sin bloqueo era vieja: ese empleado ya no es de esta cuenta
    return old


def _close_sessions(user):
    """Borra las sesiones vigentes de la cuenta (005 FR-037).

    Una cuenta inactiva no entra, pero su sesión sigue guardada y volvería a servir al activarla.
    De quién es cada sesión solo se sabe al leer sus datos, así que se revisan todas las vigentes.
    """
    own = [
        session.pk
        for session in Session.objects.filter(expire_date__gt=timezone.now()).iterator()
        if session.get_decoded().get(SESSION_KEY) == str(user.pk)
    ]
    Session.objects.filter(pk__in=own).delete()


def _forget_console_flags(user):
    """Las marcas de consola se releen de la BD al usarlas.

    Un rollback no deshace lo que `set_user_roles` puso en memoria.
    """
    for field in ("is_staff", "is_superuser"):
        user.__dict__.pop(field, None)


# `raw_password` es el nombre que le da Django al cifrarla.
@sensitive_variables("password", "raw_password")
def create_user(actor, user, employee=None, roles=()):
    """Da de alta `user` con los `roles` más el base, contraseña generada y vinculado a `employee`.

    Devuelve la contraseña inicial para mostrarla una sola vez; no se guarda ni se audita.
    La cuenta, su rol y su auditoría se guardan juntos o ninguno (FR-019, FR-031, FR-032;
    004 FR-017, FR-030).
    """
    password = generate_password()
    user.set_password(password)
    with transaction.atomic():
        # Primero quien actúa, como en `save_employee`: la auditoría bloquea su fila y con el
        # empleado ya tomado habría interbloqueo.
        _lock_accounts_as_it_actor(actor, user)
        user.save()
        set_user_roles(user, roles)  # añade el base y deriva del rol TI las marcas de consola
        _move_link(user, None, employee)
        values = {
            "username": user.username,
            "employee": _employee_value(employee),
            "roles": _role_names(user),
        }
        log_event(actor, "users.create", "user", user.pk, "ALLOW", {"values": values})
    return password


# Lo que cambia el formulario de edición. La contraseña queda fuera: un formulario viejo devolvería
# el hash anterior a un restablecimiento. Las marcas solo salen de los roles.
EDITED_FIELDS = ("username", "first_name", "last_name", "is_active", "last_login", "date_joined")


ACCOUNT_EMPLOYEE_INACTIVE = (
    "El empleado de esta cuenta está dado de baja; reactívalo primero en el directorio."
)


def update_user(actor, user, employee, roles, *, seen_state=None):
    """Guarda `user`, cambia o quita su empleado y deja en él los `roles` más el base.

    Solo una persona de TI activa (004 FR-022), y nunca sobre sus propios roles ni su estado (B2,
    FR-034). Cambiar el estado cierra las sesiones de la cuenta. Audita nombre de usuario, nombre y
    apellidos (006 FR-029), empleado, roles y estado en un solo evento y solo si algo cambió; el
    cambio y su registro se guardan juntos o ninguno (003 FR-031, FR-032; 004 FR-030).

    No activa la cuenta de un empleado dado de baja ni la vincula a uno: una baja solo se deshace
    reactivando al empleado (005 FR-025).

    `seen_state` es el `access_state` que mostró el formulario: si ya no es el de la BD, no se
    guarda nada. Se compara con las cuentas bloqueadas, sin hueco hasta el guardado.
    """
    with transaction.atomic():
        stored = _lock_accounts_as_it_actor(actor, user)
        if seen_state is not None and seen_state != access_state(stored.is_active, roles_of(user)):
            raise ValidationError(
                "Los roles o el estado de esta cuenta cambiaron mientras la editaba. No se guardó "
                "nada: revise los datos actuales y vuelva a intentarlo."
            )
        roles_changed = _chosen_role_ids(roles) != _chosen_role_ids(roles_of(user))
        state_changed = stored.is_active != user.is_active
        if actor.pk == user.pk and (roles_changed or state_changed):
            raise PermissionDenied("Nadie cambia sus propios roles ni el estado de su cuenta.")

        old = _lock_employees_of(user, employee)
        # `old` ya está bloqueado y leído de la BD; si la cuenta pasa a otro, decide `_move_link`.
        activated = state_changed and user.is_active
        if activated and old is not None and old == employee and not old.is_active:
            raise ValidationError(ACCOUNT_EMPLOYEE_INACTIVE)
        old_roles = _role_names(user)
        user.save(update_fields=EDITED_FIELDS)
        if state_changed:
            # También al activar: alguien pudo entrar justo mientras se desactivaba la cuenta.
            _close_sessions(user)
        _move_link(user, old, employee)
        if roles_changed:
            set_user_roles(user, roles)
            _forget_console_flags(user)

        changes = {}
        for field in ("username", "first_name", "last_name"):
            old_value, new_value = getattr(stored, field), getattr(user, field)
            if old_value != new_value:
                changes[field] = {"old": old_value, "new": new_value}
        if _employee_value(old) != _employee_value(employee):
            changes["employee"] = {"old": _employee_value(old), "new": _employee_value(employee)}
        if roles_changed:
            changes["roles"] = {"old": old_roles, "new": _role_names(user)}
        if state_changed:
            changes["is_active"] = {"old": stored.is_active, "new": user.is_active}
        if changes:
            log_event(actor, "users.update", "user", user.pk, "ALLOW", {"changes": changes})
    return user


def deactivate_account(actor, account):
    """Desactiva la cuenta de un empleado dado de baja y cierra sus sesiones, con su registro.

    Es lo único que RH puede hacer con una cuenta (005 FR-019). No comprueba permisos: solo la
    llama `employees.services.deactivate_employee`, que ya decidió con la cuenta bloqueada y activa.
    """
    with transaction.atomic():
        account.is_active = False
        account.save(update_fields=["is_active"])
        _close_sessions(account)
        changes = {"is_active": {"old": True, "new": False}}
        log_event(actor, "users.update", "user", account.pk, "ALLOW", {"changes": changes})


def _save_password(actor, user, data=None):
    """Guarda el hash ya calculado y su evento, juntos o ninguno (004 FR-030).

    Las cuentas se bloquean en el mismo orden que en `update_user`; el hash se calcula antes para
    no alargar el bloqueo.
    """
    with transaction.atomic():
        _lock_accounts_as_it_actor(actor, user)
        user.save(update_fields=["password"])
        log_event(actor, "users.reset_password", "user", user.pk, "ALLOW", data)


@sensitive_variables("password", "raw_password")
def reset_password(actor, user):
    """Genera una contraseña nueva para `user` y la devuelve (FR-018, FR-019).

    Cambiar la contraseña cambia el hash de sesión, así que las sesiones abiertas de la cuenta
    dejan de ser válidas. La clave no se guarda ni se audita: solo se devuelve para mostrarla.
    """
    password = generate_password()
    user.set_password(password)
    _save_password(actor, user)
    return password


@sensitive_variables("password", "raw_password")
def set_password(actor, user, password):
    """Pone a `user` la contraseña que TI escribió, o ninguna con `password=None`."""
    if password is None:
        user.set_unusable_password()
    else:
        user.set_password(password)
    _save_password(actor, user, {"mode": "disabled" if password is None else "manual"})


# --- Escrituras de la intranet (006): envuelven a las de la consola (research R4) ---


@contextmanager
def _denied_as_intranet(account):
    """Toda negación de la intranet sale como `AccessDenied`, que es la que se audita (006 FR-030).

    Las funciones de la consola lanzan `PermissionDenied` y siguen igual.
    """
    try:
        yield
    except PermissionDenied as error:
        raise AccessDenied("users.manage", account) from error


def create_account(actor, data, roles):
    """Alta desde "Usuarios en sistema"; devuelve la contraseña inicial (006 FR-021).

    `data` trae `username`, `employee` (o `None`), `first_name` y `last_name`; con empleado, el
    nombre es el suyo y los recibidos se ignoran (FR-016). El formato del usuario lo valida el
    formulario. Un usuario repetido o un empleado que ya no se puede vincular salen como
    `ValidationError` de su campo.
    """
    employee = data["employee"]
    names = {} if employee is not None else {k: data[k] for k in ("first_name", "last_name")}
    account = User(username=data["username"], **names)
    require(actor, "users.manage", account)
    try:
        with _denied_as_intranet(account):
            return create_user(actor, account, employee, roles)
    except IntegrityError:
        # Otra persona tomó el nombre después de validar. Ya fuera de la transacción deshecha se
        # ve su fila; si el choque es por otra causa, sigue siendo el error original.
        account.validate_unique()
        raise


@sensitive_variables("password")
def update_account(actor, account, data, roles, seen_state):
    """Edición desde "Usuarios en sistema"; devuelve la contraseña nueva o `None` (006 FR-037).

    `data` es la de `create_account` y `seen_state`, el `edit_state` que mostró la ventana: si ya no
    es el de la BD, no se guarda nada (FR-020). Los valores se escriben sobre la cuenta leída con
    bloqueo, no sobre `account`: un acceso ocurrido entre medias conserva su fecha. Si la cuenta
    deja de ser de su empleado, se restablece la contraseña en la misma transacción. En la cuenta
    propia no cambian los roles (B2) ni el empleado que ya tiene.
    """
    require(actor, "users.manage", account)
    employee = data["employee"]
    stored = account
    try:
        with _denied_as_intranet(account), transaction.atomic():
            # Cuentas primero y empleados después, como en `update_user`.
            stored = _lock_accounts_as_it_actor(actor, account)
            old = _lock_employees_of(stored, employee)
            current_roles = list(roles_of(stored))
            own = actor.pk == stored.pk
            # La ventana no envía los roles propios (research R8): si llegan otros es una
            # manipulación, diga lo que diga `seen_state`.
            if own and _chosen_role_ids(roles) != _chosen_role_ids(current_roles):
                raise PermissionDenied("Nadie cambia sus propios roles.")
            # Antes de mirar el empleado: una ventana vieja no es una manipulación.
            if seen_state != edit_state(stored, old, current_roles):
                raise ValidationError(
                    "Los datos de esta cuenta cambiaron mientras la editaba. No se guardó nada: "
                    "revise los datos actuales y vuelva a intentarlo."
                )
            leaves_employee = old is not None and old != employee
            if own and leaves_employee:
                raise PermissionDenied("Nadie cambia el empleado de su propia cuenta.")
            stored.username = data["username"]
            if employee is None:
                stored.first_name, stored.last_name = data["first_name"], data["last_name"]
            # Si es el mismo empleado, el recién leído: con el del formulario, un nombre que RH
            # corrigió entre medias quedaría auditado como cambio de empleado.
            update_user(actor, stored, old if old == employee else employee, roles)
            password = reset_password(actor, stored) if leaves_employee else None
        return password
    except IntegrityError:
        # Como en `create_account`: si el choque es el nombre de usuario, sale en su campo.
        stored.validate_unique()
        raise


INACTIVE_ACCOUNT = "Esta cuenta está desactivada; actívela primero."


def require_other_account(actor, account):
    """`AccessDenied` si `actor` no administra cuentas o `account` es la suya (B7).

    Vale para restablecer la contraseña (sin pedir la actual, una sesión abierta bastaría para
    quedarse con la cuenta) y para desactivar. Las ventanas lo preguntan antes de ofrecerlo.
    """
    require(actor, "users.manage", account)
    if actor.pk == account.pk:
        raise AccessDenied("users.manage", account)


@sensitive_variables("password")
def reset_account_password(actor, account):
    """Restablece desde "Usuarios en sistema" y devuelve la contraseña nueva (006 FR-022).

    Nunca la propia (`require_other_account`) ni la de una desactivada, según está en la BD; la
    consola sí puede.
    """
    require_other_account(actor, account)
    with _denied_as_intranet(account), transaction.atomic():
        stored = _lock_accounts_as_it_actor(actor, account)
        if not stored.is_active:
            raise ValidationError(INACTIVE_ACCOUNT)
        password = reset_password(actor, stored)
    return password


def set_account_active(actor, account, active):
    """Activa o desactiva desde "Usuarios en sistema" (006 FR-023, FR-024).

    Solo cambia el estado: se escribe sobre la cuenta leída con bloqueo, con su empleado y sus
    roles de ahora. Devuelve `False`, sin escribir nada, si ya estaba así. Nadie desactiva la
    propia (B7).
    """
    if active:
        require(actor, "users.manage", account)
    else:
        require_other_account(actor, account)
    with _denied_as_intranet(account), transaction.atomic():
        stored = _lock_accounts_as_it_actor(actor, account)
        if stored.is_active == active:
            return False
        employee = _lock_employees_of(stored, None)
        stored.is_active = active
        update_user(actor, stored, employee, list(roles_of(stored)))
    return True
