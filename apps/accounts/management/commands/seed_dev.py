import datetime
from functools import cache

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.accounts.models import User
from apps.authz.models import Role
from apps.authz.selectors import roles_of
from apps.authz.services import set_user_roles
from apps.documents import samples
from apps.documents.models import DocumentRequest, DocumentType, EquipmentType, StoredFile
from apps.documents.storage import private_storage
from apps.employees.models import Employee
from apps.org.models import Branch, Department

# Datos ficticios solo de desarrollo; el comando se niega a correr con DEBUG apagado.
IT, HR = "Sistemas", "Recursos Humanos"
# Nombre del departamento → recibe tickets.
DEV_DEPARTMENTS = {IT: True, HR: False}
DEV_BRANCHES = ("Matriz", "Monterrey")
DEV_ACCOUNTS = (
    {
        "username": "ti",
        "password": "Dev-Ti-1234",
        "roles": {"Empleado", "TI"},
        "employee": {
            "employee_number": "E-0001",
            "email": "ti@dev.local",
            "first_name": "Tomás",
            "last_name": "Ibarra",
            "position": "Responsable de sistemas",
            "phone": "8100000001",
            "birth_date": datetime.date(1988, 3, 14),
            "hire_date": datetime.date(2019, 1, 7),
        },
        "department": IT,
        "branch": "Matriz",
    },
    {
        "username": "empleado",
        "password": "Dev-Empleado-1234",
        "roles": {"Empleado"},
        "employee": {
            "employee_number": "E-0002",
            "email": "empleado@dev.local",
            "first_name": "Elena",
            "last_name": "Prado",
            "position": "Analista de recursos humanos",
            "phone": "8100000002",
            "birth_date": datetime.date(1994, 9, 2),
            "hire_date": datetime.date(2022, 5, 16),
        },
        "department": HR,
        "branch": "Monterrey",
    },
    {
        "username": "rh",
        "password": "Dev-Rh-1234",
        "roles": {"Empleado", "RH"},
        "employee": {
            "employee_number": "E-0003",
            "email": "rh@dev.local",
            "first_name": "Rosa",
            "last_name": "Hinojosa",
            "position": "Especialista de recursos humanos",
            "phone": "8100000003",
            "birth_date": datetime.date(1990, 6, 21),
            "hire_date": datetime.date(2020, 2, 3),
        },
        "department": HR,
        "branch": "Matriz",
    },
    {
        "username": "jefe",
        "password": "Dev-Jefe-1234",
        "roles": {"Empleado", "Jefe"},
        "employee": {
            "employee_number": "E-0004",
            "email": "jefe@dev.local",
            "first_name": "Javier",
            "last_name": "Fuentes",
            "position": "Gerente de recursos humanos",
            "phone": "8100000004",
            "birth_date": datetime.date(1982, 11, 9),
            "hire_date": datetime.date(2017, 8, 14),
        },
        "department": HR,
        "branch": "Monterrey",
    },
)

