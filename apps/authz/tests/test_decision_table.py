"""Tabla de decisión de docs/PERMISOS.md §12: una prueba por fila (la 13 va con la consola)."""

import logging

import pytest
from django.contrib.auth.models import AnonymousUser
from django.db.models import Q
from django.template import Context, Template
from django.test import RequestFactory

from apps.accounts import services
from apps.accounts.models import User
from apps.accounts.tests.users_helpers import save_window
from apps.authz import rules
from apps.authz.authorize import AccessDenied, authorize, require
from apps.authz.decorators import require_perm
from apps.authz.models import Permission, Role, RolePermission, UserRole
from apps.authz.permissions import PERMISSIONS
from apps.authz.scope_filter import scope_filter
from apps.authz.services import set_user_roles
from apps.documents.models import EquipmentType
from apps.employees.models import Employee

pytestmark = pytest.mark.django_db

VIEW = "employees.view"
MANAGE = "users.manage"


def can(org, who, perm=VIEW, record=None):
    resource = org.employees[record] if record else None
    return authorize(org.users[who], perm, resource)


def test_row_01_inactive_account_with_it_role_is_denied(org):
    assert not can(org, "ti_inactive", record="ti_inactive")
    assert not can(org, "ti_inactive")


def test_row_02_permission_outside_the_catalog_is_denied_and_logged(org, caplog):
    with caplog.at_level(logging.ERROR):
        assert not can(org, "luis", "tickets.delete")
        assert not can(org, "ti", "tickets.delete")
    assert [r.levelno for r in caplog.records] == [logging.ERROR, logging.ERROR]
    assert "tickets.delete" in caplog.text


def test_row_02_a_retired_code_still_in_the_database_is_denied(org):
    """Entre un despliegue y `sync_permissions`, TI todavía tiene en la BD lo retirado."""
    retired = Permission.objects.create(code="old.view", description="Retirado")
    it_role = Role.objects.get(system_key=Role.IT)
    RolePermission.objects.create(role=it_role, permission=retired, scope="all")
    assert not can(org, "ti", "old.view")
    assert not can(org, "ti", "old.view", "ana")
    assert not Employee.objects.filter(
        scope_filter(org.users["ti"], "old.view", "employee")
    ).exists()


def test_row_11_department_scope_without_department_is_denied(base_role_004, org):
    assert not can(org, "boss_nodept", record="no_department")
    assert not can(org, "boss_no_employee", record="no_department")


def test_row_12_widest_scope_of_several_roles_wins(org):
    assert can(org, "boss_a", record="no_account_a")


def test_row_18_rh_cannot_view_accounts(org):
    assert not can(org, "rh", "users.view")


def test_row_19_it_can_view_accounts(org):
    assert can(org, "ti", "users.view")


def test_row_20_boss_views_an_employee_of_the_department(org):
    assert can(org, "boss_a", record="luis")


def test_row_21_boss_views_another_department_through_the_base_role(org):
    assert can(org, "boss_a", record="ana")


def test_row_22_employee_views_their_own_record(org):
    assert can(org, "luis", record="luis")


def test_row_23_employee_views_someone_else(org):
    assert can(org, "luis", record="eva")


def test_row_24_direct_manager_views_a_report_of_another_department(base_role_004, org):
    assert can(org, "ana", record="luis")


def test_row_25_rh_views_any_department(org):
    assert can(org, "rh", record="ana")
    assert can(org, "rh", record="no_department")


def test_row_26_a_block_rule_beats_every_permission(org, monkeypatch):
    blocked = org.employees["ana"].pk
    example = rules.Rule(
        VIEW, "employee", lambda user, record: record.pk == blocked, lambda user: Q(pk=blocked)
    )
    monkeypatch.setattr(rules, "BLOCK_RULES", [example])
    assert not can(org, "ti", record="ana")
    assert not can(org, "ana", record="ana")
    assert can(org, "ti", record="luis")


