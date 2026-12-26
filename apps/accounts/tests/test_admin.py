import re

import pytest
from django.contrib.auth import get_user_model

pytestmark = pytest.mark.django_db


@pytest.fixture
def ti_client(client):
    user = get_user_model().objects.create_superuser("ti", "clave-Segura-123")
    client.force_login(user)
    return client


def test_admin_lists_accounts_by_username(ti_client):
    response = ti_client.get("/admin/accounts/user/")
    user = User.objects.get()
    assert response.status_code == 200
    assert f'<a href="{change_url(user)}">ti</a>' in response.content.decode()


def test_admin_add_form_has_username_and_no_email(ti_client):
    response = ti_client.get("/admin/accounts/user/add/")
    html = response.content.decode()
    assert response.status_code == 200
    assert 'name="username"' in html
    assert 'name="email"' not in html
    assert 'name="password1"' not in html
    assert 'name="password2"' not in html


def test_admin_change_form_has_username_and_no_email(ti_client):
    user = get_user_model().objects.get()
    html = ti_client.get(f"/admin/accounts/user/{user.pk}/change/").content.decode()
    assert 'name="username"' in html
    assert 'name="email"' not in html


@pytest.mark.parametrize("path", ["/admin/", "/admin/accounts/user/", "/admin/org/branch/"])
def test_view_site_link_leads_to_the_users_screen(ti_client, path):
    """006 FR-034: "Ver sitio" lleva a "Usuarios en sistema" desde cualquier pantalla."""
    html = ti_client.get(path).content.decode()
    assert re.findall(r'<a href="([^"]*)">Ver sitio</a>', html) == ["/usuarios/"]
    assert ti_client.get("/usuarios/").status_code == 200


# --- T208: alta sin contraseña (FR-015–FR-017, FR-020) ---

ADD_URL = "/admin/accounts/user/add/"
User = get_user_model()


def _add(client, **data):
    payload = {"username": "nueva", "first_name": "", "last_name": ""}
    payload.update(data)
    return client.post(ADD_URL, payload, follow=True)


def _shown_password(response):
    messages = [str(m) for m in response.context["messages"]]
    found = [m for m in messages if "contraseña" in m.lower()]
    assert len(found) == 1
    return found[0], re.search(r"(?<![A-Za-z0-9])([A-Za-z0-9]{12})(?![A-Za-z0-9])", found[0]).group(
        1
    )


def test_add_form_asks_only_username_and_names(ti_client):
    html = ti_client.get(ADD_URL).content.decode()
    for name in ("username", "first_name", "last_name"):
        assert f'name="{name}"' in html
    assert "password" not in html.lower().split("<form", 1)[1].split("</form>", 1)[0].replace(
        "csrfmiddlewaretoken", ""
    )


def test_add_creates_account_with_generated_password_shown_once(ti_client):
    response = _add(ti_client, first_name="Ana", last_name="Pérez")
    user = User.objects.get(username="nueva")
    message, password = _shown_password(response)
    assert user.check_password(password)
    assert user.password != password and password not in user.password
    # una sola vez: al recargar el listado ya no aparece
    again = ti_client.get("/admin/accounts/user/")
    assert password not in again.content.decode()


def test_add_account_is_not_staff_and_cannot_enter_console(ti_client, client):
    response = _add(ti_client)
    _, password = _shown_password(response)
    user = User.objects.get(username="nueva")
    assert not user.is_staff and not user.is_superuser
    client.logout()
    assert client.login(username="nueva", password=password)
    assert client.get("/admin/").status_code == 302


def test_add_rejects_duplicate_username_ignoring_case(ti_client):
    response = _add(ti_client, username="TI")
    assert response.status_code == 200
    assert "ya existe" in response.content.decode().lower()
    assert User.objects.count() == 1


def test_password_is_not_in_log_entry(ti_client):
    from django.contrib.admin.models import LogEntry

    response = _add(ti_client)
    _, password = _shown_password(response)
    for entry in LogEntry.objects.all():
        assert password not in entry.change_message
        assert password not in entry.object_repr


# --- T311: usuario vinculado a su empleado (003 US4, US6-4, US7-4, US7-5; criterio visual 7) ---

import datetime  # noqa: E402

from django.contrib.auth import SESSION_KEY  # noqa: E402
from django.contrib.auth.models import Group, Permission  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402

from apps.audit.models import AuditLog  # noqa: E402
from apps.authz.authorize import authorize  # noqa: E402
from apps.authz.models import Role, RolePermission  # noqa: E402
from apps.authz.services import set_user_roles  # noqa: E402
from apps.employees.models import Employee  # noqa: E402
from apps.org.models import Department  # noqa: E402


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
def ana():
    return make_employee("E-0001", "Ana", "López", "ana.lopez@lopezcastro.com")


@pytest.fixture
def luis():
    return make_employee("E-0002", "Luis", "Pérez", "luis.perez@lopezcastro.com")


@pytest.fixture
def alopez(ana):
    user = User.objects.create_user("alopez", "clave-Segura-123")
    ana.user = user
    ana.save()
    return user


def change_url(user):
    return f"/admin/accounts/user/{user.pk}/change/"


def shown_state(client, user):
    """Valor del campo oculto que la página de edición dibuja con lo que mostró."""
    html = client.get(change_url(user)).content.decode()
    return re.search(r'<input type="hidden" name="access_state" value="([^"]*)"', html).group(1)


