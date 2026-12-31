"""Utilidades compartidas por las pruebas de la pantalla "Usuarios en sistema" (006)."""

from django.contrib.admin.models import LogEntry
from django.contrib.sessions.models import Session
from django.urls import reverse

from apps.accounts import services
from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.authz.models import Role
from apps.authz.selectors import roles_of
from apps.authz.services import set_user_roles
from apps.employees.models import Employee
from apps.employees.tests.helpers import PASSWORD, chosen, employee, icons, window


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


def assert_password_window(response, title, username):
    """La ventana muestra la contraseña una vez y solo se cierra con "Listo"; la devuelve."""
    page = window(response)
    assert "no-store" in response["Cache-Control"]
    assert response["HX-Trigger-After-Swap"] == "users-changed"
    for header in ("HX-Trigger", "HX-Reswap", "HX-Redirect"):
        assert header not in response.headers
    content = page.one("user-password")
    assert "data-keep-open" in content.attrs
    header = content.one("modal-header")
    assert header.one("modal-title").text == title
    assert header.one("modal-title").attrs["id"] == "modal-title"
    assert header.one("modal-description").text == "Entregue estos datos a la persona."
    assert icons(header) == ["key"]
    assert page.all("modal-close") == []
    assert not [n for n in page.walk() if "data-bs-dismiss" in n.attrs]
    assert content.one("password-username").text == username
    assert content.one("password-notice").text == (
        "Se muestra una sola vez; entréguela a la persona de forma segura."
    )
    (button,) = content.one("modal-footer").by_tag("button")
    assert button.text == "Listo"
    assert button.attrs["type"] == "button"
    assert button.attrs["data-ui"] == "modal-submit"
    assert "data-modal-done" in button.attrs and "autofocus" in button.attrs
    password = content.one("password-value").text
    assert len(password) >= 12
    return password


def assert_password_not_leaked(password, client, caplog, *, responses=()):
    """La contraseña no quedó guardada, registrada ni vuelve en `responses` (006 FR-021)."""
    stored = {
        "audit_log": list(AuditLog.objects.values()),
        "django_admin_log": list(LogEntry.objects.values()),
        "sessions": [s.get_decoded() for s in Session.objects.all()],
        "session": dict(client.session),
        "users": list(User.objects.values()),
        "cookies": {name: c.value for name, c in client.cookies.items()},
        "logs": [caplog.text, *(str(record.__dict__) for record in caplog.records)],
    }
    for name, value in stored.items():
        assert password not in str(value), name
    assert "messages" not in client.cookies
    assert "_messages" not in client.session
    for response in responses:
        assert password not in response.content.decode()
        assert password not in str(response.headers)


def window_data(page):
    """Lo que enviaría el navegador al guardar la ventana tal como está dibujada.

    Los controles deshabilitados y las casillas sin marcar no viajan.
    """
    form = page.one("user-form")
    data = {}
    for node in form.by_tag("input"):
        name = node.attrs["name"]
        if name == "csrfmiddlewaretoken" or "disabled" in node.attrs:
            continue
        if node.attrs.get("type") == "checkbox":
            if "checked" in node.attrs:
                data.setdefault(name, []).append(node.attrs["value"])
        else:
            data[name] = node.attrs.get("value", "")
    for node in form.by_tag("select"):
        if "disabled" not in node.attrs:
            first = node.by_tag("option")[0].attrs["value"]
            data[node.attrs["name"]] = (chosen(form, node.attrs["id"]) or [first])[0]
    return data


def assert_saved(response, text="Cambios guardados.", level="success"):
    """La ventana guardó: aviso, lista que se vuelve a pedir y ventana cerrada."""
    assert response.status_code == 200
    assert response["HX-Reswap"] == "none"
    assert response["HX-Trigger-After-Swap"] == "users-changed, modal-close"
    assert " ".join(response.content.decode().split()) == (
        '<div id="messages" class="messages" data-ui="messages" role="status"'
        f' hx-swap-oob="innerHTML"> <div class="alert alert-{level}">{text}</div> </div>'
    )