# Empleados sin cuenta ni jefe para llenar el directorio (005 FR-035): nombre, apellidos, puesto,
# nacimiento, departamento y sucursal. Van de E-0101 en adelante; el último está dado de baja.
DEV_DIRECTORY = (
    ("Adriana", "Cantú Villarreal", "Analista de nómina", (1991, 4, 12), HR, "Matriz"),
    ("Alberto", "Garza Treviño", "Soporte técnico", (1987, 8, 30), IT, "Monterrey"),
    ("Ana María", "López Pérez", "Analista de sistemas", (1990, 3, 5), IT, "Matriz"),
    ("Andrés", "Núñez Salinas", "Desarrollador web", (1993, 11, 18), IT, "Monterrey"),
    ("Beatriz", "Elizondo Cavazos", "Reclutadora", (1989, 1, 27), HR, "Monterrey"),
    ("Carlos Eduardo", "Ramírez Ochoa", "Administrador de redes", (1984, 6, 9), IT, "Matriz"),
    ("Cecilia", "Zambrano Leal", "Auxiliar de recursos humanos", (1996, 10, 3), HR, "Matriz"),
    (
        "Claudia",
        "Domínguez Rangel",
        "Coordinadora de capacitación",
        (1983, 12, 22),
        HR,
        "Monterrey",
    ),
    ("Daniel", "Quiroga Peña", "Soporte técnico", (1995, 5, 14), IT, "Matriz"),
    ("Diana Laura", "Escamilla Ríos", "Analista de datos", (1992, 2, 29), IT, "Monterrey"),
    ("Eduardo", "Arizpe Montemayor", "Administrador de base de datos", (1981, 7, 7), IT, "Matriz"),
    ("Fernanda", "Güemes Tamez", "Generalista de recursos humanos", (1988, 9, 16), HR, "Matriz"),
    ("Fernando", "López Garza", "Desarrollador de aplicaciones", (1990, 12, 1), IT, "Monterrey"),
    ("Gabriela", "Ibáñez Cortés", "Especialista en compensaciones", (1986, 3, 25), HR, "Monterrey"),
    ("Gerardo", "Lozano Farías", "Analista de seguridad informática", (1985, 10, 11), IT, "Matriz"),
    (
        "Guadalupe del Carmen",
        "Villarreal de la Garza y Fernández",
        "Coordinadora de relaciones laborales y prestaciones",
        (1979, 5, 20),
        HR,
        "Matriz",
    ),
    ("Héctor", "Salazar Muñiz", "Soporte técnico", (1994, 8, 8), IT, "Monterrey"),
    ("Hugo", "Benavides Luna", "Líder de proyectos", (1982, 1, 15), IT, "Matriz"),
    ("Irma", "Cepeda Robles", "Auxiliar de nómina", (1977, 11, 29), HR, "Monterrey"),
    ("Jesús", "Ávila Mendoza", "Técnico de telecomunicaciones", (1991, 6, 6), IT, "Monterrey"),
    ("Jorge Luis", "Martínez Sada", "Analista de sistemas", (1989, 4, 2), IT, "Matriz"),
    ("José Ángel", "Treviño Guajardo", "Desarrollador web", (1996, 2, 17), IT, "Monterrey"),
    ("Juana", "Peña Rodríguez", "Recepcionista", (1974, 9, 9), HR, "Matriz"),
    ("Karla", "Sepúlveda Chapa", "Reclutadora", (1993, 7, 31), HR, "Monterrey"),
    ("Laura", "Hernández Olivares", "Trabajadora social", (1980, 10, 24), HR, "Matriz"),
    ("Luis Fernando", "Cárdenas Ayala", "Administrador de servidores", (1987, 3, 13), IT, "Matriz"),
    ("Marcela", "Osuna Beltrán", "Asesora externa", (1976, 12, 5), None, "Monterrey"),
    ("Martha", "Rocha Yáñez", "Especialista en clima laboral", (1985, 8, 19), HR, "Monterrey"),
    ("Miguel Ángel", "Reyna Castillo", "Soporte técnico", (1992, 1, 1), IT, "Matriz"),
    ("Norma", "Guerra Alanís", "Auxiliar de recursos humanos", (1990, 5, 28), HR, "Matriz"),
    ("Óscar", "Tijerina Solís", "Técnico de campo", (1983, 2, 10), IT, None),
    ("Patricia", "Zúñiga Barrera", "Analista de prestaciones", (1994, 6, 23), HR, "Monterrey"),
    ("Raúl", "Flores Espinoza", "Desarrollador de aplicaciones", (1988, 11, 3), IT, "Matriz"),
    ("Sofía", "López Cantú", "Practicante de recursos humanos", (1996, 12, 31), HR, "Monterrey"),
    ("Verónica", "Maldonado Ruiz", "Médica de empresa", (1978, 4, 18), HR, "Matriz"),
    ("Víctor Manuel", "Esparza Gutiérrez", "Analista de procesos", (1986, 7, 21), IT, "Monterrey"),
    ("Ximena", "Alvarado Prieto", "Analista de nómina", (1991, 9, 12), HR, "Matriz"),
)

