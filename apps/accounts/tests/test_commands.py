import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

pytestmark = pytest.mark.django_db


def test_createsuperuser_asks_only_email_and_password():
    call_command(
        "createsuperuser",
        interactive=False,
        email="Ana@Empresa.com ",
        verbosity=0,
    )
    user = get_user_model().objects.get()
    assert user.email == "ana@empresa.com"
    assert user.is_staff and user.is_superuser
