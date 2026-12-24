import pytest
from django.contrib.auth import get_user_model

from apps.audit.models import AuditLog
from apps.org.models import Department

pytestmark = pytest.mark.django_db

ADD = "/admin/org/department/add/"
LIST = "/admin/org/department/"


@pytest.fixture
def ti_client(client):
    user = get_user_model().objects.create_superuser("ti", "clave-Segura-123")
    client.force_login(user)
    return client


def test_add_department_appears_in_list_without_receives_tickets(ti_client):
    response = ti_client.post(ADD, {"name": "Finanzas"}, follow=True)
    assert response.status_code == 200
    dept = Department.objects.get()
    assert dept.name == "Finanzas" and dept.receives_tickets is False
    html = ti_client.get(LIST).content.decode()
    assert "Finanzas" in html
    assert AuditLog.objects.filter(action="departments.create").count() == 1


def test_duplicate_name_is_rejected_with_notice_next_to_the_field(ti_client):
    Department.objects.create(name="Finanzas")
    response = ti_client.post(ADD, {"name": " finanzas "})
    assert response.status_code == 200
    assert "Ya existe un departamento con ese nombre." in response.content.decode()
    assert Department.objects.count() == 1
    assert not AuditLog.objects.filter(action="departments.create").exists()


def test_marking_receives_tickets_is_shown_in_list_and_audited(ti_client):
    dept = Department.objects.create(name="Sistemas")
    ti_client.post(
        f"/admin/org/department/{dept.pk}/change/",
        {"name": "Sistemas", "receives_tickets": "on"},
        follow=True,
    )
    assert Department.objects.get().receives_tickets is True
    assert "Sistemas" in ti_client.get(LIST).content.decode()
    assert AuditLog.objects.filter(action="departments.update").count() == 1


def test_list_can_be_searched_by_name(ti_client):
    Department.objects.create(name="Finanzas")
    Department.objects.create(name="Sistemas")
    html = ti_client.get(LIST, {"q": "sist"}).content.decode()
    assert "Sistemas" in html and "Finanzas" not in html


def test_titles_are_in_spanish(ti_client):
    html = ti_client.get(LIST).content.decode()
    assert "departamentos" in html.lower()


def test_account_without_console_access_cannot_open_it(client):
    user = get_user_model().objects.create_user("ana", "clave-Segura-123")
    client.force_login(user)
    for url in (LIST, ADD):
        assert client.get(url).status_code == 302
    assert Department.objects.count() == 0
