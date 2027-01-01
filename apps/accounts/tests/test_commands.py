import pytest
from django.contrib.auth import SESSION_KEY, get_user_model
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.urls import reverse
from PIL import Image
from pypdf import PdfReader

from apps.authz.models import Role, UserRole
from apps.authz.services import set_user_roles
from apps.documents.files import check_file
from apps.documents.models import DocumentRequest, DocumentType, EquipmentType, StoredFile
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
from django.utils import timezone  # noqa: E402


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
        person.user.username: person
        for person in Employee.objects.filter(user__username__in=PASSWORDS)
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
    assert _counts() == [27, 2, 2, 41]
    assert (_counts(), list(Employee.objects.order_by("pk").values())) == before
    unlinked = get_user_model().objects.filter(employee__isnull=True)
    assert [user.username for user in unlinked] == ["respaldos"]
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
    assert _counts() == [27, 2, 2, 41]
    assert _links() == {"100": "ti", "E-0002": "empleado", "E-0003": "rh", "E-0004": "jefe"}
    assert Employee.objects.get(employee_number="E-0002").manager.employee_number == "100"


# --- T426: roles de las cuentas de prueba (004 US8, FR-031, SC-010) ---

ROLES = {
    "ti": {"Empleado", "TI"},
    "empleado": {"Empleado"},
    "rh": {"Empleado", "RH"},
    "jefe": {"Empleado", "Jefe"},
}


def _roles(usernames=ROLES):
    """Roles de las cuentas pedidas; por defecto, las cuatro principales."""
    result = {}
    rows = UserRole.objects.filter(user__username__in=usernames)
    for username, name in rows.values_list("user__username", "role__name"):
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


def test_seed_dev_adds_a_directory_of_employees(settings):
    settings.DEBUG = True
    _seed()
    people = list(_directory_people())

    assert [p.employee_number for p in people] == [f"E-{n:04d}" for n in range(101, 138)]
    assert [p.employee_number for p in people if not p.is_active] == ["E-0137"]
    assert Employee.objects.filter(is_active=True).count() == 40  # más de tres páginas de 12
    assert {p.manager_id for p in people} == {None}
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
    DocumentRequest.objects.all().delete()  # el expediente protege a su empleado
    Employee.objects.all().delete()
    _employee("100", email)

    _seed()

    assert Employee.objects.count() == 41
    assert Employee.objects.get(email=email).employee_number == "100"


# --- T607: cuentas de prueba del catálogo de usuarios (006 FR-035, research R14) ---

EXTRA_PASSWORD = "Dev-Cuenta-1234"
BOTH, BOSS, STAFF = {"Jefe", "RH"}, {"Jefe"}, {"RH"}
# Usuario → (empleado, roles además de Empleado, activa, ya entró alguna vez).
EXTRA = {
    "adriana.cantu": ("E-0101", set(), True, True),
    "alberto.garza": ("E-0102", set(), True, True),
    "ana.maria.lopez": ("E-0103", set(), True, True),
    "andres.nunez": ("E-0104", set(), True, False),
    "beatriz.elizondo": ("E-0105", STAFF, True, True),
    "carlos.eduardo.ramirez": ("E-0106", BOSS, True, True),
    "cecilia.zambrano": ("E-0107", set(), True, False),
    "claudia.dominguez": ("E-0108", BOTH, True, True),
    "daniel.quiroga": ("E-0109", set(), True, True),
    "diana.laura.escamilla": ("E-0110", set(), True, False),
    "eduardo.arizpe": ("E-0111", BOSS, True, True),
    "fernanda.guemes": ("E-0112", STAFF, True, True),
    "fernando.lopez": ("E-0113", set(), True, True),
    "gabriela.ibanez": ("E-0114", set(), True, False),
    "gerardo.lozano": ("E-0115", set(), True, True),
    "guadalupe.del.carmen.villarreal": ("E-0116", set(), True, True),
    "hector.salazar": ("E-0117", set(), True, False),
    "hugo.benavides": ("E-0118", set(), False, True),
    "marcela.osuna": ("E-0127", set(), True, True),
    "oscar.tijerina": ("E-0131", set(), True, False),
    "sofia.lopez": ("E-0134", set(), True, True),
    "ximena.alvarado": ("E-0137", set(), False, True),
    "respaldos": (None, set(), True, False),
}
DEACTIVATED = {"hugo.benavides", "ximena.alvarado"}


