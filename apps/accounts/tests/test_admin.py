import pytest
from django.contrib.auth import get_user_model

pytestmark = pytest.mark.django_db


@pytest.fixture
def ti_client(client):
    user = get_user_model().objects.create_superuser("ti@empresa.com", "clave-Segura-123")
    client.force_login(user)
    return client


def test_admin_lists_accounts_by_email(ti_client):
    response = ti_client.get("/admin/accounts/user/")
    assert response.status_code == 200
    assert "ti@empresa.com" in response.content.decode()


def test_admin_add_form_has_email_and_no_username(ti_client):
    response = ti_client.get("/admin/accounts/user/add/")
    html = response.content.decode()
    assert response.status_code == 200
    assert 'name="email"' in html
    assert 'name="username"' not in html
    assert 'name="password1"' in html


def test_admin_change_form_has_no_username(ti_client):
    user = get_user_model().objects.get()
    html = ti_client.get(f"/admin/accounts/user/{user.pk}/change/").content.decode()
    assert 'name="email"' in html
    assert 'name="username"' not in html