def change_data(client, user, **extra):
    data = {
        "access_state": shown_state(client, user),
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "is_active": "on",
        "employee": getattr(getattr(user, "employee", None), "pk", "") or "",
        "last_login_0": "",
        "last_login_1": "",
        "date_joined_0": user.date_joined.strftime("%Y-%m-%d"),
        "date_joined_1": user.date_joined.strftime("%H:%M:%S"),
    }
    data.update(extra)
    return data


def employee_options(html):
    select = html.split('name="employee"', 1)[1].split("</select>", 1)[0]
    return re.findall(r'<option value="(\d+)"', select)


def can_enter(_client, identifier, password="clave-Segura-123"):
    """Intenta entrar con un cliente nuevo, sin tocar la sesión de TI."""
    visitor = Client()
    visitor.post("/cuenta/login/", {"username": identifier, "password": password})
    return SESSION_KEY in visitor.session


def test_add_and_change_forms_show_username_and_employee_without_email(ti_client, alopez):
    for url in (ADD_URL, change_url(alopez)):
        html = ti_client.get(url).content.decode()
        assert "Nombre de usuario" in html
        assert "Empleado" in html
        assert 'name="employee"' in html
        assert 'name="email"' not in html
        assert 'name="legacy_email"' not in html


def test_add_offers_only_employees_without_user(ti_client, ana, luis, alopez):
    """US4-3: se ofrece Luis y no Ana; el texto lleva apellidos y número."""
    html = ti_client.get(ADD_URL).content.decode()

    assert employee_options(html) == [str(luis.pk)]
    assert "Pérez, Luis (E-0002)" in html


def test_change_offers_the_current_employee_too(ti_client, ana, luis, alopez):
    html = ti_client.get(change_url(alopez)).content.decode()

    assert employee_options(html) == [str(ana.pk), str(luis.pk)]
    assert f'<option value="{ana.pk}" selected>' in html


def test_add_with_employee_links_it_and_enters_with_username_or_email(ti_client, client, ana):
    """US4-2 y US7-4."""
    response = _add(ti_client, username="ALopez", employee=ana.pk)
    _, password = _shown_password(response)

    user = User.objects.get(username="alopez")
    ana.refresh_from_db()
    assert ana.user == user
    [event] = AuditLog.objects.filter(action="users.create")
    assert event.data["values"]["employee"] == {"id": ana.pk, "label": str(ana)}
    assert event.data["values"]["roles"] == ["Empleado"]
    assert password not in str(event.data)
    for typed in ("alopez", "ALopez", "ana.lopez@lopezcastro.com", " Ana.Lopez@LopezCastro.com "):
        assert can_enter(client, typed, password), typed


def test_add_gives_the_base_role_without_choosing_it(ti_client):
    """US3-1: `lperez` nace con Empleado sin que TI lo elija."""
    _add(ti_client, username="lperez")

    user = User.objects.get(username="lperez")
    assert list(user.user_roles.values_list("role__name", flat=True)) == ["Empleado"]


def test_add_creates_nothing_if_the_base_role_cannot_be_assigned(ti_client, ana):
    """US3-7."""
    Role.objects.filter(system_key=Role.BASE).update(system_key=None)

    with pytest.raises(Role.DoesNotExist):
        _add(ti_client, username="lperez", employee=ana.pk)

    ana.refresh_from_db()
    assert not User.objects.filter(username="lperez").exists()
    assert ana.user is None
    assert not AuditLog.objects.exists()


def test_add_without_employee_is_still_valid(ti_client):
    _add(ti_client, username="soporte")

    user = User.objects.get(username="soporte")
    assert user.login_email is None
    assert AuditLog.objects.filter(action="users.create").count() == 1


@pytest.mark.parametrize("bad", ["ana@lopez", "ana lopez", "andrés"])
def test_add_rejects_username_with_at_spaces_or_accents(ti_client, bad):
    response = _add(ti_client, username=bad)

    assert response.status_code == 200
    assert "Use solo letras sin acentos" in response.content.decode()
    assert User.objects.count() == 1
    assert not AuditLog.objects.filter(action="users.create").exists()


@pytest.mark.parametrize("typed", ["ALopez", " alopez "])
def test_add_rejects_repeated_username_next_to_the_field(ti_client, alopez, typed):
    """US4-8."""
    response = _add(ti_client, username=typed)

    assert response.status_code == 200
    errors = response.context["adminform"].form.errors
    assert errors["username"] == ["Ya existe un usuario con ese nombre de usuario."]
    assert User.objects.count() == 2
    assert not AuditLog.objects.filter(action="users.create").exists()


def test_change_removes_the_employee(ti_client, client, ana, alopez):
    """US4-6."""
    ti_client.post(change_url(alopez), change_data(ti_client, alopez, employee=""))

    ana.refresh_from_db()
    assert ana.user is None
    assert can_enter(client, "alopez")
    assert not can_enter(client, "ana.lopez@lopezcastro.com")
    [event] = AuditLog.objects.filter(action="users.update")
    assert event.data == {
        "changes": {"employee": {"old": {"id": ana.pk, "label": str(ana)}, "new": None}}
    }
    assert str(ana.pk) in employee_options(ti_client.get(ADD_URL).content.decode())


