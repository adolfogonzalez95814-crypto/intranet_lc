import datetime

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import User
from apps.employees.models import Employee
from apps.org.models import Branch, Department

# Datos ficticios solo de desarrollo; el comando se niega a correr con DEBUG apagado.
DEV_ACCOUNTS = (
    {
        "username": "ti",
        "password": "Dev-Ti-1234",
        "flags": {"is_staff": True, "is_superuser": True},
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
        "department": "Sistemas",
        "branch": "Matriz",
    },
    {
        "username": "empleado",
        "password": "Dev-Empleado-1234",
        "flags": {},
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
        "department": "Recursos Humanos",
        "branch": "Monterrey",
    },
)
# Nombre del departamento → recibe tickets.
DEV_DEPARTMENTS = {"Sistemas": True, "Recursos Humanos": False}
DEV_BRANCHES = ("Matriz", "Monterrey")


class Command(BaseCommand):
    help = "Crea organización, empleados y usuarios de prueba (solo con DEBUG activo)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "seed_dev solo se ejecuta con DEBUG activo; no se tocó ninguna cuenta."
            )
        # Se escribe sin los servicios: son datos ficticios sin un actor que auditar.
        # Lo que ya existe se reutiliza tal como está; solo se completa lo que falta.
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
            lines, manager = [], None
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
        for line in lines:
            self.stdout.write(line)

    def _employee(self, data, **relations):
        """El empleado por número o, si TI ya lo capturó con otro, por correo."""
        existing = (
            Employee.objects.filter(employee_number=data["employee_number"]).first()
            or Employee.objects.filter(email=data["email"]).first()
        )
        return existing or Employee.objects.create(**data, **relations)

    def _account(self, account, employee):
        """Crea la cuenta si falta, la vincula si ambos están libres y devuelve su renglón."""
        username, password = account["username"], account["password"]
        user = User.objects.filter(username=username).first()
        state = "ya existía"
        if user is None:
            user = User.objects.create_user(username, password, **account["flags"])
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
        return f"{username}  {password}  ({state})  {detail}"