def _extra_users():
    return get_user_model().objects.exclude(username__in=PASSWORDS)


def _employee_of(username):
    return Employee.objects.filter(user__username=username).first()


def _state():
    """Lo que se ve de cada cuenta: empleado, roles, estado y si ya entró."""
    roles = _roles(list(EXTRA) + list(PASSWORDS))
    result = {}
    for user in get_user_model().objects.all():
        employee = _employee_of(user.username)
        result[user.username] = (
            employee and employee.employee_number,
            roles[user.username],
            user.is_active,
            user.last_login is not None,
        )
    return result


def _rows():
    models = (get_user_model(), Employee, UserRole)
    return [list(model.objects.order_by("pk").values()) for model in models]


def test_seed_dev_leaves_25_active_and_2_deactivated_accounts(settings):
    settings.DEBUG = True
    _seed()
    User = get_user_model()

    assert User.objects.filter(is_active=True).count() == 25
    assert {u.username for u in User.objects.filter(is_active=False)} == DEACTIVATED
    linked = {u.username: _employee_of(u.username) for u in _extra_users()}
    assert {name: e and e.employee_number for name, e in linked.items()} == {
        name: row[0] for name, row in EXTRA.items()
    }
    for name, employee in linked.items():
        if employee is not None:
            assert employee.email == f"{name}@dev.local"
    for user in _extra_users():
        user.full_clean()  # se pueden volver a guardar en la consola


def test_seed_dev_accounts_cover_the_cases_the_screen_must_show(settings):
    settings.DEBUG = True
    _seed()
    active = list(Employee.objects.filter(user__is_active=True))

    assert any(e.department_id is None for e in active)
    assert any(e.branch_id is None for e in active)
    assert any(len(f"{e.first_name} {e.last_name}") > 40 for e in active)
    assert sum(e.last_name.startswith("López ") for e in active) == 3


def test_seed_dev_gives_the_extra_accounts_their_roles(settings):
    """Una sola con Jefe y RH, y ninguna con TI."""
    settings.DEBUG = True
    _seed()
    assert _roles(EXTRA) == {name: {"Empleado"} | row[1] for name, row in EXTRA.items()}


def test_seed_dev_gives_last_access_only_to_some_extra_accounts(settings):
    settings.DEBUG = True
    _seed()
    accesses = {u.username: u.last_login for u in _extra_users()}

    assert {name: when is not None for name, when in accesses.items()} == {
        name: row[3] for name, row in EXTRA.items()
    }
    assert all(when < timezone.now() for when in accesses.values() if when)
    assert len({when.date() for when in accesses.values() if when}) > 1


def test_seed_dev_adds_a_technical_account_without_employee(settings):
    settings.DEBUG = True
    _seed()
    user = get_user_model().objects.get(username="respaldos")
    assert (user.first_name, user.last_name) == ("Respaldos", "Automáticos")
    assert user.is_active and user.login_email is None


def test_seed_dev_deactivates_one_account_of_each_kind_of_employee(settings):
    """Una de un empleado dado de baja y otra de uno activo, que TI puede activar."""
    settings.DEBUG = True
    _seed()
    assert not _employee_of("ximena.alvarado").is_active
    assert _employee_of("hugo.benavides").is_active


