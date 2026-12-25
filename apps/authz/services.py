"""Escrituras de permisos y roles."""

import logging

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction

from apps.audit.services import audit_changes, audit_values, log_event

from .models import Permission, Role, RolePermission, UserRole
from .permissions import PERMISSIONS, SCOPE_RANK
from .selectors import has_it_role, permissions_of

logger = logging.getLogger(__name__)

ROLE_FIELDS = ("name", "description")


def log_denied(request, denied):
    """Deja en la auditoría una escritura denegada (FR-028), sin nada de lo que se envió.

    Si no se puede escribir, queda el error técnico: la petición sigue denegada.
    """
    if denied.resource is None:
        entity, entity_id = "endpoint", request.resolver_match.view_name
    else:
        # Al dar de alta, el registro todavía no tiene clave.
        entity, entity_id = denied.resource._meta.model_name, denied.resource.pk or ""
    try:
        log_event(
            request.user,
            denied.perm,
            entity,
            str(entity_id)[:64],  # una ruta puede pasar del largo de la columna
            result="DENY",
            # `path` no lleva la cadena de consulta.
            data={"permission": denied.perm, "method": request.method, "path": request.path},
        )
    except Exception:
        logger.exception("No se pudo auditar la denegación de %s", denied.perm)


@transaction.atomic
def sync_catalog():
    """Deja la BD igual al catálogo y da al rol TI todos los permisos (FR-004).

    No toca los demás roles, salvo que pierden los permisos retirados. Devuelve los códigos que
    retiró.
    """
    retired = Permission.objects.exclude(code__in=PERMISSIONS)
    retired_codes = list(retired.values_list("code", flat=True))
    retired.delete()

    it_role = Role.objects.get(system_key=Role.IT)
    for code, perm in PERMISSIONS.items():
        permission, _ = Permission.objects.update_or_create(
            code=code, defaults={"description": perm.description}
        )
        RolePermission.objects.update_or_create(
            role=it_role,
            permission=permission,
            defaults={"scope": max(perm.scopes, key=SCOPE_RANK.get)},
        )
    return retired_codes


@transaction.atomic
def set_user_roles(user, roles):
    """Reemplaza los roles de la cuenta y deriva de ellos el acceso a la consola (FR-022).

    El rol base va siempre. Es la única escritura de `UserRole` fuera de las migraciones, para que
    el rol TI y las marcas `is_staff` e `is_superuser` no puedan separarse.
    """
    wanted = {Role.objects.get(system_key=Role.BASE), *roles}
    UserRole.objects.filter(user=user).delete()
    try:
        UserRole.objects.bulk_create(UserRole(user=user, role=role) for role in wanted)
    except IntegrityError as error:
        # Otra persona borró el rol después de abrir el formulario.
        raise ValidationError("Uno de los roles elegidos ya no existe.") from error

    is_it = any(role.system_key == Role.IT for role in wanted)
    user._meta.model.objects.filter(pk=user.pk).update(is_staff=is_it, is_superuser=is_it)
    user.refresh_from_db(fields=["is_staff", "is_superuser"])
    if hasattr(user, "perms"):
        del user.perms  # los permisos ya cargados son los de antes


def permissions_state(permissions):
    """Los permisos que mostró el formulario de un rol, para saber si siguen siendo esos."""
    return ",".join(f"{code}:{scope}" for code, scope in sorted(permissions.items()))