def test_change_moves_the_employee(ti_client, client, ana, luis, alopez):
    """US4-7."""
    ti_client.post(change_url(alopez), change_data(ti_client, alopez, employee=luis.pk))

    luis.refresh_from_db()
    assert luis.user == alopez
    assert can_enter(client, "luis.perez@lopezcastro.com")
    assert not can_enter(client, "ana.lopez@lopezcastro.com")
    [event] = AuditLog.objects.filter(action="users.update")
    assert event.data["changes"]["employee"]["old"]["id"] == ana.pk
    assert event.data["changes"]["employee"]["new"]["id"] == luis.pk


def test_change_renames_the_user(ti_client, client, alopez):
    """US4-9."""
    ti_client.post(change_url(alopez), change_data(ti_client, alopez, username="ana.lopez"))

    assert can_enter(client, "ana.lopez")
    assert not can_enter(client, "alopez")
    [event] = AuditLog.objects.filter(action="users.update")
    assert event.data == {"changes": {"username": {"old": "alopez", "new": "ana.lopez"}}}


def test_change_without_changes_logs_nothing(ti_client, alopez):
    """US7-3."""
    response = ti_client.post(change_url(alopez), change_data(ti_client, alopez))

    assert response.status_code == 302
    assert not AuditLog.objects.filter(action="users.update").exists()


def test_linking_a_migrated_account_lets_it_enter_with_the_employee_email(ti_client, client, ana):
    """US6-4."""
    migrated = User.objects.create_user("ana", "clave-Segura-123", legacy_email="ana@vieja.com")

    ti_client.post(change_url(migrated), change_data(ti_client, migrated, employee=ana.pk))

    assert can_enter(client, "ana.lopez@lopezcastro.com")
    assert not can_enter(client, "ana@vieja.com")


def test_change_shows_legacy_email_read_only(ti_client):
    migrated = User.objects.create_user("ana", legacy_email="ana@vieja.com")

    html = ti_client.get(change_url(migrated)).content.decode()

    assert "ana@vieja.com" in html
    assert 'name="legacy_email"' not in html


def test_list_shows_name_employee_login_email_roles_and_active(ti_client, ana, alopez):
    html = ti_client.get("/admin/accounts/user/").content.decode()

    columns = ("username", "full_name", "employee_label", "login_email", "role_names", "is_active")
    for column in columns:
        assert f'class="sortable column-{column}' in html or f'class="column-{column}' in html
    assert "column-is_ti" not in html
    for header in ("Nombre de usuario", "Empleado", "Correo de acceso", "Roles"):
        assert header in html
    assert "López, Ana (E-0001)" in html
    assert "ana.lopez@lopezcastro.com" in html


@pytest.mark.parametrize("query", ["alopez", "Ana", "ana.lopez@lopezcastro.com", "vieja.com"])
def test_list_search_by_username_names_employee_email_and_legacy_email(ti_client, alopez, query):
    alopez.first_name = "Ana"
    alopez.legacy_email = "alopez@vieja.com"
    alopez.save()

    response = ti_client.get("/admin/accounts/user/", {"q": query})

    assert list(response.context["cl"].result_list) == [alopez]


def test_if_logging_fails_the_console_change_saves_nothing(
    ti_client, ana, luis, alopez, monkeypatch
):
    """FR-032 por la consola: sin auditoría no cambian ni el usuario ni el vínculo."""
    from django.contrib.admin.models import LogEntry

    from apps.accounts import services

    def boom(*args, **kwargs):
        raise RuntimeError("auditoría caída")

    monkeypatch.setattr(services, "log_event", boom)
    ti_client.raise_request_exception = False

    response = ti_client.post(
        change_url(alopez), change_data(ti_client, alopez, username="otro", employee=luis.pk)
    )

    assert response.status_code == 500
    ana.refresh_from_db()
    luis.refresh_from_db()
    assert User.objects.filter(username="alopez").exists()
    assert ana.user_id == alopez.pk and luis.user is None
    assert not LogEntry.objects.exists()


@pytest.mark.parametrize("operation", ["create_user", "update_user"])
def test_employee_taken_while_the_form_was_open_shows_a_message(
    ti_client, luis, monkeypatch, operation
):
    """FR-016: si otro TI vincula al empleado antes de guardar, se avisa y no se guarda nada."""
    from apps.accounts import services

    other = User.objects.create_user("lperez")
    editing = User.objects.create_user("soporte", "clave-Segura-123")
    save = getattr(services, operation)

    def save_late(actor, user, employee, *args, **kwargs):
        Employee.objects.filter(pk=employee.pk).update(user=other)
        return save(actor, user, employee, *args, **kwargs)

    monkeypatch.setattr(services, operation, save_late)
    if operation == "create_user":
        response = _add(ti_client, username="nueva", employee=luis.pk)
        url = ADD_URL
    else:
        url = change_url(editing)
        data = change_data(ti_client, editing, username="otro", employee=luis.pk)
        response = ti_client.post(url, data, follow=True)

    assert response.redirect_chain == [(url, 302)]
    assert [str(m) for m in response.context["messages"]] == ["Ese empleado ya tiene usuario."]
    assert set(User.objects.values_list("username", flat=True)) == {"ti", "lperez", "soporte"}
    assert not AuditLog.objects.exists()


def test_console_names_the_account_in_spanish(ti_client):
    """La consola dice "usuario", no "user"."""
    assert "Agregar usuario" in ti_client.get(ADD_URL).content.decode()
    listing = ti_client.get("/admin/accounts/user/").content.decode()
    assert "Seleccione usuario a modificar" in listing
    assert ">Usuarios</a>" in ti_client.get("/admin/").content.decode()


