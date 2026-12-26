"""Consola de TI: roles y permisos (004 T423 y T424; US7, FR-002, FR-023, FR-024)."""

import re

import pytest
from django.contrib.admin.models import LogEntry
from django.test import Client

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.authz import services
from apps.authz.models import Permission, Role, RolePermission
from apps.authz.permissions import PERMISSIONS
from apps.authz.scope_filter import scope_filter
from apps.authz.services import set_user_roles
from apps.employees.models import Employee

from .conftest import make_employee

pytestmark = pytest.mark.django_db

LIST = "/admin/authz/role/"
ADD = "/admin/authz/role/add/"
PREFIX = "role_permissions"


def change_url(role):
    return f"{LIST}{role.pk}/change/"


def delete_url(role):
    return f"{LIST}{role.pk}/delete/"


def get_role(name):
    return Role.objects.get(name=name)


def account(username, *names):
    user = User.objects.create_user(username)
    set_user_roles(user, Role.objects.filter(name__in=names))
    return user


@pytest.fixture
def ti_client(client):
    client.force_login(account("ti", "TI"))
    return client


def permission_id(code):
    return Permission.objects.get(code=code).pk


def permissions(role):
    return dict(RolePermission.objects.filter(role=role).values_list("permission__code", "scope"))


def stored():
    return [(r.pk, r.name, r.description, r.system_key, permissions(r)) for r in Role.objects.all()]


def make_role(name, grants):
    role = Role.objects.create(name=name)
    for code, scope in grants.items():
        RolePermission.objects.create(
            role=role, permission=Permission.objects.get(code=code), scope=scope
        )
    return role


def form_data(client, role=None, *, add=(), change=None, remove=(), **fields):
    """Lo que enviaría la página tal como se abre, más los cambios pedidos.

    `add` son pares `(código, alcance)` en filas nuevas; `change` y `remove` van por código.
    """
    rows = list(RolePermission.objects.filter(role=role)) if role else []
    data = {
        "name": role.name if role else "Auditor",
        "description": role.description if role else "",
        f"{PREFIX}-TOTAL_FORMS": str(len(rows) + len(add)),
        f"{PREFIX}-INITIAL_FORMS": str(len(rows)),
        f"{PREFIX}-MIN_NUM_FORMS": "0",
        f"{PREFIX}-MAX_NUM_FORMS": "1000",
    }
    if role:
        html = client.get(change_url(role)).content.decode()
        state = re.search(r'name="permissions_state" value="([^"]*)"', html)
        if state:
            data["permissions_state"] = state.group(1)
    for i, row in enumerate(rows):
        code = row.permission.code
        data[f"{PREFIX}-{i}-id"] = str(row.pk)
        data[f"{PREFIX}-{i}-role"] = str(role.pk)
        data[f"{PREFIX}-{i}-permission"] = str(row.permission_id)
        data[f"{PREFIX}-{i}-scope"] = (change or {}).get(code, row.scope)
        if code in remove:
            data[f"{PREFIX}-{i}-DELETE"] = "on"
    for i, (code, scope) in enumerate(add, start=len(rows)):
        data[f"{PREFIX}-{i}-permission"] = str(permission_id(code))
        data[f"{PREFIX}-{i}-scope"] = scope
    data.update(fields)
    return data


def row_errors(response):
    return response.context["inline_admin_formsets"][0].formset.errors


def assert_saved(response):
    assert response.status_code == 302, response.context["errors"]
    assert response.url == LIST


# --- US7.1: crear un rol y asignarlo ---


def test_new_role_is_assignable_and_its_holder_sees_everyone(
    base_role_004, ti_client, org_two_departments
):
    response = ti_client.post(
        ADD, form_data(ti_client, add=[("employees.view", "all")], description="Revisa")
    )

    assert_saved(response)
    auditor = get_role("Auditor")
    assert (auditor.description, permissions(auditor)) == ("Revisa", {"employees.view": "all"})
    mruiz = account("mruiz")
    change = ti_client.get(f"/admin/accounts/user/{mruiz.pk}/change/")
    assert auditor in change.context["adminform"].form.fields["roles"].queryset
    set_user_roles(mruiz, [auditor])
    visible = Employee.objects.filter(scope_filter(mruiz, "employees.view", "employee"))
    assert visible.count() == 2
    [event] = AuditLog.objects.filter(action="roles.create")
    assert event.data["values"]["permissions"] == {"employees.view": "all"}


@pytest.fixture
def org_two_departments():
    from apps.org.models import Department

    for name in ("Finanzas", "Sistemas"):
        make_employee(name, Department.objects.create(name=name))


