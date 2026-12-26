"""Utilidades compartidas por las pruebas de la pantalla "Usuarios en sistema" (006)."""

from django.urls import reverse

from apps.accounts.models import User
from apps.authz.models import Role
from apps.authz.services import set_user_roles
from apps.employees.tests.helpers import PASSWORD, employee


def account(username, *roles, **extra):
    user = User.objects.create_user(username, password=PASSWORD, **extra)
    # Uno por uno: un nombre mal escrito debe fallar, no dejar la cuenta sin ese rol.
    set_user_roles(user, [Role.objects.get(name=name) for name in roles])
    return user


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