def test_row_26_a_block_rule_also_beats_a_grant_rule(org, monkeypatch):
    blocked = org.employees["luis"].pk
    assert can(org, "ana", record="luis")
    example = rules.Rule(
        VIEW, "employee", lambda user, record: record.pk == blocked, lambda user: Q(pk=blocked)
    )
    monkeypatch.setattr(rules, "BLOCK_RULES", [example])
    assert not can(org, "ana", record="luis")


def test_row_27_department_scope_on_another_department_is_denied(base_role_004, org):
    assert not can(org, "boss_a", record="ana")
    assert can(org, "boss_a", record="luis")  # paso 9: el suyo sí


def test_row_28_own_scope_on_someone_else_is_denied(base_role_004, org):
    assert not can(org, "luis", record="eva")


def test_row_29_own_scope_on_the_own_record_is_allowed(base_role_004, org):
    assert can(org, "luis", record="luis")


def test_row_30_employee_cannot_view_their_own_documents(org):
    assert not can(org, "luis", "documents.view", "luis")
    assert not can(org, "luis", "documents.view")


def doors(user, record):
    """Las cuatro puertas de `users.manage`: vista, `require()`, plantilla y listado."""

    @require_perm(MANAGE)
    def view(request):
        return "hecho"

    def passes(call):
        try:
            call()
        except AccessDenied as error:
            assert error.perm == MANAGE
            return False
        return True

    request = RequestFactory().get("/")
    request.user = user
    source = '{% load authz %}{% if_can "users.manage" %}sí{% else %}no{% endif_can %}'
    listed = User.objects.filter(scope_filter(user, MANAGE, "user"))
    return {
        "view": passes(lambda: view(request)),
        "require": passes(lambda: require(user, MANAGE)),
        "require_record": passes(lambda: require(user, MANAGE, record)),
        "if_can": Template(source).render(Context({"request": request})),
        "listed": sorted(listed.values_list("username", flat=True)),
    }


CLOSED = {"view": False, "require": False, "require_record": False, "if_can": "no", "listed": []}


def opened():
    everyone = sorted(User.objects.values_list("username", flat=True))
    return {"view": True, "require": True, "require_record": True, "if_can": "sí"} | {
        "listed": everyone
    }


def test_row_31_it_can_manage_accounts(org):
    assert can(org, "ti", MANAGE)
    assert doors(org.users["ti"], org.users["ana"]) == opened()


def test_row_32_rh_cannot_manage_accounts(org, caplog):
    with caplog.at_level(logging.ERROR):
        assert not can(org, "rh", MANAGE)
        assert doors(org.users["rh"], org.users["ana"]) == CLOSED
    assert not caplog.records  # el permiso está en el catálogo: niega la regla, no el paso 2


def test_row_33_the_permission_given_to_another_role_does_not_work(org):
    rh = Role.objects.get(name="RH")
    permission = Permission.objects.get(code=MANAGE)
    RolePermission.objects.create(role=rh, permission=permission, scope="all")
    user = User.objects.get(username="rh")

    assert not authorize(user, MANAGE)
    assert user.perms[MANAGE] == "all"  # el permiso sí le llega: lo niega B6
    assert doors(user, org.users["ana"]) == CLOSED
    assert doors(user, user) == CLOSED  # tampoco sobre la cuenta propia
    # La regla no cambia nada de sus demás permisos.
    allowed = {perm for perm in PERMISSIONS if perm != MANAGE and authorize(user, perm)}
    assert allowed == {
        "employees.view",
        "employees.manage",
        "documents.view",
        "documents.manage",
        "module.rh.access",
    }

    set_user_roles(user, Role.objects.filter(name__in=["RH", "TI"]))
    again = User.objects.get(username="rh")

    assert doors(again, org.users["ana"]) == opened()


def test_row_34_it_cannot_deactivate_their_own_account_in_the_intranet(org):
    user = org.users["ti"]

    with pytest.raises(AccessDenied) as denied:
        services.set_account_active(user, user, False)

    assert denied.value.perm == MANAGE
    assert User.objects.get(pk=user.pk).is_active