def test_change_add_and_remove_permissions_in_one_save(ti_client):
    auditor = make_role("Auditor", {"employees.view": "department", "users.view": "all"})
    data = form_data(
        ti_client,
        auditor,
        change={"employees.view": "all"},
        remove=["users.view"],
        add=[("documents.view", "own")],
        name="Revisor",
    )

    assert_saved(ti_client.post(change_url(auditor), data))

    assert permissions(auditor) == {"documents.view": "own", "employees.view": "all"}
    assert get_role("Revisor").pk == auditor.pk
    [event] = AuditLog.objects.all()
    assert event.action == "roles.update"
    assert set(event.data["changes"]) == {"name", "permissions"}


def test_a_role_change_is_noticed_on_the_next_click(base_role_004, ti_client):
    auditor = make_role("Auditor", {"employees.view": "department"})
    other = Client()
    other.force_login(account("mruiz", "Auditor"))
    assert other.get("/").wsgi_request.user.perms["employees.view"] == "department"

    data = form_data(ti_client, auditor, change={"employees.view": "all"})
    assert_saved(ti_client.post(change_url(auditor), data))

    assert other.get("/").wsgi_request.user.perms["employees.view"] == "all"


# --- US7.2 y 7.3: alcance no válido y permiso repetido ---


@pytest.mark.parametrize("new", [True, False], ids=["add", "change"])
def test_invalid_scope_is_shown_next_to_the_field(ti_client, new):
    role = None if new else make_role("Auditor", {})
    url = ADD if new else change_url(role)
    data = form_data(ti_client, role, add=[("employees.manage", "department")])
    before = stored()

    response = ti_client.post(url, data)

    assert response.status_code == 200
    assert row_errors(response)[0]["scope"] == ["El permiso employees.manage solo admite: Todos."]
    assert stored() == before
    assert not AuditLog.objects.exists()


@pytest.mark.parametrize("existing", [{}, {"employees.view": "own"}], ids=["new-rows", "stored"])
def test_repeated_permission_is_shown_next_to_the_field(ti_client, existing):
    role = make_role("Auditor", existing)
    rows = [("employees.view", "all")]
    if not existing:
        rows.insert(0, ("employees.view", "own"))
    data = form_data(ti_client, role, add=rows)
    before = stored()

    response = ti_client.post(change_url(role), data)

    assert response.status_code == 200
    assert row_errors(response)[1]["permission"] == ["Cada permiso aparece una sola vez por rol."]
    assert stored() == before
    assert not AuditLog.objects.exists()


@pytest.mark.parametrize("name", ["auditor", "  AUDITOR  ", "rh"])
def test_repeated_name_is_shown_next_to_the_field(ti_client, name):
    make_role("Auditor", {})
    before = stored()

    response = ti_client.post(ADD, form_data(ti_client, name=name))

    assert response.status_code == 200
    assert response.context["adminform"].form.errors["name"] == ["Ya existe un rol con ese nombre."]
    assert stored() == before
    assert not AuditLog.objects.exists()


# --- US7.4 y 7.6: roles de sistema ---


def test_it_role_is_visible_and_read_only(ti_client):
    response = ti_client.get(change_url(get_role("TI")))

    html = response.content.decode()
    assert response.status_code == 200
    for code in PERMISSIONS:
        assert code in html
    assert 'name="name"' not in html
    assert f'name="{PREFIX}-0-scope"' not in html
    assert f'name="{PREFIX}-__prefix__-scope"' not in html
    assert 'name="_save"' not in html
    assert delete_url(get_role("TI")) not in html


def test_it_role_rejects_a_forged_post(ti_client):
    target = get_role("TI")
    data = form_data(ti_client, target, remove=["users.view"], name="Sistemas")
    before = stored()

    assert ti_client.post(change_url(target), data).status_code == 403

    assert stored() == before
    assert not AuditLog.objects.exists()
    assert not LogEntry.objects.exists()


@pytest.mark.parametrize("name", ["TI", "Empleado"])
def test_system_roles_cannot_be_deleted(ti_client, name):
    target = get_role(name)
    before = stored()

    assert ti_client.get(delete_url(target)).status_code == 403
    assert ti_client.post(delete_url(target), {"post": "yes"}).status_code == 403

    assert delete_url(target) not in ti_client.get(change_url(target)).content.decode()
    assert stored() == before