# --- T415: roles en la edición del usuario (004 US4; FR-005, FR-017, FR-020-FR-022, FR-030,
# FR-034; fila 13 de docs/PERMISOS.md §12) ---


def role(name):
    return Role.objects.get(name=name)


def role_names(user):
    return sorted(user.user_roles.values_list("role__name", flat=True))


def account_state(user):
    stored = User.objects.get(pk=user.pk)
    flags = (stored.is_active, stored.is_staff, stored.is_superuser)
    linked = Employee.objects.filter(user_id=user.pk).values_list("pk", flat=True).first()
    return (stored.username, *flags, role_names(stored), linked)


def update_events():
    return list(AuditLog.objects.filter(action="users.update").order_by("pk"))


def role_boxes(html):
    """Casillas de roles de la página: `{id del rol: etiqueta <input>}`."""
    inputs = re.findall(r'<input type="checkbox" name="roles"[^>]*>', html)
    return {int(re.search(r'value="(\d+)"', tag).group(1)): tag for tag in inputs}


def make_account(username, *roles):
    user = User.objects.create_user(username, "clave-Segura-123")
    set_user_roles(user, [role(name) for name in roles])
    return user


def session_of(user):
    visitor = Client()
    visitor.force_login(user)
    return visitor


@pytest.fixture
def ti(ti_client):
    return User.objects.get(username="ti")


@pytest.fixture
def mruiz():
    return make_account("mruiz")


def may_view(user, employee):
    return authorize(User.objects.get(pk=user.pk), "employees.view", employee)


@pytest.fixture
def colleague(mruiz):
    """Otro empleado del departamento de `mruiz`, que no le reporta: solo lo ve como Jefe."""
    department = Department.objects.create(name="Finanzas")
    own = make_employee("E-0010", "María", "Ruiz", "mruiz@lopezcastro.com")
    other = make_employee("E-0011", "Pedro", "Soto", "pedro.soto@lopezcastro.com")
    Employee.objects.filter(pk__in=[own.pk, other.pk]).update(department=department)
    Employee.objects.filter(pk=own.pk).update(user=mruiz)
    # El rol inicial ya ve a todos (005, FR-028): vuelve a "propio" para que Jefe aporte algo.
    RolePermission.objects.filter(
        role__system_key=Role.BASE, permission__code="employees.view"
    ).update(scope="own")
    return Employee.objects.get(pk=other.pk)


def test_assigning_a_role_applies_from_the_next_click(ti_client, mruiz, colleague):
    """US4-1 (la columna de roles del listado es de T417)."""
    assert not may_view(mruiz, colleague)
    own = mruiz.employee.pk

    response = ti_client.post(
        change_url(mruiz), change_data(ti_client, mruiz, roles=[role("Jefe").pk], employee=own)
    )

    assert response.status_code == 302
    assert role_names(mruiz) == ["Empleado", "Jefe"]
    assert may_view(mruiz, colleague)
    [event] = update_events()
    assert event.data == {"changes": {"roles": {"old": ["Empleado"], "new": ["Empleado", "Jefe"]}}}
    boxes = role_boxes(ti_client.get(change_url(mruiz)).content.decode())
    assert "checked" in boxes[role("Jefe").pk]
    assert "checked" not in boxes[role("RH").pk]


def test_repeating_a_role_assigns_it_once(ti_client, mruiz):
    """US4-2."""
    set_user_roles(mruiz, [role("Jefe")])
    jefe = role("Jefe").pk

    response = ti_client.post(change_url(mruiz), change_data(ti_client, mruiz, roles=[jefe, jefe]))

    assert response.status_code == 302
    assert role_names(mruiz) == ["Empleado", "Jefe"]
    assert update_events() == []


def test_base_role_is_not_offered_and_the_help_text_says_why(ti_client, mruiz):
    html = ti_client.get(change_url(mruiz)).content.decode()

    offered = set(role_boxes(html))
    assert offered == {role("Jefe").pk, role("RH").pk, role("TI").pk}
    assert "El rol Empleado lo tienen todas las cuentas y no se puede quitar" in html


def test_posting_no_roles_keeps_the_base_role(ti_client, mruiz):
    set_user_roles(mruiz, [role("RH")])

    response = ti_client.post(change_url(mruiz), change_data(ti_client, mruiz))

    assert response.status_code == 302
    assert role_names(mruiz) == ["Empleado"]


def test_posting_the_base_role_id_is_rejected_and_removes_nothing(ti_client, mruiz):
    set_user_roles(mruiz, [role("RH")])
    before = account_state(mruiz)

    response = ti_client.post(
        change_url(mruiz), change_data(ti_client, mruiz, roles=[role("Empleado").pk])
    )

    assert response.status_code == 200
    assert "roles" in response.context["adminform"].form.errors
    assert account_state(mruiz) == before
    assert not AuditLog.objects.exists()


def test_own_account_shows_roles_and_state_disabled(ti_client, ti):
    """US4-3."""
    html = ti_client.get(change_url(ti)).content.decode()

    boxes = role_boxes(html)
    assert set(boxes) == {role("Jefe").pk, role("RH").pk, role("TI").pk}
    assert all("disabled" in tag for tag in boxes.values())
    assert "checked" in boxes[role("TI").pk]
    active = re.search(r'<input type="checkbox" name="is_active"[^>]*>', html).group(0)
    assert "disabled" in active and "checked" in active