@transaction.atomic
def save_role(actor, role, permissions, *, seen_state=None):
    """Guarda el rol, sus permisos (`{código: alcance}`) y un solo evento, juntos o nada (FR-030).

    Reemplaza todos los permisos del rol. TI no se edita y en Empleado solo cambian los permisos
    (FR-023). `seen_state` es el `permissions_state` que mostró el formulario: si ya no es el de la
    BD, no se guarda nada, para no devolver un acceso recién retirado.
    """
    _lock_it_actor(actor)
    creating = role.pk is None
    if creating:
        role.system_key = None  # los roles de sistema solo los crea la migración
        before = None
    else:
        stored = _lock_role(role)
        before = _role_values(stored)
        if seen_state is not None and seen_state != permissions_state(before["permissions"]):
            raise ValidationError(
                "Los permisos de este rol cambiaron mientras lo editaba. No se guardó nada: "
                "revise los datos actuales y vuelva a intentarlo."
            )
        # Manda la clave guardada, no la que traiga la instancia.
        if stored.system_key == Role.IT:
            raise ValidationError("El rol TI no se edita: sus permisos los pone el sistema.")
        role.system_key = stored.system_key
    role.full_clean(validate_unique=False, validate_constraints=False)
    if role.system_key == Role.BASE and (role.name, role.description) != (
        stored.name,
        stored.description,
    ):
        raise ValidationError(f"En el rol {stored.name} solo se editan los permisos.")
    grants = _checked_grants(role, permissions)

    try:
        role.save(update_fields=None if creating else ROLE_FIELDS)
    except IntegrityError as error:
        # `clean()` ya lo miró, pero otra persona pudo guardar ese nombre al mismo tiempo.
        raise ValidationError("Ya existe un rol con ese nombre.") from error
    RolePermission.objects.filter(role=role).exclude(permission__code__in=permissions).delete()
    for grant in grants:
        RolePermission.objects.update_or_create(
            role=role, permission=grant.permission, defaults={"scope": grant.scope}
        )

    after = _role_values(role)
    if creating:
        log_event(actor, "roles.create", "role", role.pk, "ALLOW", {"values": after})
    elif changes := audit_changes(before, after):
        log_event(actor, "roles.update", "role", role.pk, "ALLOW", {"changes": changes})
    return role


@transaction.atomic
def delete_role(actor, role):
    """Borra un rol que no sea de sistema ni esté en uso, y audita lo que tenía (FR-023, FR-030)."""
    _lock_it_actor(actor)
    # Con la fila bloqueada nadie puede asignar el rol hasta que termine el borrado.
    stored = _lock_role(role)
    if stored.is_system:
        raise ValidationError("Un rol de sistema no se borra.")
    if UserRole.objects.filter(role=stored).exists():
        raise ValidationError(f"El rol {stored.name} está en uso: quítelo antes a quien lo tiene.")
    values = _role_values(stored)
    pk = stored.pk
    stored.delete()
    log_event(actor, "roles.delete", "role", pk, "ALLOW", {"values": values})


def _lock_it_actor(actor):
    """`PermissionDenied` si quien cambia roles ya no está activo o perdió el rol TI.

    Lee con bloqueo y primero la cuenta, en el mismo orden que la edición de cuentas (research R9):
    así un retiro de acceso simultáneo se ve y no hay interbloqueo.
    """
    active = get_user_model().objects.select_for_update().filter(pk=actor.pk, is_active=True)
    if not (active.values_list("pk", flat=True) and has_it_role(actor, for_update=True)):
        raise PermissionDenied("Solo una persona de TI activa puede cambiar roles.")


def _lock_role(role):
    stored = Role.objects.select_for_update().filter(pk=role.pk).first()
    if stored is None:
        raise ValidationError("Ese rol ya no existe: otra persona lo borró.")
    return stored


def _role_values(role):
    permissions = permissions_of(role, for_update=True)
    return {**audit_values(role, ROLE_FIELDS), "permissions": permissions}


def _checked_grants(role, permissions):
    """Cada par `código: alcance` validado como lo haría el formulario, antes de escribir nada."""
    catalog = Permission.objects.in_bulk(field_name="code")
    grants = []
    for code, scope in permissions.items():
        if code not in PERMISSIONS or code not in catalog:
            raise ValidationError(f"El permiso {code} no está en el catálogo.")
        grant = RolePermission(role=role, permission=catalog[code], scope=scope)
        # `role` se excluye porque un alta todavía no lo tiene guardado.
        grant.full_clean(exclude=["role"], validate_unique=False, validate_constraints=False)
        grants.append(grant)
    return grants