def test_empleado_only_lets_its_permissions_be_edited(ti_client):
    base = get_role("Empleado")
    description = base.description
    html = ti_client.get(change_url(base)).content.decode()
    assert 'name="name"' not in html
    assert 'name="description"' not in html
    assert f'name="{PREFIX}-0-scope"' in html

    data = form_data(ti_client, base, add=[("users.view", "all")], name="Personal")
    data["description"] = "Otra"
    assert_saved(ti_client.post(change_url(base), data))

    base.refresh_from_db()
    assert (base.name, base.description) == ("Empleado", description)
    assert permissions(base)["users.view"] == "all"


@pytest.mark.parametrize("new", [True, False], ids=["add", "change"])
def test_system_key_is_neither_shown_nor_accepted(ti_client, new):
    role = None if new else make_role("Auditor", {})
    url = ADD if new else change_url(role)
    assert "system_key" not in ti_client.get(url).content.decode()

    assert_saved(ti_client.post(url, form_data(ti_client, role, system_key=Role.IT)))

    assert get_role("Auditor").system_key is None


# --- US7.5: borrar ---


def test_deleting_a_role_in_use_shows_the_native_page(ti_client):
    auditor = make_role("Auditor", {"employees.view": "all"})
    account("mruiz", "Auditor")
    before = stored()

    for response in (
        ti_client.get(delete_url(auditor)),
        ti_client.post(delete_url(auditor), {"post": "yes"}),
    ):
        assert response.status_code == 200
        assert response.context["protected"]
        assert "mruiz · Auditor" in response.content.decode()

    assert stored() == before
    assert not AuditLog.objects.exists()


def test_deleting_an_unused_role_is_audited(ti_client):
    auditor = make_role("Auditor", {"employees.view": "all"})

    assert_saved(ti_client.post(delete_url(auditor), {"post": "yes"}))

    assert not Role.objects.filter(name="Auditor").exists()
    [event] = AuditLog.objects.all()
    assert (event.action, event.entity_id) == ("roles.delete", str(auditor.pk))


def test_there_is_no_bulk_delete(ti_client):
    auditor = make_role("Auditor", {})
    assert "delete_selected" not in ti_client.get(LIST).content.decode()

    ti_client.post(
        LIST, {"action": "delete_selected", "_selected_action": [auditor.pk], "post": "yes"}
    )

    assert Role.objects.filter(pk=auditor.pk).exists()


# --- Formulario viejo, consola, historial e idioma ---


@pytest.mark.parametrize("tamper", [False, True], ids=["changed-meanwhile", "missing-state"])
def test_stale_form_saves_nothing(ti_client, tamper):
    auditor = make_role("Auditor", {"employees.view": "department"})
    data = form_data(ti_client, auditor, change={"employees.view": "all"})
    if tamper:
        del data["permissions_state"]
    else:
        RolePermission.objects.filter(role=auditor).update(scope="own")
    before = stored()

    response = ti_client.post(change_url(auditor), data, follow=True)

    assert [str(m) for m in response.context["messages"]] == [
        "Los permisos de este rol cambiaron mientras lo editaba. No se guardó nada: "
        "revise los datos actuales y vuelva a intentarlo."
    ]
    assert stored() == before
    assert not AuditLog.objects.exists()
    assert not LogEntry.objects.exists()


def test_a_role_with_every_permission_does_not_open_the_console(ti_client):
    rows = [(code, "all") for code in PERMISSIONS]
    assert_saved(ti_client.post(ADD, form_data(ti_client, add=rows)))
    other = Client()
    mruiz = account("mruiz", "Auditor")
    other.force_login(mruiz)

    response = other.get(LIST)

    assert response.status_code == 302
    assert response.url.startswith("/admin/login/")


def test_console_history_keeps_one_entry_per_edit(ti_client):
    assert_saved(ti_client.post(ADD, form_data(ti_client, add=[("employees.view", "own")])))
    auditor = get_role("Auditor")
    for change, remove in [({"employees.view": "all"}, []), ({}, ["employees.view"])]:
        data = form_data(ti_client, auditor, change=change, remove=remove)
        assert_saved(ti_client.post(change_url(auditor), data))

    entries = LogEntry.objects.filter(object_id=str(auditor.pk)).order_by("action_time", "pk")
    assert len(entries) == 3
    created, changed, removed = (entry.get_change_message() for entry in entries)
    assert "employees.view (Propio)" in created
    assert "Alcance" in changed and "employees.view (Todos)" in changed
    assert "Eliminado" in removed and "employees.view" in removed