# Cuentas para el catálogo de usuarios (006 FR-035): número de empleado → roles además de
# Empleado, hace cuántos días entró (`None`: nunca) y si está activa. El usuario es el buzón del
# correo del empleado. Ninguna lleva TI: `ti` es la única cuenta con consola.
DEV_EXTRA_PASSWORD = "Dev-Cuenta-1234"
DEV_EXTRA_ACCOUNTS = {
    "E-0101": ((), 0, True),
    "E-0102": ((), 1, True),
    "E-0103": ((), 2, True),  # Ana María López
    "E-0104": ((), None, True),
    "E-0105": (("RH",), 3, True),
    "E-0106": (("Jefe",), 4, True),
    "E-0107": ((), None, True),
    "E-0108": (("Jefe", "RH"), 1, True),
    "E-0109": ((), 6, True),
    "E-0110": ((), None, True),
    "E-0111": (("Jefe",), 8, True),
    "E-0112": (("RH",), 12, True),
    "E-0113": ((), 15, True),  # Fernando López
    "E-0114": ((), None, True),
    "E-0115": ((), 21, True),
    "E-0116": ((), 30, True),  # nombre muy largo
    "E-0117": ((), None, True),
    "E-0118": ((), 90, False),  # desactivada con empleado activo: TI puede activarla
    "E-0127": ((), 45, True),  # sin departamento
    "E-0131": ((), None, True),  # sin sucursal
    "E-0134": ((), 5, True),  # Sofía López
    "E-0137": ((), 200, False),  # empleado dado de baja
}
# Cuenta técnica, sin empleado.
DEV_TECHNICAL_ACCOUNT = {
    "username": "respaldos",
    "first_name": "Respaldos",
    "last_name": "Automáticos",
}


# Expedientes ficticios (007 FR-038), por número de empleado; los demás quedan pendientes.
DEV_COMPLETE = ("E-0101", "E-0102")  # Adriana Cantú y Alberto Garza
DEV_HALF = "E-0103"  # Ana María López
DEV_EQUIPPED = "E-0106"  # Carlos Eduardo Ramírez
DEV_NOTHING_REQUESTED = "E-0127"  # Marcela Osuna
DEV_DEACTIVATED = "E-0137"  # Ximena Alvarado
DEV_LAPTOP, DEV_PHONE = "Computadora / laptop", "Celular"
DEV_RECORDS_SUMMARY = (
    "Expedientes ficticios: completos Adriana Cantú y Alberto Garza; a medias Ana María López; "
    "con equipos Carlos Eduardo Ramírez; de baja con archivos Ximena Alvarado; {empty}los demás, "
    "pendientes."
)


@cache  # cada muestra se genera una sola vez
def _sample(file_format, title="Documento escaneado", *, pages=1, size=None):
    if file_format == "PDF":
        return samples.pdf(title, pages=pages)
    make = samples.jpg if file_format == "JPG" else samples.png
    return make(title, size=size)


def _scan(file_format, title, pages=1):
    """Un documento escaneado: las imágenes, una muy ancha y otra muy alta, para el visor."""
    if file_format == "PDF":
        return _sample("PDF", title, pages=pages)
    return _sample(file_format, size=(1600, 600) if file_format == "JPG" else (600, 1600))


def _photo(file_format):
    return _sample(file_format, "Foto personal", size=(480, 640))


def _mailbox(first_name, last_name):
    """Nombre y primer apellido, sin acentos y separados por puntos."""
    return slugify(f"{first_name} {last_name.split()[0]}").replace("-", ".")