@pytest.mark.parametrize(
    "identifier",
    ["adriana.cantu", "adriana.cantu@dev.local", "respaldos"],
    ids=["usuario", "correo", "técnica"],
)
def test_seeded_extra_accounts_log_in(client, settings, identifier):
    settings.DEBUG = True
    _seed()
    response = client.post(
        reverse("accounts:login"), {"username": identifier, "password": EXTRA_PASSWORD}
    )
    assert response.status_code == 302
    username = identifier.split("@")[0]
    assert client.session[SESSION_KEY] == str(get_user_model().objects.get(username=username).pk)


@pytest.mark.parametrize("username", sorted(DEACTIVATED))
@pytest.mark.parametrize("suffix", ["", "@dev.local"], ids=["usuario", "correo"])
def test_seeded_deactivated_accounts_cannot_log_in(client, settings, username, suffix):
    settings.DEBUG = True
    _seed()
    response = client.post(
        reverse("accounts:login"), {"username": username + suffix, "password": EXTRA_PASSWORD}
    )
    assert response.status_code == 200
    assert SESSION_KEY not in client.session


def test_seed_dev_prints_one_summary_line_for_the_extra_accounts(settings):
    settings.DEBUG = True
    first, second = _seed().splitlines(), _seed().splitlines()

    for lines, new in ((first, 23), (second, 0)):
        assert len(lines) == 6
        assert EXTRA_PASSWORD in lines[-1]
        assert lines[-1].endswith(f"nuevas: {new}")


def test_seed_dev_twice_leaves_every_row_as_it_was(settings):
    settings.DEBUG = True
    _seed()
    before = _rows()
    _seed()
    assert _rows() == before


def test_seed_dev_completes_a_database_seeded_before_the_accounts(settings):
    """BD de la 005: el directorio ya está, con E-0137 dado de baja, y faltan las cuentas."""
    settings.DEBUG = True
    _seed()
    expected = _state()
    Employee.objects.filter(user__in=_extra_users()).update(user=None)
    _extra_users().delete()
    employees = list(Employee.objects.order_by("pk").values_list("pk", "is_active"))

    _seed()

    assert _state() == expected
    assert list(Employee.objects.order_by("pk").values_list("pk", "is_active")) == employees
    assert not Employee.objects.get(employee_number="E-0137").is_active


def test_seed_dev_respects_the_changes_made_to_the_extra_accounts(settings):
    settings.DEBUG = True
    _seed()
    User = get_user_model()
    User.objects.filter(username="adriana.cantu").update(is_active=False, last_login=None)
    User.objects.filter(username="hugo.benavides").update(is_active=True)
    set_user_roles(User.objects.get(username="claudia.dominguez"), [])
    Employee.objects.filter(employee_number="E-0102").update(user=None)
    before = _rows()

    _seed()

    assert _rows() == before


def test_seed_dev_skips_an_employee_that_already_has_another_account(settings):
    settings.DEBUG = True
    other = get_user_model().objects.create_user("otra", "otra-Clave-123")
    _employee("100", "adriana.cantu@dev.local", user=other)

    out = _seed()

    assert not get_user_model().objects.filter(username="adriana.cantu").exists()
    assert _employee_of("otra").employee_number == "100"
    assert _roles(["otra"]) == {}
    assert out.splitlines()[-1].endswith("nuevas: 22")


# --- T709: expedientes ficticios (007 FR-038, research R17) ---

# Por número: Adriana Cantú y Alberto Garza, Ana María López, Carlos Eduardo Ramírez, Andrés Núñez,
# Marcela Osuna y Ximena Alvarado (dada de baja).
COMPLETE, HALF, EQUIPPED = ("E-0101", "E-0102"), "E-0103", "E-0106"
EMPTY, NOTHING, GONE = "E-0104", "E-0127", "E-0137"


def _record(number):
    """Solicitudes de documentos marcadas de un empleado, en el orden del catálogo."""
    return list(
        DocumentRequest.objects.filter(
            employee__employee_number=number, is_requested=True, document_type__isnull=False
        )
        .select_related("document_type", "current_file", "previous_file")
        .order_by("document_type__position")
    )


