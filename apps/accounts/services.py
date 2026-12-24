from django.core.exceptions import ValidationError
from django.db import transaction
from django.views.decorators.debug import sensitive_variables

from apps.audit.services import log_event
from apps.authz.services import set_user_roles
from apps.employees.models import Employee

from .models import User
from .passwords import generate_password


def _employee_value(employee):
    return {"id": employee.pk, "label": str(employee)} if employee is not None else None


def _move_link(user, old, new):
    """Quita el usuario de su empleado anterior y lo pone en el nuevo (research R7)."""
    old_pk = old.pk if old is not None else None
    new_pk = new.pk if new is not None else None
    if old_pk == new_pk:
        return
    if old_pk is not None:
        Employee.objects.filter(pk=old_pk).update(user=None)
    if new_pk is not None:
        # Solo si sigue libre: otro TI pudo vincularlo después de abrir el formulario.
        if not Employee.objects.filter(pk=new_pk, user__isnull=True).update(user=user):
            raise ValidationError({"employee": "Ese empleado ya tiene usuario."})
        new.user = user


@sensitive_variables("password")
def create_user(actor, user, employee=None):
    """Da de alta `user` con el rol base, contraseña generada y vinculado a `employee`.

    Devuelve la contraseña inicial para mostrarla una sola vez; no se guarda ni se audita.
    La cuenta, su rol y su auditoría se guardan juntos o ninguno (FR-019, FR-031, FR-032;
    004 FR-017, FR-030).
    """
    password = generate_password()
    with transaction.atomic():
        user.set_password(password)
        user.save()
        set_user_roles(user, [])  # añade el base y quita cualquier marca de consola
        _move_link(user, None, employee)
        values = {
            "username": user.username,
            "employee": _employee_value(employee),
            "roles": sorted(user.user_roles.values_list("role__name", flat=True)),
        }
        log_event(actor, "users.create", "user", user.pk, "ALLOW", {"values": values})
    return password


def update_user(actor, user, employee):
    """Guarda `user` y cambia o quita su empleado; audita solo el nombre de usuario y el
    empleado, en un solo evento y solo si alguno cambió (FR-017, FR-018, FR-031, FR-032)."""
    with transaction.atomic():
        stored = User.objects.select_for_update().get(pk=user.pk)
        old = Employee.objects.select_for_update().filter(user_id=user.pk).first()
        user.save()
        _move_link(user, old, employee)
        changes = {}
        if stored.username != user.username:
            changes["username"] = {"old": stored.username, "new": user.username}
        if _employee_value(old) != _employee_value(employee):
            changes["employee"] = {"old": _employee_value(old), "new": _employee_value(employee)}
        if changes:
            log_event(actor, "users.update", "user", user.pk, "ALLOW", {"changes": changes})
    return user


@sensitive_variables("password")
def reset_password(actor, user):
    """Genera una contraseña nueva para `user` y la devuelve (FR-018, FR-019).

    Cambiar la contraseña cambia el hash de sesión, así que las sesiones abiertas de la cuenta
    dejan de ser válidas. La clave no se guarda ni se audita: solo se devuelve para mostrarla.
    """
    password = generate_password()
    with transaction.atomic():
        user.set_password(password)
        user.save(update_fields=["password"])
        log_event(actor, "users.reset_password", "user", user.pk, "ALLOW")
    return password
