from django.db.models import Q

from apps.authz.authorize import authorize
from apps.authz.scope_filter import scope_filter

from .models import Employee

SEARCH_FIELDS = ("first_name", "last_name", "position", "email")


def visible_employees(user):
    """Empleados que `user` puede ver. Es la única puerta de lectura del directorio.

    Con los roles iniciales, `authorize("employees.view", dado_de_baja)` responde que sí a
    cualquiera: que los dados de baja no se vean sin `employees.manage` depende solo de aquí.
    """
    employees = Employee.objects.filter(scope_filter(user, "employees.view", "employee"))
    if not authorize(user, "employees.manage"):
        employees = employees.filter(is_active=True)
    return employees


def directory(user, *, q="", branch=None, department=None, active=True):
    """Empleados del directorio, activos o dados de baja, con la búsqueda y los filtros (todos se
    cumplen). Sin `employees.manage`, `active=False` no devuelve a nadie."""
    employees = visible_employees(user).filter(is_active=active)
    # Por palabras, para que "Ana López" encuentre a "Ana María López Pérez". Mayúsculas y
    # acentos los ignora la intercalación de MySQL.
    for word in q.split():
        matches = Q()
        for field in SEARCH_FIELDS:
            matches |= Q(**{f"{field}__icontains": word})
        employees = employees.filter(matches)
    if branch is not None:
        employees = employees.filter(branch=branch)
    if department is not None:
        employees = employees.filter(department=department)
    # `pk` evita que dos homónimos se repitan o falten entre páginas.
    return employees.select_related("department", "branch").order_by(
        "first_name", "last_name", "pk"
    )


def lock_employees(pks):
    """Bloquea a los empleados indicados y los devuelve como `{id: empleado}`, leídos de la BD.

    Siempre en orden de id y después de las cuentas, por lo mismo que `accounts.lock_accounts`.
    Solo dentro de una transacción.
    """
    pks = {pk for pk in pks if pk is not None}
    rows = Employee.objects.select_for_update().filter(pk__in=pks).order_by("pk")
    return {row.pk: row for row in rows}


def manager_chain_ids(employee):
    """Ids desde `employee` hacia arriba por jefe directo (él mismo primero).

    Se corta si se repite un id, así un ciclo ya guardado no cuelga el recorrido.
    """
    chain = []
    current_id = employee.pk if employee is not None else None
    while current_id is not None and current_id not in chain:
        chain.append(current_id)
        manager_ids = Employee.objects.filter(pk=current_id).values_list("manager_id", flat=True)
        current_id = manager_ids.first()
    return chain


def active_subordinates_count(employee):
    """Cuántas personas activas tienen a `employee` como jefe directo (005 FR-018)."""
    return Employee.objects.filter(manager=employee, is_active=True).count()


def managers_with_subordinates():
    """Empleados que son jefe directo de al menos otro empleado."""
    return Employee.objects.filter(subordinates__isnull=False).distinct()


def assignable_managers(employee=None):
    """Jefes que se ofrecen a `employee`: los activos y, al editar, el actual aunque esté dado de
    baja; nunca él mismo (005 FR-013). Ordenados como el directorio."""
    condition = Q(is_active=True)
    if employee is not None and employee.manager_id is not None:
        condition |= Q(pk=employee.manager_id)
    managers = Employee.objects.filter(condition)
    if employee is not None and employee.pk is not None:
        managers = managers.exclude(pk=employee.pk)
    return managers.order_by("first_name", "last_name", "pk")


def linkable_employees(user=None):
    """Empleados que se pueden vincular a `user`: los activos sin usuario y, al editar, el actual
    aunque esté dado de baja (003 FR-016; 005 FR-025). Ordenados por apellidos y nombre."""
    available = Q(user__isnull=True, is_active=True)
    if user is not None and user.pk is not None:
        available |= Q(user=user)
    return Employee.objects.filter(available).order_by("last_name", "first_name")
