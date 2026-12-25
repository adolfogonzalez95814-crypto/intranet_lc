"""Utilidades compartidas por las pruebas de la pantalla del directorio."""

from datetime import date
from html.parser import HTMLParser

from django.urls import reverse

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.authz.models import Role
from apps.authz.services import set_user_roles
from apps.employees.models import Employee

PASSWORD = "clave-Segura-123"
HX = {"HX-Request": "true"}
VOID_TAGS = {"br", "hr", "img", "input", "link", "meta"}


class Node:
    def __init__(self, tag, attrs):
        self.tag = tag
        self.attrs = attrs
        self.children = []

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()

    def all(self, ui):
        return [n for n in self.walk() if n.attrs.get("data-ui") == ui]

    def one(self, ui):
        (node,) = self.all(ui)
        return node

    def by_tag(self, tag):
        return [n for n in self.walk() if n.tag == tag]

    def _text(self, skip):
        classes = set(self.attrs.get("class", "").split())
        if classes & skip:
            return ""
        return " ".join(c if isinstance(c, str) else c._text(skip) for c in self.children)

    @property
    def text(self):
        """Lo que se ve: sin las ligaduras de los íconos ni el texto solo para lectores."""
        return " ".join(self._text({"material-symbols-outlined", "visually-hidden"}).split())

    @property
    def spoken(self):
        """Lo que lee un lector de pantalla (los íconos van con `aria-hidden`)."""
        return " ".join(self._text({"material-symbols-outlined"}).split())


class Tree(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.root = Node("", {})
        self.stack = [self.root]
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs))
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def account(username, *roles):
    user = User.objects.create_user(username, password=PASSWORD)
    set_user_roles(user, Role.objects.filter(name__in=roles))
    return user


def employee(number, first_name="Ana", last_name="Prueba", **extra):
    data = {
        "position": "Puesto",
        "email": f"e{number}@empresa.test",
        "phone": "555",
        "birth_date": date(1990, 1, 1),
        "hire_date": date(2020, 1, 1),
    }
    data.update(extra)
    return Employee.objects.create(
        employee_number=f"E-{number}", first_name=first_name, last_name=last_name, **data
    )


def get_directory(client, user, query="", **headers):
    client.force_login(user)
    return client.get(reverse("employees:directory") + query, headers=headers)


def page_of(response):
    assert response.status_code == 200
    return Tree(response.content.decode()).root


def card_names(page):
    return [card.one("card-name").text for card in page.all("employee-card")]


# --- ventanas de alta y edición ---


def date_data(name, day, month, year):
    return {f"{name}_day": str(day), f"{name}_month": str(month), f"{name}_year": str(year)}


def window(response):
    assert response.status_code == 200
    content = response.content.decode()
    assert "<html" not in content
    return Tree(content).root


def by_id(page, id_):
    (node,) = [n for n in page.walk() if n.attrs.get("id") == id_]
    return node


def icons(node):
    return [
        " ".join(n.children).strip()
        for n in node.walk()
        if "material-symbols-outlined" in n.attrs.get("class", "")
    ]


def errors_by_field(page):
    """{id del contenedor de error: mensajes}."""
    result = {}
    for node in page.walk():
        if node.attrs.get("id", "").endswith("_error"):
            result[node.attrs["id"].removeprefix("id_").removesuffix("_error")] = [
                e.text for e in node.all("field-error")
            ]
    assert len(page.all("field-error")) == sum(map(len, result.values()))
    return result


def value_of(page, name):
    return by_id(page, f"id_{name}").attrs.get("value")


def chosen(page, id_):
    return [o.attrs["value"] for o in by_id(page, id_).by_tag("option") if "selected" in o.attrs]


def denials():
    return AuditLog.objects.filter(result="DENY")


def refreshers(page):
    return [n for n in page.walk() if "employees-changed" in n.attrs.get("hx-trigger", "")]


def filled(page):
    """Lo que enviaría el navegador al guardar la ventana tal como se abrió."""
    data = {}
    form = page.one("employee-form")
    for node in form.by_tag("input"):
        if node.attrs["name"] != "csrfmiddlewaretoken":
            data[node.attrs["name"]] = node.attrs.get("value", "")
    for node in form.by_tag("select"):
        data[node.attrs["name"]] = "".join(chosen(form, node.attrs["id"]))
    return data


def stored(person):
    return Employee.objects.values().get(pk=person.pk)


def assert_saved(response, text, level="success"):
    """La ventana guardó: aviso, lista que se vuelve a pedir y ventana cerrada."""
    assert response.status_code == 200
    assert response["HX-Reswap"] == "none"
    assert response["HX-Trigger-After-Swap"] == "employees-changed, modal-close"
    assert " ".join(response.content.decode().split()) == (
        '<div id="messages" class="messages" data-ui="messages" role="status"'
        f' hx-swap-oob="innerHTML"> <div class="alert alert-{level}">{text}</div> </div>'
    )
