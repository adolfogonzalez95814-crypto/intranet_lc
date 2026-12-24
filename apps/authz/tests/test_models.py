import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from apps.authz.models import Permission, Role, RolePermission, UserRole
from apps.authz.permissions import PERMISSIONS

pytestmark = pytest.mark.django_db


def make_permission(code):
    """El permiso del catálogo, exista ya en la BD o no."""
    defaults = {"description": PERMISSIONS[code].description}
    return Permission.objects.get_or_create(code=code, defaults=defaults)[0]


@pytest.fixture
def role():
    return Role.objects.create(name="Auditor")


@pytest.fixture
def user():
    return get_user_model().objects.create_user("lperez", "Clave-larga-de-prueba-1")


# --- Permission


def test_permission_code_is_unique():
    make_permission("employees.view")
    with pytest.raises(IntegrityError), transaction.atomic():
        Permission.objects.create(code="employees.view", description="Otra")


def test_permission_reads_as_its_code():
    assert str(make_permission("employees.view")) == "employees.view"


# --- Role


def test_role_name_is_stripped():
    assert Role.objects.create(name="  Auditor  ").name == "Auditor"


@pytest.mark.parametrize("name", ["AUDITOR", "  auditor  "])
def test_duplicate_role_name_is_rejected_on_the_field(role, name):
    with pytest.raises(ValidationError) as exc:
        Role(name=name).full_clean()
    assert exc.value.message_dict["name"] == ["Ya existe un rol con ese nombre."]


def test_blank_role_name_is_rejected_on_the_field():
    with pytest.raises(ValidationError) as exc:
        Role(name="   ").full_clean()
    assert exc.value.message_dict["name"] == ["Este campo es obligatorio."]


def test_database_constraint_backs_up_role_name(role):
    with pytest.raises(IntegrityError), transaction.atomic():
        Role.objects.create(name="AUDITOR")


def test_role_can_be_validated_again_without_colliding_with_itself(role):
    role.full_clean()


def test_ordinary_roles_share_an_empty_system_key(role):
    other = Role.objects.create(name="Supervisor")
    assert role.system_key is None
    assert other.system_key is None
    assert not role.is_system


def test_system_key_is_unique_and_marks_the_role_as_system():
    assert Role.objects.create(name="Auditor", system_key="prueba").is_system
    with pytest.raises(IntegrityError), transaction.atomic():
        Role.objects.create(name="Supervisor", system_key="prueba")


# --- RolePermission


@pytest.mark.parametrize(
    ("code", "scope", "message"),
    [
        ("employees.manage", "own", "El permiso employees.manage solo admite: Todos."),
        ("employees.manage", "department", "El permiso employees.manage solo admite: Todos."),
        (
            "documents.manage",
            "own",
            "El permiso documents.manage solo admite: Departamento, Todos.",
        ),
    ],
)
def test_invalid_scope_is_rejected_on_the_field(role, code, scope, message):
    item = RolePermission(role=role, permission=make_permission(code), scope=scope)
    with pytest.raises(ValidationError) as exc:
        item.full_clean()
    assert exc.value.message_dict == {"scope": [message]}


@pytest.mark.parametrize(
    ("code", "scope"),
    [(code, scope) for code, perm in PERMISSIONS.items() for scope in perm.scopes],
)
def test_every_scope_of_the_catalog_is_accepted(role, code, scope):
    RolePermission(role=role, permission=make_permission(code), scope=scope).full_clean()


def test_permission_outside_the_catalog_cannot_be_given_to_a_role(role):
    retired = Permission.objects.create(code="old.view", description="Retirado")
    with pytest.raises(ValidationError) as exc:
        RolePermission(role=role, permission=retired, scope="all").full_clean()
    assert exc.value.message_dict == {"permission": ["El permiso old.view no está en el catálogo."]}


def test_same_permission_twice_in_a_role_is_rejected(role):
    permission = make_permission("employees.view")
    RolePermission.objects.create(role=role, permission=permission, scope="own")
    with pytest.raises(ValidationError):
        RolePermission(role=role, permission=permission, scope="all").full_clean()
    with pytest.raises(IntegrityError), transaction.atomic():
        RolePermission.objects.create(role=role, permission=permission, scope="all")


def test_deleting_a_permission_removes_it_from_every_role(role):
    permission = make_permission("employees.view")
    RolePermission.objects.create(role=role, permission=permission, scope="own")
    permission.delete()
    assert not role.role_permissions.exists()


# --- UserRole


def test_same_role_twice_for_a_user_is_rejected(role, user):
    UserRole.objects.create(user=user, role=role)
    with pytest.raises(IntegrityError), transaction.atomic():
        UserRole.objects.create(user=user, role=role)


def test_role_in_use_cannot_be_deleted(role, user):
    UserRole.objects.create(user=user, role=role)
    with pytest.raises(ProtectedError):
        role.delete()
    assert Role.objects.filter(pk=role.pk).exists()


def test_unused_role_is_deleted_with_its_permissions(role):
    item = RolePermission.objects.create(
        role=role, permission=make_permission("employees.view"), scope="own"
    )
    role.delete()
    assert not RolePermission.objects.filter(pk=item.pk).exists()


def test_assignments_read_clearly_in_the_console(role, user):
    item = RolePermission(role=role, permission=make_permission("employees.view"), scope="own")
    assert str(role) == "Auditor"
    assert str(item) == "employees.view (Propio)"
    assert str(UserRole(user=user, role=role)) == "lperez · Auditor"


def test_missing_scope_is_reported_once_as_required(role):
    item = RolePermission(role=role, permission=make_permission("employees.view"), scope="")
    with pytest.raises(ValidationError) as exc:
        item.full_clean()
    assert list(exc.value.message_dict) == ["scope"]
    assert len(exc.value.message_dict["scope"]) == 1