class Command(BaseCommand):
    help = "Crea organización, empleados y usuarios de prueba (solo con DEBUG activo)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "seed_dev solo se ejecuta con DEBUG activo; no se tocó ninguna cuenta."
            )
        # Se escribe sin los servicios: son datos ficticios sin un actor que auditar.
        # Lo que ya existe se reutiliza tal como está; solo se completa lo que falta.
        self._written = []
        try:
            lines = self._seed()
        except BaseException:
            # La transacción deshace las filas, pero no los archivos ya escritos.
            for name in self._written:
                private_storage().delete(name)
            raise
        for line in lines:
            self.stdout.write(line)

    def _seed(self):
        with transaction.atomic():
            departments = {
                name: Department.objects.get_or_create(
                    name__iexact=name,
                    defaults={"name": name, "receives_tickets": receives_tickets},
                )[0]
                for name, receives_tickets in DEV_DEPARTMENTS.items()
            }
            branches = {
                name: Branch.objects.get_or_create(name__iexact=name, defaults={"name": name})[0]
                for name in DEV_BRANCHES
            }
            lines, employees, manager = [], {}, None
            for account in DEV_ACCOUNTS:
                employee = self._employee(
                    account["employee"],
                    department=departments[account["department"]],
                    branch=branches[account["branch"]],
                    manager=manager,
                )
                # La primera cuenta (TI) es la jefa directa de las siguientes.
                manager = manager or employee
                lines.append(self._account(account, employee))
                employees[account["employee"]["employee_number"]] = employee
            directory = self._directory(departments, branches)
            extra = self._extra_accounts(directory)
            employees |= {number: employee for number, (employee, _) in directory.items()}
            lines.append(self._records(employees))
            lines.append(extra)
        return lines

    def _directory(self, departments, branches):
        """Crea los empleados que falten y devuelve, por número, su empleado y su buzón."""
        directory = {}
        for index, row in enumerate(DEV_DIRECTORY, start=1):
            first_name, last_name, position, birth_date, department, branch = row
            mailbox = _mailbox(first_name, last_name)
            number = f"E-{100 + index:04d}"
            data = {
                "employee_number": number,
                "email": f"{mailbox}@dev.local",
                "first_name": first_name,
                "last_name": last_name,
                "position": position,
                "phone": f"8100000{100 + index}",
                "birth_date": datetime.date(*birth_date),
                "hire_date": datetime.date(2015 + index % 10, 1 + index % 12, 1 + index % 28),
                "is_active": index < len(DEV_DIRECTORY),
            }
            employee = self._employee(
                data, department=departments.get(department), branch=branches.get(branch)
            )
            directory[number] = (employee, mailbox)
        return directory

    def _extra_accounts(self, directory):
        """Crea las cuentas de prueba que falten y devuelve el renglón que las resume."""
        # Todas comparten contraseña: el hash se calcula una sola vez, que es lo lento.
        password = make_password(DEV_EXTRA_PASSWORD)
        new = 0
        for number, (roles, days_ago, is_active) in DEV_EXTRA_ACCOUNTS.items():
            employee, mailbox = directory[number]
            last_login = None
            if days_ago is not None:
                last_login = timezone.now() - datetime.timedelta(days=days_ago, hours=1)
            new += self._extra_account(
                employee,
                roles,
                username=mailbox,
                password=password,
                is_active=is_active,
                last_login=last_login,
            )
        new += self._extra_account(None, (), password=password, **DEV_TECHNICAL_ACCOUNT)
        total = len(DEV_EXTRA_ACCOUNTS) + 1
        return (
            f"{total} cuentas más (usuario: el correo sin @dev.local, y respaldos)  "
            f"contraseña: {DEV_EXTRA_PASSWORD}  nuevas: {new}"
        )

    def _extra_account(self, employee, roles, **data):
        """Crea la cuenta solo si no existe y su empleado no tiene otra; dice si la creó.

        Lo que TI haya cambiado después (estado, roles o vínculo) no se vuelve a tocar.
        """
        taken = employee is not None and employee.user_id is not None
        if taken or User.objects.filter(username=data["username"]).exists():
            return False
        user = User.objects.create(**data)
        if employee is not None:
            employee.user = user
            employee.save(update_fields=["user"])
        self._add_roles(user, {"Empleado", *roles})
        return True

    def _employee(self, data, **relations):
        """El empleado por número o, si TI ya lo capturó con otro, por correo."""
        existing = (
            Employee.objects.filter(employee_number=data["employee_number"]).first()
            or Employee.objects.filter(email=data["email"]).first()
        )
        return existing or Employee.objects.create(**data, **relations)

    def _account(self, account, employee):
        """Crea la cuenta si falta, la vincula, le da los roles que falten y devuelve su renglón."""
        username, password = account["username"], account["password"]
        user = User.objects.filter(username=username).first()
        state = "ya existía"
        if user is None:
            user = User.objects.create_user(username, password)
            state = "creada"
        linked = Employee.objects.filter(user=user).first()
        if linked is None and employee.user_id is None:
            employee.user = user
            employee.save(update_fields=["user"])
            linked = employee
        if linked is None:
            detail = f"sin vincular: {employee.employee_number} ya tiene otro usuario"
        else:
            detail = f"{linked.employee_number}  {linked.email}"
        roles = ", ".join(self._add_roles(user, account["roles"]))
        return f"{username}  {password}  ({state})  {detail}  roles: {roles}"

    def _records(self, employees):
        """Pide los documentos a quien no tenga solicitudes y llena los expedientes de muestra."""
        types = list(DocumentType.objects.filter(checked_by_default=True, is_active=True))
        if not types:
            return "Expedientes ficticios: no hay catálogo de documentos; no se creó ninguno."
        self._request_defaults(employees, types)
        self._uploader = User.objects.filter(username="rh").first()
        self._uploads = []
        for number, photos in zip(DEV_COMPLETE, ("JPG", "PNG"), strict=True):
            self._complete_record(employees[number], photos)
        self._half_record(employees[DEV_HALF])
        self._equipped_record(employees[DEV_EQUIPPED])
        left = self._untouched(employees[DEV_DEACTIVATED])
        for request in [r for r in left if r.document_type.key != DocumentType.PHOTO_KEY][:4]:
            self._upload(request, "PDF", _sample("PDF", request.document_type.name))
        self._laptop_template()
        self._save_uploads()
        # En una base sembrada antes de la 007, la migración ya se los había pedido.
        nothing = employees[DEV_NOTHING_REQUESTED].document_requests.filter(is_requested=True)
        empty = "" if nothing.exists() else "sin documentos solicitados Marcela Osuna; "
        return DEV_RECORDS_SUMMARY.format(empty=empty)

    def _request_defaults(self, employees, types):
        """Lo mismo que recibe quien se registra (FR-037); con solicitudes, no se toca nada."""
        asked = set(DocumentRequest.objects.values_list("employee_id", flat=True))
        DocumentRequest.objects.bulk_create(
            DocumentRequest(
                employee=employee,
                document_type=kind,
                # Un expediente sin nada solicitado, para ver la lista vacía.
                is_requested=number != DEV_NOTHING_REQUESTED,
            )
            for number, employee in employees.items()
            if employee.pk not in asked
            for kind in types
        )

    def _has_files(self, employee):
        requests = DocumentRequest.objects.filter(employee=employee)
        return requests.exclude(current_file=None, previous_file=None).exists()

    def _untouched(self, employee):
        """Lo que se ve de un expediente que nunca ha tenido un archivo; si ya tuvo, nada.

        Así, repetir el comando no repone lo que alguien haya eliminado o cambiado.
        """
        if self._has_files(employee):
            return []
        requests = DocumentRequest.objects.filter(
            employee=employee, is_requested=True, document_type__is_active=True
        )
        return list(
            requests.select_related("document_type").order_by(
                "document_type__position", "document_type__name"
            )
        )

    def _complete_record(self, employee, photo_format):
        for request in self._untouched(employee):
            if request.document_type.key == DocumentType.PHOTO_KEY:
                self._upload(request, photo_format, _photo(photo_format))
            else:
                self._upload(request, "PDF", _sample("PDF", request.document_type.name))

    def _half_record(self, employee):
        """Uno sí y uno no, en los tres formatos; el primero, además, con versión anterior."""
        for index, request in enumerate(self._untouched(employee)[::2]):
            kind = request.document_type
            if kind.key == DocumentType.PHOTO_KEY:
                self._upload(request, "JPG", _photo("JPG"))
                continue
            file_format = ("PDF", "JPG", "PNG")[index % 3]
            previous = None
            if index == 0:
                previous = ("PDF", _sample("PDF", f"{kind.name} (versión anterior)"))
            data = _scan(file_format, kind.name, pages=3 if index == 0 else 1)
            self._upload(request, file_format, data, previous=previous)

    def _equipped_record(self, employee):
        """La laptop con su responsiva firmada y el celular con la suya pendiente."""
        if self._has_files(employee):
            return
        for name in (DEV_LAPTOP, DEV_PHONE):
            kind = EquipmentType.objects.filter(name__iexact=name, is_active=True).first()
            if kind is None:
                continue
            request, _ = DocumentRequest.objects.get_or_create(
                employee=employee, equipment_type=kind
            )
            if name == DEV_LAPTOP and request.is_requested:
                signed = _sample("PDF", f"{kind.responsive_name} (firmada)", pages=2)
                self._upload(request, "PDF", signed)

    def _upload(self, request, file_format, data, *, previous=None):
        """Escribe en disco lo de una solicitud; sus filas se guardan juntas al final."""
        # Fechas repartidas en el último año; la versión anterior, unos meses antes.
        days = 3 + 11 * len(self._written) % 360
        current = self._file(file_format, data, days)
        self._uploads.append((request, current, previous and self._file(*previous, days + 90)))

    def _file(self, file_format, data, days):
        """Un archivo propio para una sola solicitud, ya en disco y aún sin fila."""
        stored = StoredFile(
            format=file_format,
            size=len(data),
            uploaded_by=self._uploader,
            uploaded_at=timezone.now() - datetime.timedelta(days=days, hours=2),
        )
        stored.file.save("ficticio", ContentFile(data), save=False)
        self._written.append(stored.file.name)
        return stored

    def _save_uploads(self):
        files = [file for _, *pair in self._uploads for file in pair if file]
        StoredFile.objects.bulk_create(files)
        # MySQL no devuelve los ids al insertar en bloque: se buscan por su nombre en disco.
        names = [file.file.name for file in files]
        ids = dict(StoredFile.objects.filter(file__in=names).values_list("file", "pk"))
        for request, current, previous in self._uploads:
            request.current_file_id = ids[current.file.name]
            request.previous_file_id = ids[previous.file.name] if previous else None
        requests = [request for request, _, _ in self._uploads]
        DocumentRequest.objects.bulk_update(requests, ["current_file", "previous_file"])

    def _laptop_template(self):
        """Una plantilla con campos para probar la responsiva, solo si la laptop no tiene."""
        laptop = EquipmentType.objects.filter(name__iexact=DEV_LAPTOP).first()
        if laptop is None or laptop.template:
            return
        data = samples.template(title=laptop.responsive_name)
        laptop.template.save("plantilla.pdf", ContentFile(data), save=False)
        self._written.append(laptop.template.name)
        laptop.template_uploaded_at = timezone.now() - datetime.timedelta(days=40)
        laptop.template_uploaded_by = self._uploader
        laptop.save(update_fields=["template", "template_uploaded_at", "template_uploaded_by"])

    def _add_roles(self, user, names):
        """Agrega los roles que falten sin quitar ninguno; devuelve los nombres de todos."""
        current = set(roles_of(user))
        wanted = current | set(Role.objects.filter(name__in=names))
        if wanted != current:
            set_user_roles(user, wanted)
        return sorted(role.name for role in wanted)
