"""Utilidades compartidas por las pruebas de la pantalla "Usuarios en sistema" (006)."""

from django.urls import reverse

from apps.accounts import services
from apps.accounts.models import User
from apps.authz.models import Role
from apps.authz.selectors import roles_of
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.employees.tests.helpers import PASSWORD, employee


def account(username, *roles, **extra):
    user = User.objects.create_user(username, password=PASSWORD, **extra)
    # Uno por uno: un nombre mal escrito debe fallar, no dejar la cuenta sin ese rol.
    set_user_roles(user, [Role.objects.get(name=name) for name in roles])
    return user


def shown(target):
    """Lo que mostraría ahora la ventana de edición: estado visto, datos del formulario y roles."""
    stored = User.objects.get(pk=target.pk)
    person = Employee.objects.filter(user=stored).first()
    roles = list(roles_of(stored).exclude(system_key=Role.BASE))
    data = {
        "username": stored.username,
        "employee": person,
        "first_name": stored.first_name,
        "last_name": stored.last_name,
    }
    return services.edit_state(stored, person, roles), data, roles


def save_window(actor, target, window=None, roles=None, **changes):
    """Guarda la ventana abierta en `window` (o recién abierta) con esos cambios."""
    seen, data, shown_roles = window or shown(target)
    roles = shown_roles if roles is None else roles
    return services.update_account(actor, target, data | changes, roles, seen)


def linked(username, number, *roles, **data):
    """Cuenta con su empleado."""
    user = account(username, *roles)
    employee(number, user=user, **data)
    return user


def get_users(client, user, query="", **headers):
    client.force_login(user)
    return client.get(reverse("users:directory") + query, headers=headers)


def usernames(page):
    return [card.one("card-username").text for card in page.all("user-card")]


def card_of(page, username):
    (card,) = [c for c in page.all("user-card") if c.one("card-username").text == username]
    return card


def tabs(page):
    """Las pestañas de la barra, en su orden."""
    bar = page.one("directory-tabs")
    return [node for node in bar.children if not isinstance(node, str)]


def counted(queries, table):
    """Las consultas que cuentan filas de `table`."""
    return [q["sql"] for q in queries if "COUNT(" in q["sql"] and f"FROM `{table}`" in q["sql"]]