def test_row_35_it_cannot_reset_their_own_password_in_the_intranet(org):
    user = org.users["ti"]
    before = User.objects.get(pk=user.pk).password

    with pytest.raises(AccessDenied) as denied:
        services.reset_account_password(user, user)

    assert denied.value.perm == MANAGE
    assert User.objects.get(pk=user.pk).password == before


@pytest.mark.parametrize("names", [[], ["TI", "RH"]], ids=["quitarse-ti", "darse-otro"])
def test_row_36_it_cannot_change_their_own_roles_in_the_intranet(org, names):
    user = org.users["ti"]
    before = list(UserRole.objects.order_by("pk").values_list("user_id", "role_id"))

    with pytest.raises(AccessDenied) as denied:
        save_window(user, user, roles=list(Role.objects.filter(name__in=names)))

    assert denied.value.perm == MANAGE
    assert list(UserRole.objects.order_by("pk").values_list("user_id", "role_id")) == before


DOCUMENTS = ("documents.view", "documents.manage")


def documents(org, who, record):
    return [can(org, who, perm, record) for perm in DOCUMENTS]


def test_row_37_boss_has_no_documents_of_their_department(org):
    assert documents(org, "boss_a", "luis") == [False, False]


def test_row_38_boss_has_no_documents_of_their_own(org):
    assert documents(org, "boss_a", "boss_a") == [False, False]


def test_row_39_rh_views_and_manages_documents_of_any_employee(org):
    assert documents(org, "rh", "ana") == [True, True]


def test_row_40_rh_views_and_manages_their_own_documents(org):
    assert documents(org, "rh", "rh") == [True, True]


def test_row_41_it_views_and_manages_documents_of_any_employee(org):
    assert documents(org, "ti", "luis") == [True, True]


def test_row_42_it_views_and_manages_their_own_documents(org):
    assert documents(org, "ti", "ti") == [True, True]


def equipment_type():
    return EquipmentType.objects.create(
        name="Equipo de prueba", responsive_name="Responsiva de prueba"
    )


def grant_to_boss(scope):
    RolePermission.objects.create(
        role=Role.objects.get(name="Jefe"),
        permission=Permission.objects.get(code="documents.manage"),
        scope=scope,
    )


@pytest.mark.parametrize(
    ("scope", "who"),
    [("department", "boss_a"), ("department", "boss_nodept"), ("own", "boss_no_employee")],
)
def test_row_43_a_narrow_scope_does_not_reach_an_equipment_type(org, scope, who):
    """Sin dueño ni departamento, solo *todos* llega: cada puerta niega sin fallar."""
    grant_to_boss(scope)
    record, user = equipment_type(), org.users[who]
    perm = "documents.manage"

    @require_perm(perm)
    def view(request):
        require(request.user, perm, record)

    request = RequestFactory().get("/")
    request.user = user
    source = (
        '{% load authz %}{% if_can "documents.manage" %}[general]{% endif_can %}'
        '{% if_can "documents.manage" record %}sí{% else %}no{% endif_can %}'
    )

    assert authorize(user, perm)  # la vista deja pasar: decide el registro
    with pytest.raises(AccessDenied) as denied:
        view(request)
    assert denied.value.resource == record
    rendered = Template(source).render(Context({"request": request, "record": record}))
    assert rendered == "[general]no"
    assert not EquipmentType.objects.filter(scope_filter(user, perm, "equipment_type")).exists()
    # Sin sesión no hay `pk` que pueda coincidir con un registro sin dueño.
    assert not authorize(AnonymousUser(), perm, record)


def test_row_44_rh_manages_equipment_types(org):
    record = equipment_type()
    assert authorize(org.users["rh"], "documents.manage", record)
    assert EquipmentType.objects.filter(
        scope_filter(org.users["rh"], "documents.manage", "equipment_type"), pk=record.pk
    ).exists()