def test_console_shows_spanish_names(ti_client):
    index = ti_client.get("/admin/").content.decode()
    assert "Roles y permisos" in index
    assert ">Roles</a>" in index
    assert "Agregar rol" in ti_client.get(ADD).content.decode()
    html = ti_client.get(change_url(get_role("Jefe"))).content.decode()
    assert "Permisos del rol" in html


# --- T424: permisos de solo consulta (FR-024) ---

PERMISSION_LIST = "/admin/authz/permission/"


def catalog():
    return list(Permission.objects.values_list("pk", "code", "description"))


def test_the_seven_permissions_are_listed_with_their_description(ti_client):
    response = ti_client.get(PERMISSION_LIST)

    html = response.content.decode()
    assert response.status_code == 200
    assert response.context["cl"].result_count == len(PERMISSIONS) == 7
    for code, perm in PERMISSIONS.items():
        assert code in html
        assert perm.description in html
    assert 'name="_selected_action"' not in html
    assert f"{PERMISSION_LIST}add/" not in html


def test_console_shows_the_permissions_in_spanish(ti_client):
    assert ">Permisos</a>" in ti_client.get("/admin/").content.decode()
    target = Permission.objects.get(code="users.view")
    response = ti_client.get(f"{PERMISSION_LIST}{target.pk}/change/")

    html = response.content.decode()
    assert response.status_code == 200
    assert PERMISSIONS["users.view"].description in html
    assert 'name="code"' not in html
    assert 'name="_save"' not in html


@pytest.mark.parametrize(
    ("path", "data"),
    [
        ("add/", {"code": "tickets.view", "description": "Ver tickets"}),
        ("{pk}/change/", {"code": "users.view", "description": "Otra"}),
        ("{pk}/delete/", {"post": "yes"}),
    ],
    ids=["add", "change", "delete"],
)
def test_permissions_cannot_be_written(ti_client, path, data):
    url = PERMISSION_LIST + path.format(pk=permission_id("users.view"))
    before = catalog()

    if "change" not in path:
        assert ti_client.get(url).status_code == 403
    assert ti_client.post(url, data).status_code == 403

    assert catalog() == before
    assert not LogEntry.objects.exists()


def test_permissions_have_no_bulk_actions(ti_client):
    before = catalog()

    ti_client.post(
        PERMISSION_LIST,
        {
            "action": "delete_selected",
            "_selected_action": [permission_id("users.view")],
            "post": "yes",
        },
    )

    assert catalog() == before


def test_a_new_row_left_blank_is_ignored(ti_client):
    auditor = make_role("Auditor", {"employees.view": "own"})
    data = form_data(ti_client, auditor, change={"employees.view": "all"})
    data[f"{PREFIX}-TOTAL_FORMS"] = "2"
    data |= {f"{PREFIX}-1-id": "", f"{PREFIX}-1-permission": "", f"{PREFIX}-1-scope": ""}
    assert_saved(ti_client.post(change_url(auditor), data))
    assert permissions(auditor) == {"employees.view": "all"}


def test_a_permission_can_be_removed_and_added_again_in_one_save(ti_client):
    auditor = make_role("Auditor", {"employees.view": "own"})
    data = form_data(ti_client, auditor, remove=["employees.view"], add=[("employees.view", "all")])
    assert_saved(ti_client.post(change_url(auditor), data))
    assert permissions(auditor) == {"employees.view": "all"}


def test_a_role_assigned_while_it_is_being_deleted_shows_a_notice(ti_client, monkeypatch):
    """Django ya comprobó que nadie lo tenía; el servicio lo vuelve a mirar y avisa."""
    auditor = make_role("Auditor", {"employees.view": "own"})
    original = services.delete_role

    def late(actor, role):
        set_user_roles(User.objects.create_user("mruiz"), [auditor])
        original(actor, role)

    monkeypatch.setattr(services, "delete_role", late)
    response = ti_client.post(delete_url(auditor), {"post": "yes"}, follow=True)
    assert response.status_code == 200
    assert "está en uso" in response.content.decode()
    assert Role.objects.filter(pk=auditor.pk).exists()


def test_a_replaced_permission_is_not_reported_as_repeated_because_of_another_error(ti_client):
    auditor = make_role("Auditor", {"employees.view": "own"})
    data = form_data(
        ti_client,
        auditor,
        remove=["employees.view"],
        add=[("employees.view", "all"), ("employees.manage", "own")],
    )
    html = ti_client.post(change_url(auditor), data).content.decode()
    assert "El permiso employees.manage solo admite: Todos." in html
    assert "Cada permiso aparece una sola vez por rol." not in html
    assert permissions(auditor) == {"employees.view": "own"}
