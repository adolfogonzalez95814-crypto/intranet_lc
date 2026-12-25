import pytest
from django.contrib.auth import SESSION_KEY, get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.authz.models import Role, UserRole
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.org.models import Branch, Department

pytestmark = pytest.mark.django_db


def test_createsuperuser_asks_only_username_and_password():
    call_command(
        "createsuperuser",
        interactive=False,
        username="Ana.Lopez ",
        verbosity=0,
    )
    user = get_user_model().objects.get()
    assert user.username == "ana.lopez"
    assert user.is_staff and user.is_superuser


# --- T412: createsuperuser con roles (004 US3-6, FR-019) ---


class _Terminal:
    def isatty(self):
        return True


@pytest.mark.parametrize("interactive", [False, True], ids=["noinput", "interactivo"])
def test_createsuperuser_gives_base_and_it_roles_and_enters_the_console(
    client, monkeypatch, interactive
):
    password = "Clave-Segura-123"
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", password)
    monkeypatch.setattr("getpass.getpass", lambda *args, **kwargs: password)
    call_command(
        "createsuperuser",
        interactive=interactive,
        username="ana",
        stdin=_Terminal(),
        verbosity=0,
    )
    user = get_user_model().objects.get()
    assert set(user.user_roles.values_list("role__system_key", flat=True)) == {
        Role.BASE,
        Role.IT,
    }
    assert client.login(username="ana", password=password)
    assert client.get("/admin/").status_code == 200


def test_createsuperuser_creates_nothing_if_the_roles_cannot_be_assigned():
    """La cuenta y sus roles se guardan juntos: sin rol TI no queda una cuenta a medias."""
    Role.objects.filter(system_key=Role.IT).update(system_key=None)

    with pytest.raises(Role.DoesNotExist):
        call_command("createsuperuser", interactive=False, username="ana", verbosity=0)

    assert not get_user_model().objects.exists()


# --- T211: seed_dev (FR-024, FR-025) ---
from io import StringIO  # noqa: E402

from django.core.management.base import CommandError  # noqa: E402


def _seed():
    out = StringIO()
    call_command("seed_dev", stdout=out)
    return out.getvalue()


def test_seed_dev_creates_ti_and_employee_and_prints_credentials(settings):
    settings.DEBUG = True
    out = _seed()
    User = get_user_model()
    ti = User.objects.get(username="ti")
    emp = User.objects.get(username="empleado")
    assert ti.is_staff and ti.is_superuser
    assert not emp.is_staff and not emp.is_superuser
    for user in (ti, emp):
        assert user.username in out
    passwords = [w for w in out.split() if user_pw_ok(w, ti, emp)]
    assert len(passwords) >= 2


def user_pw_ok(word, *users):
    return any(u.check_password(word) for u in users)


# --- T313: organización y empleados (003 US8, FR-028, SC-007) ---

PASSWORDS = {
    "ti": "Dev-Ti-1234",
    "empleado": "Dev-Empleado-1234",
    "rh": "Dev-Rh-1234",
    "jefe": "Dev-Jefe-1234",
}
EMAILS = {name: f"{name}@dev.local" for name in PASSWORDS}
NUMBERS = {"ti": "E-0001", "empleado": "E-0002", "rh": "E-0003", "jefe": "E-0004"}
LINKS = {number: name for name, number in NUMBERS.items()}


def _counts():
    models = (get_user_model(), Department, Branch, Employee)
    return [model.objects.count() for model in models]


def _links():
    """Número de empleado → nombre de usuario vinculado (o `None`), sin los del directorio."""
    people = Employee.objects.exclude(employee_number__startswith="E-01")
    return dict(people.values_list("employee_number", "user__username"))


def test_seed_dev_creates_organization_employees_and_links(settings):
    """US8-1 / FR-028: departamentos, sucursales, empleados, jefe y usuarios vinculados."""
    settings.DEBUG = True
    out = _seed()
    assert dict(Department.objects.values_list("name", "receives_tickets")) == {
        "Sistemas": True,
        "Recursos Humanos": False,
    }
    assert dict(Branch.objects.values_list("name", "is_active")) == {
        "Matriz": True,
        "Monterrey": True,
    }
    assert _links() == LINKS
    boss = Employee.objects.get(employee_number="E-0001")
    employee = Employee.objects.get(employee_number="E-0002")
    assert (boss.email, boss.department.name, boss.branch.name, boss.manager) == (
        "ti@dev.local",
        "Sistemas",
        "Matriz",
        None,
    )
    assert (employee.email, employee.department.name, employee.branch.name) == (
        "empleado@dev.local",
        "Recursos Humanos",
        "Monterrey",
    )
    assert employee.manager == boss
    people = {
        person.user.username: person for person in Employee.objects.filter(user__isnull=False)
    }
    # `jefe` y `empleado` comparten departamento, para probar ese alcance en la 005 (FR-031).
    assert people["jefe"].department == people["rh"].department == employee.department
    for person in people.values():
        assert person.is_active
        person.full_clean()  # los datos sembrados se pueden volver a guardar en la consola
    for username, password in PASSWORDS.items():
        line = next(row for row in out.splitlines() if row.startswith(f"{username} "))
        for text in (password, "creada", NUMBERS[username], EMAILS[username]):
            assert text in line