def test_direct_manager_rule_only_grants_viewing_direct_reports(base_role_004, org):
    assert not can(org, "ana", "employees.manage", "luis")
    assert not can(org, "ana", "documents.view", "luis")
    # boss_a es jefe de boss_b, que es de Sistemas; no de quien le reporte a boss_b.
    assert can(org, "boss_a", record="boss_b")
    assert not can(org, "boss_a", record="pepe")


def test_department_scope_includes_the_own_record(base_role_004, org):
    assert can(org, "boss_a", record="boss_a")
    assert can(org, "boss_nodept", record="boss_nodept")


def test_account_without_employee_only_meets_own_and_all(base_role_004, org):
    assert not can(org, "boss_no_employee", record="no_account_a")
    assert can(org, "technical", record="no_department")


def test_account_without_roles_only_gets_what_the_grant_rules_give(org):
    assert not can(org, "roleless_boss", record="roleless_boss")
    assert not can(org, "roleless_boss")
    assert can(org, "roleless_boss", record="pepe")
    assert not any(can(org, "no_roles", perm) for perm in PERMISSIONS)


def test_console_flags_without_a_role_do_not_count(org):
    assert not any(can(org, "console_flags", perm) for perm in PERMISSIONS)


def test_no_user_or_anonymous_is_denied(org):
    assert not authorize(None, VIEW)
    assert not authorize(AnonymousUser(), VIEW)


@pytest.mark.parametrize("narrow_first", [True, False])
def test_order_of_the_roles_does_not_matter(org, narrow_first):
    permission = Permission.objects.get(code=VIEW)
    names = ["Solo propio", "Todo"] if narrow_first else ["Todo", "Solo propio"]
    user = org.users["no_roles"]
    for name in names:
        role = Role.objects.create(name=name)
        scope = "own" if name == "Solo propio" else "all"
        RolePermission.objects.create(role=role, permission=permission, scope=scope)
        UserRole.objects.create(user=user, role=role)
    assert can(org, "no_roles", record="ana")
    assert user.perms == {VIEW: "all"}


@pytest.mark.parametrize("who", ["boss_a", "technical", "no_roles"])
def test_a_user_read_from_the_database_is_loaded_once(org, django_assert_num_queries, who):
    user = User.objects.get(username=who)
    record = org.employees["luis"]
    with django_assert_num_queries(2):
        authorize(user, VIEW, record)
    with django_assert_num_queries(0):
        authorize(user, VIEW, record)
        authorize(user, "users.view")


def test_the_loaded_attributes_describe_the_person(org):
    user = org.users["boss_a"]
    authorize(user, VIEW)
    assert user.perms == {VIEW: "all"}
    assert user.employee_id == org.employees["boss_a"].pk
    assert user.department_id == org.finance.pk
    technical = org.users["technical"]
    authorize(technical, VIEW)
    assert (technical.employee_id, technical.department_id) == (None, None)


def test_a_record_of_an_undeclared_type_fails_loudly(base_role_004, org):
    """Solo con alcance propio o departamento: *todos* concede en el paso 8, sin ver el registro."""
    with pytest.raises(TypeError, match="Department"):
        authorize(org.users["luis"], VIEW, org.finance)


def test_an_unknown_scope_in_the_database_grants_nothing(base_role_004, org):
    """La BD no lo impide si alguien escribe sin pasar por `clean()`."""
    permission = Permission.objects.get(code=VIEW)
    role = Role.objects.create(name="Dañado")
    RolePermission.objects.create(role=role, permission=permission, scope="otro")
    UserRole.objects.create(user=org.users["roleless_boss"], role=role)
    assert not can(org, "roleless_boss", record="roleless_boss")
    # Junto a un rol correcto, vale el correcto.
    UserRole.objects.create(user=org.users["luis"], role=role)
    assert can(org, "luis", record="luis")
    assert not can(org, "luis", record="eva")