def _on_disk(folder):
    return {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}


def _files_state(folder):
    rows = (DocumentRequest, StoredFile, EquipmentType)
    return [list(m.objects.order_by("pk").values()) for m in rows], _on_disk(folder)


def _default_types():
    return set(DocumentType.objects.filter(checked_by_default=True).values_list("pk", flat=True))


def test_seed_dev_asks_everyone_for_the_default_documents(settings):
    settings.DEBUG = True
    _seed()
    defaults = _default_types()

    assert len(defaults) == 23
    for number in Employee.objects.values_list("employee_number", flat=True):
        expected = set() if number == NOTHING else defaults
        assert {r.document_type_id for r in _record(number)} == expected, number
    assert DocumentRequest.objects.filter(employee__employee_number=NOTHING).count() == 23
    equipped = DocumentRequest.objects.filter(equipment_type__isnull=False)
    assert {r.employee.employee_number for r in equipped} == {EQUIPPED}


def test_seed_dev_records_cover_the_cases_the_screens_must_show(settings):
    settings.DEBUG = True
    _seed()

    for number in COMPLETE:
        assert all(r.current_file for r in _record(number))
    half = _record(HALF)
    uploaded = [r for r in half if r.current_file]
    assert 0 < len(uploaded) < len(half)
    assert {r.current_file.format for r in uploaded} == {"PDF", "JPG", "PNG"}
    assert any(r.previous_file for r in uploaded)
    assert not any(r.current_file or r.previous_file for r in _record(EMPTY))
    assert any(r.current_file for r in _record(GONE))
    assert not Employee.objects.get(employee_number=GONE).is_active

    responsives = {
        r.equipment_type.name: r.current_file
        for r in DocumentRequest.objects.filter(equipment_type__isnull=False)
    }
    assert responsives["Computadora / laptop"] and responsives["Celular"] is None

    # Para probar el visor: PDF de varias páginas, una imagen muy ancha y otra muy alta.
    pages, shapes = [], []
    for request in uploaded:
        with request.current_file.file.open("rb") as content:
            if request.current_file.format == "PDF":
                pages.append(len(PdfReader(content).pages))
            else:
                width, height = Image.open(content).size
                shapes.append(width / height)
    assert max(pages) > 1
    assert max(shapes) >= 2 and min(shapes) <= 0.5


def test_seed_dev_gives_each_request_its_own_valid_file(settings, private_files):
    settings.DEBUG = True
    _seed()
    stored = list(StoredFile.objects.select_related("current_of", "previous_of"))
    laptop = EquipmentType.objects.get(name="Computadora / laptop")

    assert _on_disk(private_files) == {s.file.name for s in stored} | {laptop.template.name}
    assert len({s.file.name for s in stored}) == len(stored)
    for item in stored:
        request = getattr(item, "current_of", None) or item.previous_of
        photo = request.document_type is not None and request.document_type.key == "photo"
        with item.file.open("rb") as content:
            content.name = item.file.name
            assert check_file(content, photo=photo) == item.format
        assert item.size == item.file.size
        assert item.uploaded_by.username == "rh"
        assert item.uploaded_at < timezone.now()
    assert len({s.uploaded_at.date() for s in stored}) > 5
    for request in DocumentRequest.objects.exclude(previous_file=None):
        assert request.previous_file.uploaded_at < request.current_file.uploaded_at
    assert laptop.template_uploaded_at and laptop.template_uploaded_by.username == "rh"
    with laptop.template.open("rb") as content:
        assert {"nombre", "marca", "serie"} <= set(PdfReader(content).get_fields())


def test_seed_dev_twice_duplicates_neither_requests_nor_files(settings, private_files):
    settings.DEBUG = True
    _seed()
    before = _files_state(private_files)
    _seed()
    assert _files_state(private_files) == before


