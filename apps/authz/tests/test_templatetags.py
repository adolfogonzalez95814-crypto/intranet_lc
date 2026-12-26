"""`{% if_can %}`: solo oculta; la protección real está en la vista (FR-014)."""

import pytest
from django.db import connection
from django.template import Context, Template, TemplateSyntaxError
from django.template.loader_tags import BlockNode
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext

from apps.employees.models import Employee

pytestmark = [pytest.mark.django_db, pytest.mark.urls("tests.urls_authz")]


def render(source, person, **context):
    request = RequestFactory().get("/")
    request.user = person
    template = Template("{% load authz %}" + source)
    return template.render(Context({"request": request, **context}))


@pytest.mark.parametrize("who, expected", [("rh", "sí"), ("luis", "no")])
def test_without_record_with_else(org, who, expected):
    source = '{% if_can "module.rh.access" %}sí{% else %}no{% endif_can %}'
    assert render(source, org.users[who]) == expected


@pytest.mark.parametrize("who, expected", [("rh", "no"), ("ti", "sí")])
def test_a_rule_without_type_hides_without_a_record(org, only_it, who, expected):
    only_it("module.rh.access")
    source = '{% if_can "module.rh.access" %}sí{% else %}no{% endif_can %}'
    assert render(source, org.users[who]) == expected


@pytest.mark.parametrize("who, expected", [("rh", "sí"), ("luis", "")])
def test_without_record_without_else(org, who, expected):
    source = '{% if_can "module.rh.access" %}sí{% endif_can %}'
    assert render(source, org.users[who]) == expected


@pytest.mark.usefixtures("base_role_004")
@pytest.mark.parametrize("record, expected", [("luis", "sí"), ("ana", "no")])
def test_with_record(org, record, expected):
    source = '{% if_can "employees.view" record %}sí{% else %}no{% endif_can %}'
    found = render(source, org.users["luis"], record=org.employees[record])
    assert found == expected


@pytest.mark.usefixtures("base_role_004")
@pytest.mark.parametrize("record, expected", [("luis", "sí"), ("ana", "")])
def test_with_record_without_else(org, record, expected):
    source = '{% if_can "employees.view" record %}sí{% endif_can %}'
    assert render(source, org.users["luis"], record=org.employees[record]) == expected


@pytest.mark.parametrize("context", [{}, {"record": None}])
def test_a_missing_record_hides_instead_of_asking_in_general(org, context):
    # Sin registro `luis` tiene `employees.view`; con uno que no llegó no se muestra nada.
    source = '{% if_can "employees.view" record %}sí{% else %}no{% endif_can %}'
    assert render(source, org.users["luis"], **context) == "no"


def test_the_person_is_the_one_of_the_request_not_a_context_variable(org):
    source = '{% if_can "users.view" %}sí{% else %}no{% endif_can %}'
    assert render(source, org.users["luis"], user=org.users["ti"]) == "no"


def test_without_request_nothing_is_shown(db):
    source = '{% load authz %}{% if_can "users.view" %}sí{% else %}no{% endif_can %}'
    assert Template(source).render(Context()) == "no"


@pytest.mark.parametrize("tag", ["if_can", 'if_can "users.view" record otro'])
def test_wrong_arguments_fail_when_the_template_is_loaded(tag):
    with pytest.raises(TemplateSyntaxError, match="if_can"):
        Template("{% load authz %}{% " + tag + " %}{% endif_can %}")


@pytest.mark.usefixtures("base_role_004")
def test_hidden_action_is_denied_when_sent_directly(client, org):
    client.force_login(org.users["luis"])
    pk = org.employees["ana"].pk
    page = client.get(f"/panel/{pk}/").content.decode()
    assert "[sin menu]" in page and "[no ver]" in page
    assert "[cuentas]" not in page and "Cambiar" not in page
    assert client.post(f"/escritura/{pk}/", {"phone": "999"}).status_code == 403
    assert Employee.objects.get(pk=pk).phone == "555"


def test_allowed_actions_are_shown(client, org):
    client.force_login(org.users["rh"])
    page = client.get(f"/panel/{org.employees['ana'].pk}/").content.decode()
    assert "[menu]" in page and "[ver]" in page and "<button>Cambiar</button>" in page
    assert "[cuentas]" not in page


def test_view_and_template_share_the_two_queries(client, org):
    client.force_login(org.users["rh"])
    with CaptureQueriesContext(connection) as plain:
        client.get("/sin-permisos/")
    # El panel trae además el registro: sesión, usuario, dos de permisos y una del empleado.
    with CaptureQueriesContext(connection) as panel:
        client.get(f"/panel/{org.employees['ana'].pk}/")
    assert len(panel) == len(plain) + 1


@pytest.mark.parametrize("who", ["rh", "boss_a", "luis"])
def test_an_account_without_employee_hides(org, who):
    # Django resuelve la relación uno a uno que falta como "" y no como None.
    source = '{% if_can "employees.view" account.employee %}sí{% else %}no{% endif_can %}'
    assert render(source, org.users[who], account=org.users["technical"]) == "no"


def test_blocks_inside_the_tag_are_found_by_template_inheritance():
    template = Template(
        "{% load authz %}{% if_can 'users.view' %}{% block a %}{% endblock %}"
        "{% else %}{% block b %}{% endblock %}{% endif_can %}"
    )
    blocks = template.nodelist.get_nodes_by_type(BlockNode)
    assert [block.name for block in blocks] == ["a", "b"]