def test_another_account_has_roles_and_state_enabled(ti_client, ti, mruiz):
    ti_client.get(change_url(ti))  # deshabilitar en la cuenta propia no afecta a las demás
    html = ti_client.get(change_url(mruiz)).content.decode()

    assert not any("disabled" in tag for tag in role_boxes(html).values())
    active = re.search(r'<input type="checkbox" name="is_active"[^>]*>', html).group(0)
    assert "disabled" not in active


@pytest.mark.parametrize("roles", [[], ["RH"], ["TI", "Jefe"]], ids=["quitar", "cambiar", "sumar"])
def test_row_13_own_roles_do_not_change_with_a_forged_post(ti_client, ti, roles):
    """US4-4 y fila 13 de §12 (B2)."""
    before = account_state(ti)

    response = ti_client.post(
        change_url(ti), change_data(ti_client, ti, roles=[role(name).pk for name in roles])
    )

    assert response.status_code == 302
    assert account_state(ti) == before
    assert not AuditLog.objects.exists()
    assert ti_client.get("/admin/").status_code == 200


def test_own_account_cannot_be_deactivated_with_a_forged_post(ti_client, ti):
    """US4-9."""
    data = change_data(ti_client, ti)
    del data["is_active"]

    response = ti_client.post(change_url(ti), data)

    assert response.status_code == 302
    assert account_state(ti)[1] is True
    assert not AuditLog.objects.exists()


def test_other_fields_of_the_own_account_can_be_saved(ti_client, ti):
    response = ti_client.post(
        change_url(ti), change_data(ti_client, ti, username="teresa", first_name="Teresa")
    )

    assert response.status_code == 302
    ti.refresh_from_db()
    assert (ti.username, ti.first_name) == ("teresa", "Teresa")
    assert role_names(ti) == ["Empleado", "TI"]
    [event] = update_events()
    assert event.data == {
        "changes": {
            "username": {"old": "ti", "new": "teresa"},
            "first_name": {"old": "", "new": "Teresa"},
        }
    }


@pytest.mark.parametrize("own", [True, False], ids=["propia", "ajena"])
def test_change_form_has_no_flags_groups_or_loose_permissions(ti_client, ti, mruiz, own):
    """US4-5 y FR-005."""
    html = ti_client.get(change_url(ti if own else mruiz)).content.decode()

    for name in ("is_staff", "is_superuser", "groups", "user_permissions"):
        assert f'name="{name}"' not in html


def test_forged_flags_groups_and_permissions_change_nothing(ti_client, mruiz):
    group = Group.objects.create(name="Admins")
    permission = Permission.objects.get(codename="view_user")
    before = account_state(mruiz)

    response = ti_client.post(
        change_url(mruiz),
        change_data(
            ti_client,
            mruiz,
            is_staff="on",
            is_superuser="on",
            groups=[group.pk],
            user_permissions=[permission.pk],
        ),
    )

    assert response.status_code == 302
    assert account_state(mruiz) == before
    assert not mruiz.groups.exists() and not mruiz.user_permissions.exists()
    assert not AuditLog.objects.exists()


def test_it_role_opens_the_console_and_removing_it_closes_it(ti_client, mruiz):
    """US4-7 y US4-8, sobre la sesión ya abierta de `mruiz`."""
    visitor = session_of(mruiz)
    assert visitor.get("/admin/").status_code == 302

    ti_client.post(change_url(mruiz), change_data(ti_client, mruiz, roles=[role("TI").pk]))

    for url in ("/admin/", "/admin/accounts/user/", ADD_URL, "/admin/audit/auditlog/"):
        assert visitor.get(url).status_code == 200, url

    ti_client.post(change_url(mruiz), change_data(ti_client, mruiz))

    response = visitor.get("/admin/")
    assert response.status_code == 302 and "/admin/login/" in response["Location"]
    assert visitor.get("/").status_code == 200


def test_several_changes_log_one_event_with_only_what_changed(ti_client, mruiz, luis):
    data = change_data(ti_client, mruiz, username="maria", employee=luis.pk, roles=[role("RH").pk])
    del data["is_active"]

    ti_client.post(change_url(mruiz), data)

    [event] = AuditLog.objects.all()
    assert event.action == "users.update"
    assert event.data == {
        "changes": {
            "username": {"old": "mruiz", "new": "maria"},
            "employee": {"old": None, "new": {"id": luis.pk, "label": str(luis)}},
            "roles": {"old": ["Empleado"], "new": ["Empleado", "RH"]},
            "is_active": {"old": True, "new": False},
        }
    }


def test_reactivated_account_recovers_what_its_roles_gave(ti_client, mruiz, colleague):
    set_user_roles(mruiz, [role("Jefe"), role("TI")])
    mruiz.refresh_from_db()
    jefe_ti = [role("Jefe").pk, role("TI").pk]
    visitor = session_of(mruiz)
    own = mruiz.employee.pk
    off = change_data(ti_client, mruiz, roles=jefe_ti, employee=own)
    del off["is_active"]

    ti_client.post(change_url(mruiz), off)

    assert role_names(mruiz) == ["Empleado", "Jefe", "TI"]
    assert not may_view(mruiz, colleague)
    assert visitor.get("/admin/").status_code == 302

    ti_client.post(change_url(mruiz), change_data(ti_client, mruiz, roles=jefe_ti, employee=own))

    assert may_view(mruiz, colleague)
    assert session_of(User.objects.get(pk=mruiz.pk)).get("/admin/").status_code == 200
    assert [event.data["changes"] for event in update_events()] == [
        {"is_active": {"old": True, "new": False}},
        {"is_active": {"old": False, "new": True}},
    ]