def test_seed_dev_does_not_restore_what_was_changed_in_a_record(settings, private_files):
    """Un documento eliminado (queda como versión anterior) y otro desmarcado."""
    settings.DEBUG = True
    _seed()
    deleted, unchecked = [r for r in _record(HALF) if r.current_file and not r.previous_file][:2]
    DocumentRequest.objects.filter(pk=deleted.pk).update(
        current_file=None, previous_file=deleted.current_file
    )
    DocumentRequest.objects.filter(pk=unchecked.pk).update(is_requested=False)
    before = _files_state(private_files)

    _seed()

    assert _files_state(private_files) == before


def test_seed_dev_keeps_the_requests_an_employee_already_had(settings):
    settings.DEBUG = True
    person = _employee("E-0105", "otra@dev.local")
    kind = DocumentType.objects.get(name="Carta Laboral")
    DocumentRequest.objects.create(employee=person, document_type=kind, is_requested=False)
    before = list(DocumentRequest.objects.values())

    _seed()

    assert list(DocumentRequest.objects.filter(employee=person).values()) == before


def test_seed_dev_fills_records_that_have_requests_but_never_had_a_file(settings):
    """BD sembrada antes de la 007: la migración ya pidió los documentos a todos."""
    settings.DEBUG = True
    person = _employee("E-0103", "ana.maria.lopez@dev.local")
    DocumentRequest.objects.bulk_create(
        DocumentRequest(employee=person, document_type_id=kind) for kind in _default_types()
    )
    ids = set(DocumentRequest.objects.values_list("pk", flat=True))

    _seed()

    assert set(DocumentRequest.objects.filter(employee=person).values_list("pk", flat=True)) == ids
    assert any(r.current_file for r in _record(HALF))


def test_seed_dev_does_not_replace_a_laptop_template(settings, private_files):
    settings.DEBUG = True
    laptop = EquipmentType.objects.get(name="Computadora / laptop")
    laptop.template.save("propia.pdf", ContentFile(b"%PDF-propia"))
    name = laptop.template.name

    _seed()

    laptop.refresh_from_db()
    assert laptop.template.name == name and laptop.template_uploaded_at is None


def test_seed_dev_works_with_empty_catalogs(settings, private_files):
    settings.DEBUG = True
    DocumentType.objects.all().delete()
    EquipmentType.objects.all().delete()

    out = _seed()

    assert "no hay catálogo" in out
    assert not DocumentRequest.objects.exists() and not _on_disk(private_files)


def test_seed_dev_leaves_no_loose_files_when_it_fails(settings, private_files, monkeypatch):
    settings.DEBUG = True

    def failing(*args, **kwargs):
        assert _on_disk(private_files)  # los archivos ya están escritos
        raise RuntimeError("falla")

    # La última escritura del expediente.
    monkeypatch.setattr(DocumentRequest.objects, "bulk_update", failing)

    with pytest.raises(RuntimeError):
        _seed()

    assert not _on_disk(private_files)
    assert not StoredFile.objects.exists() and not Employee.objects.exists()


def test_seed_dev_says_whose_records_show_each_case(settings):
    settings.DEBUG = True
    line = next(row for row in _seed().splitlines() if row.startswith("Expedientes"))
    for name in (
        "Adriana Cantú",
        "Alberto Garza",
        "Ana María López",
        "Carlos Eduardo Ramírez",
        "Marcela Osuna",
        "Ximena Alvarado",
    ):
        assert name in line


def test_seed_dev_does_not_announce_an_empty_record_that_has_requests(settings):
    # Una base sembrada antes de la 007: la migración ya le pidió los documentos.
    settings.DEBUG = True
    _seed()
    person = Employee.objects.get(employee_number="E-0127")
    DocumentRequest.objects.filter(employee=person).update(is_requested=True)

    line = next(row for row in _seed().splitlines() if row.startswith("Expedientes"))

    assert "Marcela Osuna" not in line