@pytest.mark.parametrize("username", PASSWORDS)
@pytest.mark.parametrize("by_email", [False, True], ids=["usuario", "correo"])
def test_seeded_accounts_log_in_with_username_and_employee_email(
    client, settings, username, by_email
):
    """US8 (prueba independiente): se entra con el usuario y con el correo del empleado."""
    settings.DEBUG = True
    _seed()
    identifier = EMAILS[username] if by_email else username
    response = client.post(
        reverse("accounts:login"), {"username": identifier, "password": PASSWORDS[username]}
    )
    assert response.status_code == 302
    assert client.session[SESSION_KEY] == str(get_user_model().objects.get(username=username).pk)


def test_seed_dev_twice_does_not_duplicate_or_change_anything(settings):
    """US8-2 / SC-007: mismos registros y 100 % de las cuentas con empleado."""
    settings.DEBUG = True
    _seed()
    before = (_counts(), list(Employee.objects.order_by("pk").values()))
    out = _seed()
    assert _counts() == [4, 2, 2, 41]
    assert (_counts(), list(Employee.objects.order_by("pk").values())) == before
    assert not get_user_model().objects.filter(employee__isnull=True).exists()
    assert out.count("ya existía") == 4
    assert "creada" not in out


def test_seed_dev_refuses_without_debug_and_touches_nothing(settings):
    """US8-3 / FR-028."""
    settings.DEBUG = False
    with pytest.raises(CommandError, match="DEBUG"):
        _seed()
    assert _counts() == [0, 0, 0, 0]


def test_seed_dev_links_migrated_accounts_without_duplicating(settings):
    """Plan 003: una BD de la 002 ya trae `ti` y `empleado`; se vinculan y reciben sus roles."""
    settings.DEBUG = True
    User = get_user_model()
    migrated = [
        User.objects.create_user(name, "otra-Clave-123", legacy_email=EMAILS[name])
        for name in ("ti", "empleado")
    ]
    names = [user.username for user in migrated]

    def rows():
        # Las marcas de consola salen del rol TI, que esta cuenta recibe aquí.
        rows = User.objects.filter(username__in=names).order_by("pk").values()
        return [{k: v for k, v in r.items() if k not in ("is_staff", "is_superuser")} for r in rows]

    before = rows()
    _seed()
    assert rows() == before
    assert _links() == LINKS
    assert _roles() == ROLES


def _employee(number, email, user=None):
    return Employee.objects.create(
        employee_number=number,
        email=email,
        user=user,
        first_name="Otra",
        last_name="Persona",
        position="Analista",
        phone="8100000000",
        birth_date="1990-01-01",
        hire_date="2020-01-01",
    )


def test_seed_dev_does_not_reassign_an_employee_linked_to_someone_else(settings):
    settings.DEBUG = True
    other = get_user_model().objects.create_user("otra", "otra-Clave-123")
    _employee("E-0001", "otra@dev.local", user=other)
    out = _seed()
    assert _links() == LINKS | {"E-0001": "otra"}
    assert get_user_model().objects.get(username="ti").login_email is None
    line = next(row for row in out.splitlines() if row.startswith("ti "))
    assert "sin vincular" in line


def test_seed_dev_does_not_move_a_user_linked_to_another_employee(settings):
    settings.DEBUG = True
    ti = get_user_model().objects.create_user("ti", "otra-Clave-123")
    _employee("E-0009", "otra@dev.local", user=ti)
    out = _seed()
    assert _links() == LINKS | {"E-0009": "ti", "E-0001": None}
    line = next(row for row in out.splitlines() if row.startswith("ti "))
    assert "E-0009" in line and "otra@dev.local" in line


def test_seed_dev_reuses_organization_and_employee_captured_by_hand(settings):
    """Nombre con otra capitalización o correo ya capturado: se reutiliza, sin duplicar."""
    settings.DEBUG = True
    Department.objects.create(name="SISTEMAS", receives_tickets=True)
    Branch.objects.create(name="matriz")
    _employee("100", "ti@dev.local")
    _seed()
    assert _counts() == [4, 2, 2, 41]
    assert _links() == {"100": "ti", "E-0002": "empleado", "E-0003": "rh", "E-0004": "jefe"}
    assert Employee.objects.get(employee_number="E-0002").manager.employee_number == "100"


