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


# --- T211: seed_dev (FR-024, FR-025) ---
from io import StringIO  # noqa: E402

from django.core.management.base import CommandError  # noqa: E402


def _seed():
    out = StringIO()
    call_command("seed_dev", stdout=out)
    return out.getvalue()


def test_seed_dev_creates_ti_and_employee_and_prints_credentials(settings):
    settings.DEBUG = True
    out = _seed()
    User = get_user_model()
    ti = User.objects.get(email="ti@dev.local")
    emp = User.objects.get(email="empleado@dev.local")
    assert ti.is_staff and ti.is_superuser
    assert not emp.is_staff and not emp.is_superuser
    for user in (ti, emp):
        assert user.email in out
    passwords = [w for w in out.split() if user_pw_ok(w, ti, emp)]
    assert len(passwords) >= 2


def user_pw_ok(word, *users):
    return any(u.check_password(word) for u in users)


def test_seed_dev_is_idempotent(settings):
    settings.DEBUG = True
    _seed()
    _seed()
    assert get_user_model().objects.count() == 2


def test_seed_dev_refuses_without_debug_and_touches_nothing(settings):
    settings.DEBUG = False
    with pytest.raises(CommandError, match="DEBUG"):
        _seed()
    assert get_user_model().objects.count() == 0