def test_if_logging_fails_roles_flags_and_state_stay(ti_client, mruiz, luis, monkeypatch):
    from django.contrib.admin.models import LogEntry

    from apps.accounts import services

    def boom(*args, **kwargs):
        raise RuntimeError("auditoría caída")

    monkeypatch.setattr(services, "log_event", boom)
    ti_client.raise_request_exception = False
    before = account_state(mruiz)
    data = change_data(ti_client, mruiz, username="otro", employee=luis.pk, roles=[role("TI").pk])
    del data["is_active"]

    response = ti_client.post(change_url(mruiz), data)

    assert response.status_code == 500
    assert account_state(mruiz) == before
    assert not LogEntry.objects.exists()


def test_console_history_keeps_one_entry_per_edit(ti_client, mruiz):
    from django.contrib.admin.models import LogEntry

    ti_client.post(change_url(mruiz), change_data(ti_client, mruiz, roles=[role("Jefe").pk]))
    data = change_data(ti_client, mruiz, roles=[role("Jefe").pk])
    del data["is_active"]
    ti_client.post(change_url(mruiz), data)

    first, second = LogEntry.objects.filter(object_id=str(mruiz.pk)).order_by("action_time", "pk")
    assert "Roles" in first.get_change_message()
    assert "Roles" not in second.get_change_message()
    assert "Active" in second.get_change_message()  # el historial guarda la etiqueta sin traducir


# --- T417: listado por roles, sin borrar cuentas y sin grupos (004 US4-1, US4-6, US4-10;
# FR-005, FR-020, FR-032, FR-034) ---

LIST_URL = "/admin/accounts/user/"


def role_cells(html):
    """`{usuario: texto de su celda "Roles"}` del listado."""
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    cells = {}
    for row in rows:
        name = re.search(r'class="field-username"><a [^>]*>([^<]+)</a>', row)
        roles = re.search(r'class="field-role_names[^"]*">([^<]*)<', row)
        if name and roles:
            cells[name.group(1)] = roles.group(1)
    return cells


def test_list_shows_the_roles_of_each_account(ti_client, mruiz):
    """US4-1: los nombres, ordenados como en la auditoría; sin roles, una raya."""
    set_user_roles(mruiz, [role("RH"), role("Jefe")])
    User.objects.create_user("sinrol")

    cells = role_cells(ti_client.get(LIST_URL).content.decode())

    assert cells == {"mruiz": "Empleado, Jefe, RH", "sinrol": "—", "ti": "Empleado, TI"}


def test_list_queries_do_not_grow_with_the_number_of_accounts(ti_client):
    def count():
        with CaptureQueriesContext(connection) as captured:
            assert ti_client.get(LIST_URL).status_code == 200
        return len(captured)

    make_account("uno", "Jefe")
    few = count()
    for number in range(8):
        make_account(f"cuenta{number}", "Jefe", "RH")

    assert count() == few


def test_list_filters_by_role(ti_client):
    """US4-6."""
    rosa = make_account("rosa", "RH", "Jefe")
    make_account("jorge", "Jefe")
    html = ti_client.get(LIST_URL).content.decode()
    link = f"?user_roles__role__id__exact={role('RH').pk}"
    assert link in html

    response = ti_client.get(LIST_URL + link)

    assert list(response.context["cl"].result_list) == [rosa]


def test_list_keeps_only_the_role_and_state_filters(ti_client):
    cl = ti_client.get(LIST_URL).context["cl"]

    assert [spec.title for spec in cl.filter_specs] == ["rol", "activo"]


def test_accounts_cannot_be_deleted_one_by_one(ti_client, alopez, ana):
    """US4-10 y FR-034."""
    delete_url = f"{LIST_URL}{alopez.pk}/delete/"

    assert delete_url not in ti_client.get(change_url(alopez)).content.decode()
    assert ti_client.get(delete_url).status_code == 403
    assert ti_client.post(delete_url, {"post": "yes"}).status_code == 403
    ana.refresh_from_db()
    assert ana.user == alopez


def test_accounts_cannot_be_deleted_in_bulk(ti_client, alopez):
    before = account_state(alopez)
    assert "delete_selected" not in ti_client.get(LIST_URL).content.decode()

    ti_client.post(
        LIST_URL,
        {"action": "delete_selected", "_selected_action": [alopez.pk], "post": "yes"},
    )

    assert account_state(alopez) == before


def test_groups_are_not_in_the_console(ti_client):
    """FR-005."""
    group = Group.objects.create(name="Admins")
    html = ti_client.get("/admin/").content.decode()

    assert "/admin/auth/" not in html
    assert "Grupos" not in html
    for url in ("", "add/", f"{group.pk}/change/"):
        assert ti_client.get(f"/admin/auth/group/{url}").status_code == 404, url


# --- T418: formulario de edición viejo (004 FR-030, FR-034) ---

STALE = (
    "Los roles o el estado de esta cuenta cambiaron mientras la editaba. No se guardó nada: "
    "revise los datos actuales y vuelva a intentarlo."
)


def messages_of(response):
    return [str(message) for message in response.context["messages"]]


def remove_role(user):
    set_user_roles(user, [])