# --- T426: roles de las cuentas de prueba (004 US8, FR-031, SC-010) ---

ROLES = {
    "ti": {"Empleado", "TI"},
    "empleado": {"Empleado"},
    "rh": {"Empleado", "RH"},
    "jefe": {"Empleado", "Jefe"},
}


def _roles():
    result = {}
    for username, name in UserRole.objects.values_list("user__username", "role__name"):
        result.setdefault(username, set()).add(name)
    return result


def test_seed_dev_gives_each_account_its_roles_and_prints_them(settings):
    """US8-1."""
    settings.DEBUG = True
    out = _seed()
    assert _roles() == ROLES
    console = get_user_model().objects.filter(is_staff=True, is_superuser=True)
    assert [user.username for user in console] == ["ti"]
    for username, names in ROLES.items():
        line = next(row for row in out.splitlines() if row.startswith(f"{username} "))
        assert line.endswith(f"roles: {', '.join(sorted(names))}")


def test_seed_dev_adds_missing_roles_and_removes_none(settings):
    """US8-2: base con los datos de la 003, donde alguien ya cambió los roles."""
    settings.DEBUG = True
    User = get_user_model()
    employee = User.objects.create_user("empleado", "otra-Clave-123")
    set_user_roles(employee, [Role.objects.get(name="RH")])
    User.objects.create_user("ti", "otra-Clave-123")  # sin ningún rol
    _seed()
    assert _roles() == ROLES | {"empleado": {"Empleado", "RH"}}
    assert User.objects.get(username="ti").is_superuser


def test_seed_dev_twice_keeps_the_same_assignments(settings):
    """SC-010: la segunda ejecución no vuelve a escribir ninguna."""
    settings.DEBUG = True
    _seed()
    before = list(UserRole.objects.order_by("pk").values())
    _seed()
    assert list(UserRole.objects.order_by("pk").values()) == before


# --- T505: empleados del directorio (005 FR-035, US1 escenario 12) ---


def _directory_people():
    return Employee.objects.filter(employee_number__startswith="E-01").order_by("employee_number")


def test_seed_dev_adds_a_directory_of_employees_without_account(settings):
    settings.DEBUG = True
    _seed()
    people = list(_directory_people())

    assert [p.employee_number for p in people] == [f"E-{n:04d}" for n in range(101, 138)]
    assert [p.employee_number for p in people if not p.is_active] == ["E-0137"]
    assert Employee.objects.filter(is_active=True).count() == 40  # más de tres páginas de 12
    assert {(p.user_id, p.manager_id) for p in people} == {(None, None)}
    for person in people:
        person.full_clean()  # se pueden volver a guardar en la consola


def test_seed_dev_directory_covers_the_cases_the_screen_must_show(settings):
    settings.DEBUG = True
    _seed()
    active = [p for p in _directory_people() if p.is_active]
    names = [f"{p.first_name} {p.last_name}" for p in active]

    assert sum(p.department_id is None for p in active) == 1
    assert sum(p.branch_id is None for p in active) == 1
    assert sum((p.birth_date.month, p.birth_date.day) == (2, 29) for p in active) == 1
    assert any(len(name) > 40 for name in names)
    assert any(len(p.position) > 40 for p in active)
    assert any(set(name) & set("áéíóúñü") for name in names)
    assert {p.department.name for p in active if p.department} == {"Sistemas", "Recursos Humanos"}
    assert {p.branch.name for p in active if p.branch} == {"Matriz", "Monterrey"}


def test_seed_dev_twice_respects_the_changes_made_to_the_directory(settings):
    """Dos ejecuciones: mismo número de empleados y los que ya existían, tal como están."""
    settings.DEBUG = True
    _seed()
    Employee.objects.filter(employee_number="E-0101").update(phone="999", is_active=False)
    Employee.objects.filter(employee_number="E-0137").update(is_active=True)
    before = list(Employee.objects.order_by("pk").values())

    _seed()

    assert list(Employee.objects.order_by("pk").values()) == before


def test_seed_dev_reuses_a_directory_email_captured_by_hand(settings):
    settings.DEBUG = True
    _seed()
    email = Employee.objects.get(employee_number="E-0101").email
    Employee.objects.all().delete()
    _employee("100", email)

    _seed()

    assert Employee.objects.count() == 41
    assert Employee.objects.get(email=email).employee_number == "100"
