"""Tablas de permisos y roles (docs/PERMISOS.md §2)."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower

from .permissions import ALL, DEPARTMENT, OWN, PERMISSIONS


class Permission(models.Model):
    """Copia del catálogo en la BD. La escriben las migraciones de datos y `sync_permissions`."""

    code = models.CharField("código", max_length=64, unique=True)
    description = models.CharField("descripción", max_length=255)

    class Meta:
        db_table = "permissions"
        verbose_name = "permiso"
        verbose_name_plural = "permisos"
        ordering = ["code"]

    def __str__(self):
        return self.code


class Role(models.Model):
    # Identifica a los roles de sistema sin comparar su nombre (docs/PERMISOS.md §13).
    BASE = "base"
    IT = "it"

    name = models.CharField("nombre", max_length=100)
    description = models.CharField("descripción", max_length=255, blank=True)
    system_key = models.CharField(
        "clave de sistema", max_length=16, null=True, blank=True, unique=True, editable=False
    )

    class Meta:
        db_table = "roles"
        verbose_name = "rol"
        verbose_name_plural = "roles"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="uniq_roles_name_ci"),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.name = (self.name or "").strip()
        super().save(*args, **kwargs)

    def clean(self):
        self.name = (self.name or "").strip()
        if not self.name:
            raise ValidationError({"name": "Este campo es obligatorio."})
        if Role.objects.filter(name__iexact=self.name).exclude(pk=self.pk).exists():
            raise ValidationError({"name": "Ya existe un rol con ese nombre."})

    @property
    def is_system(self):
        return self.system_key is not None


class RolePermission(models.Model):
    class Scope(models.TextChoices):
        OWN = OWN, "Propio"
        DEPARTMENT = DEPARTMENT, "Departamento"
        ALL = ALL, "Todos"

    role = models.ForeignKey(
        Role, on_delete=models.CASCADE, related_name="role_permissions", verbose_name="rol"
    )
    permission = models.ForeignKey(
        Permission,
        on_delete=models.CASCADE,
        related_name="role_permissions",
        verbose_name="permiso",
    )
    scope = models.CharField("alcance", max_length=16, choices=Scope)

    class Meta:
        db_table = "role_permissions"
        verbose_name = "permiso del rol"
        verbose_name_plural = "permisos del rol"
        ordering = ["permission__code"]
        constraints = [
            models.UniqueConstraint(
                fields=["role", "permission"], name="uniq_role_permissions_role_permission"
            ),
        ]

    def __str__(self):
        return f"{self.permission} ({self.get_scope_display()})"

    def clean(self):
        if self.permission_id is None or not self.scope:
            return  # ya lo señala la validación de campos obligatorios
        code = self.permission.code
        if code not in PERMISSIONS:
            raise ValidationError({"permission": f"El permiso {code} no está en el catálogo."})
        scopes = PERMISSIONS[code].scopes
        if self.scope not in scopes:
            valid = ", ".join(self.Scope(scope).label for scope in scopes)
            raise ValidationError({"scope": f"El permiso {code} solo admite: {valid}."})


class UserRole(models.Model):
    """Rol de una cuenta. Solo la escribe `authz.services.set_user_roles`."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="user_roles",
        verbose_name="usuario",
    )
    role = models.ForeignKey(
        Role, on_delete=models.PROTECT, related_name="user_roles", verbose_name="rol"
    )

    class Meta:
        db_table = "user_roles"
        verbose_name = "rol del usuario"
        verbose_name_plural = "roles del usuario"
        constraints = [
            models.UniqueConstraint(fields=["user", "role"], name="uniq_user_roles_user_role"),
        ]

    def __str__(self):
        return f"{self.user} · {self.role}"