def add_role(user):
    set_user_roles(user, [role("RH"), role("Jefe")])


def switch_off(user):
    User.objects.filter(pk=user.pk).update(is_active=False)


@pytest.mark.parametrize("meanwhile", [remove_role, add_role, switch_off])
def test_stale_form_saves_nothing_and_says_why(ti_client, mruiz, meanwhile):
    from django.contrib.admin.models import LogEntry

    set_user_roles(mruiz, [role("RH")])
    data = change_data(ti_client, mruiz, username="otro", roles=[role("RH").pk])
    meanwhile(mruiz)
    before = account_state(mruiz)

    response = ti_client.post(change_url(mruiz), data, follow=True)

    assert response.redirect_chain == [(change_url(mruiz), 302)]
    assert messages_of(response) == [STALE]
    assert account_state(mruiz) == before
    assert not AuditLog.objects.exists()
    assert not LogEntry.objects.exists()


def test_unrelated_changes_meanwhile_do_not_reject_the_form(ti_client, mruiz):
    data = change_data(ti_client, mruiz, roles=[role("RH").pk])
    User.objects.filter(pk=mruiz.pk).update(first_name="Otra persona")

    response = ti_client.post(change_url(mruiz), data)

    assert response.status_code == 302
    assert role_names(mruiz) == ["Empleado", "RH"]


@pytest.mark.parametrize("value", [None, "", "basura", "1:"], ids=["falta", "vacio", "mal", "otro"])
def test_missing_or_malformed_state_is_rejected(ti_client, mruiz, value):
    set_user_roles(mruiz, [role("RH")])
    data = change_data(ti_client, mruiz, username="otro", roles=[role("RH").pk])
    if value is None:
        del data["access_state"]
    else:
        data["access_state"] = value
    before = account_state(mruiz)

    response = ti_client.post(change_url(mruiz), data, follow=True)

    assert messages_of(response) == [STALE]
    assert account_state(mruiz) == before
    assert not AuditLog.objects.exists()


def test_the_hidden_state_is_not_in_the_history_nor_in_the_audit(ti_client, mruiz):
    from django.contrib.admin.models import LogEntry

    data = change_data(ti_client, mruiz, roles=[role("RH").pk])

    ti_client.post(change_url(mruiz), data)

    [entry] = LogEntry.objects.all()
    assert "state" not in entry.change_message.lower()
    [event] = update_events()
    assert list(event.data["changes"]) == ["roles"]


def test_form_left_open_after_losing_the_it_role_changes_nothing(ti_client, mruiz):
    other = make_account("ti.dos", "TI")
    visitor = session_of(other)
    data = change_data(visitor, mruiz, username="otro", roles=[role("TI").pk])
    set_user_roles(other, [])
    before = account_state(mruiz)

    response = visitor.post(change_url(mruiz), data)

    assert response.status_code == 302 and "/admin/login/" in response["Location"]
    assert account_state(mruiz) == before
    assert not AuditLog.objects.exists()


def test_list_orders_role_names_by_name_not_by_creation(ti_client, mruiz):
    Role.objects.create(name="Auditor")
    set_user_roles(mruiz, [role("Auditor")])

    cells = role_cells(ti_client.get(LIST_URL).content.decode())

    assert cells["mruiz"] == "Auditor, Empleado"


# --- FR-025 de la 005: la baja de un empleado no se deshace desde su cuenta (T525) ---


def leave(employee):
    """Como queda tras una baja: el empleado y, si la tiene, su cuenta."""
    Employee.objects.filter(pk=employee.pk).update(is_active=False)
    User.objects.filter(employee=employee).update(is_active=False)


def assert_nothing_recorded():
    from django.contrib.admin.models import LogEntry

    assert not AuditLog.objects.exists()
    assert not LogEntry.objects.exists()


@pytest.mark.parametrize("left", ["antes", "con-el-formulario-abierto"])
def test_the_account_of_an_employee_who_left_is_not_activated(ti_client, client, ana, alopez, left):
    """US5-5. En el segundo caso la cuenta ya estaba inactiva: su estado no delata la baja."""
    User.objects.filter(pk=alopez.pk).update(is_active=False)
    if left == "antes":
        leave(ana)
    data = change_data(ti_client, alopez, username="otro", roles=[role("RH").pk])
    leave(ana)
    before = account_state(alopez)

    response = ti_client.post(change_url(alopez), data, follow=True)

    assert response.redirect_chain == [(change_url(alopez), 302)]
    assert messages_of(response) == [
        "El empleado de esta cuenta está dado de baja; reactívalo primero en el directorio."
    ]
    assert account_state(alopez) == before
    assert not can_enter(client, "alopez")
    assert_nothing_recorded()


def test_who_left_is_offered_only_in_their_own_account(ti_client, ana, luis, alopez, mruiz):
    leave(ana)
    leave(luis)

    assert employee_options(ti_client.get(ADD_URL).content.decode()) == []
    assert employee_options(ti_client.get(change_url(mruiz)).content.decode()) == []
    html = ti_client.get(change_url(alopez)).content.decode()
    assert employee_options(html) == [str(ana.pk)]
    assert f'<option value="{ana.pk}" selected>' in html


@pytest.mark.parametrize("form", ["alta", "edicion"])
def test_linking_who_left_with_a_forged_post_is_rejected(ti_client, luis, mruiz, form):
    leave(luis)
    before = account_state(mruiz)

    if form == "alta":
        response = _add(ti_client, username="nueva", employee=luis.pk)
    else:
        data = change_data(ti_client, mruiz, username="otro", employee=luis.pk)
        response = ti_client.post(change_url(mruiz), data)

    assert response.status_code == 200
    assert list(response.context["adminform"].form.errors) == ["employee"]
    assert account_state(mruiz) == before
    assert set(User.objects.values_list("username", flat=True)) == {"ti", "mruiz"}
    assert_nothing_recorded()


@pytest.mark.parametrize("operation", ["create_user", "update_user"])
def test_an_employee_who_leaves_while_saving_is_not_linked(
    ti_client, luis, mruiz, monkeypatch, operation
):
    """La baja se confirma cuando el formulario ya aceptó al empleado."""
    from apps.accounts import services

    save = getattr(services, operation)

    def save_late(*args, **kwargs):
        leave(luis)
        return save(*args, **kwargs)

    before = account_state(mruiz)
    monkeypatch.setattr(services, operation, save_late)
    if operation == "create_user":
        response = _add(ti_client, username="nueva", employee=luis.pk)
    else:
        data = change_data(ti_client, mruiz, username="otro", employee=luis.pk)
        response = ti_client.post(change_url(mruiz), data, follow=True)

    assert messages_of(response) == [
        "Ese empleado está dado de baja; reactívalo primero en el directorio."
    ]
    assert account_state(mruiz) == before
    assert set(User.objects.values_list("username", flat=True)) == {"ti", "mruiz"}
    assert_nothing_recorded()


def test_the_account_of_who_left_still_admits_other_changes(ti_client, ana, alopez):
    leave(ana)
    data = change_data(ti_client, alopez, username="ana.lopez", roles=[role("RH").pk])
    del data["is_active"]

    ti_client.post(change_url(alopez), data)

    state = ("ana.lopez", False, False, False, ["Empleado", "RH"], ana.pk)
    assert account_state(alopez) == state
    [event] = update_events()
    assert set(event.data["changes"]) == {"username", "roles"}


# --- T532: desactivar una cuenta cierra sus sesiones (005 FR-037) ---


def is_inside(visitor):
    return visitor.get("/").status_code == 200


def set_active(client, user, active):
    data = change_data(client, user)
    if not active:
        del data["is_active"]
    assert client.post(change_url(user), data).status_code == 302


def test_a_session_from_before_the_deactivation_does_not_come_back(ti_client, mruiz):
    visitors = [session_of(mruiz), session_of(mruiz)]
    colleague = session_of(make_account("otra"))
    assert all(is_inside(visitor) for visitor in (*visitors, colleague))

    set_active(ti_client, mruiz, False)
    # Sin una petición intermedia: el navegador se quedó abierto y nadie lo usó.
    set_active(ti_client, mruiz, True)

    assert not any(is_inside(visitor) for visitor in visitors)
    assert is_inside(colleague) and is_inside(ti_client)
    assert is_inside(session_of(mruiz))


def test_a_session_opened_while_the_account_was_being_deactivated_does_not_come_back(
    ti_client, mruiz
):
    """Entró con la cuenta aún activa y su sesión se guardó después de la desactivación."""
    set_active(ti_client, mruiz, False)
    late = session_of(mruiz)
    assert not is_inside(late)

    set_active(ti_client, mruiz, True)

    assert not is_inside(late)


def test_other_changes_to_an_account_keep_its_sessions(ti_client, mruiz):
    visitor = session_of(mruiz)

    data = change_data(ti_client, mruiz, username="otro", roles=[role("RH").pk])
    assert ti_client.post(change_url(mruiz), data).status_code == 302

    assert account_state(mruiz)[0] == "otro"
    assert is_inside(visitor)


def test_if_the_deactivation_fails_the_session_stays(ti_client, mruiz, monkeypatch):
    from apps.accounts import services

    def boom(*args, **kwargs):
        raise RuntimeError("auditoría caída")

    visitor = session_of(mruiz)
    data = change_data(ti_client, mruiz)
    del data["is_active"]
    monkeypatch.setattr(services, "log_event", boom)

    with pytest.raises(RuntimeError):
        ti_client.post(change_url(mruiz), data)

    assert is_inside(visitor)


# --- T616: lo único que la 006 cambia en la edición de la consola (006 FR-029, FR-033) ---


def test_changing_only_the_name_in_the_console_is_audited(ti_client, ti, mruiz):
    data = change_data(ti_client, mruiz, first_name="María", last_name="Ruiz")

    response = ti_client.post(change_url(mruiz), data)

    assert response.status_code == 302
    [event] = update_events()
    assert (event.user, event.entity_id) == (ti, str(mruiz.pk))
    assert event.data == {
        "changes": {
            "first_name": {"old": "", "new": "María"},
            "last_name": {"old": "", "new": "Ruiz"},
        }
    }


def test_changing_the_employee_in_the_console_keeps_password_and_sessions(
    ti_client, client, luis, alopez
):
    """Restablecer la contraseña al cambiar de empleado (FR-037) es solo de la intranet."""
    visitor = session_of(alopez)

    response = ti_client.post(change_url(alopez), change_data(ti_client, alopez, employee=luis.pk))

    assert response.status_code == 302
    luis.refresh_from_db()
    assert luis.user_id == alopez.pk
    assert is_inside(visitor)
    assert can_enter(client, "alopez")
    assert [event.action for event in AuditLog.objects.all()] == ["users.update"]
