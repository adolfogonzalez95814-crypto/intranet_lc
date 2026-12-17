import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.audit.models import AuditLog
from apps.org import selectors, services
from apps.org.models import Branch

pytestmark = pytest.mark.django_db


@pytest.fixture
def actor():
    return get_user_model().objects.create_superuser("ti", "clave-Segura-123")


@pytest.fixture
def ti_client(client, actor):
    client.force_login(actor)
    return client


# --- modelo ---


def test_branch_is_active_by_default_and_name_is_stripped():
    branch = Branch.objects.create(name="  Matriz ")
    assert branch.name == "Matriz" and branch.is_active is True


def test_duplicate_name_is_rejected_on_the_field_ignoring_case_and_spaces():
    Branch.objects.create(name="Matriz")
    with pytest.raises(ValidationError) as exc:
        Branch(name=" matriz ").full_clean()
    assert exc.value.message_dict["name"] == ["Ya existe una sucursal con ese nombre."]


def test_database_constraint_backs_up_uniqueness():
    Branch.objects.create(name="Matriz")
    with pytest.raises(IntegrityError), transaction.atomic():
        Branch.objects.create(name="MATRIZ")


def test_branch_meta():
    assert Branch._meta.db_table == "branches"
    assert Branch._meta.verbose_name == "sucursal"
    assert Branch._meta.verbose_name_plural == "sucursales"
    Branch.objects.create(name="Monterrey")
    Branch.objects.create(name="Matriz")
    assert [b.name for b in Branch.objects.all()] == ["Matriz", "Monterrey"]
    assert str(Branch(name="Matriz")) == "Matriz"


# --- servicio ---


def test_create_branch_logs_values(actor):
    branch = services.save_branch(actor, Branch(name="Matriz"))
    entry = AuditLog.objects.get(action="branches.create")
    assert (entry.entity, entry.entity_id, entry.user) == ("branch", str(branch.pk), actor)
    assert entry.data == {"values": {"name": "Matriz", "is_active": True}}


def test_deactivating_logs_old_and_new(actor):
    branch = services.save_branch(actor, Branch(name="Monterrey"))
    branch = Branch.objects.get(pk=branch.pk)
    branch.is_active = False
    services.save_branch(actor, branch)
    assert AuditLog.objects.get(action="branches.update").data == {
        "changes": {"is_active": {"old": True, "new": False}}
    }


def test_update_without_changes_logs_nothing(actor):
    branch = services.save_branch(actor, Branch(name="Matriz"))
    services.save_branch(actor, Branch.objects.get(pk=branch.pk))
    assert not AuditLog.objects.filter(action="branches.update").exists()


def test_if_logging_fails_nothing_is_saved(actor, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("audit down")

    monkeypatch.setattr(services, "log_event", boom)
    with pytest.raises(RuntimeError):
        services.save_branch(actor, Branch(name="Matriz"))
    assert Branch.objects.count() == 0


# --- selector ---


def test_assignable_branches_are_active_plus_the_current_one():
    matriz = Branch.objects.create(name="Matriz")
    monterrey = Branch.objects.create(name="Monterrey", is_active=False)
    cancun = Branch.objects.create(name="Cancún", is_active=False)
    assert list(selectors.assignable_branches(None)) == [matriz]
    assert list(selectors.assignable_branches(monterrey)) == [matriz, monterrey]
    assert cancun not in selectors.assignable_branches(monterrey)


# --- consola ---


def test_add_branch_shows_active_in_list(ti_client):
    ti_client.post("/admin/org/branch/add/", {"name": "Matriz", "is_active": "on"}, follow=True)
    assert Branch.objects.get().is_active is True
    assert "Matriz" in ti_client.get("/admin/org/branch/").content.decode()
    assert AuditLog.objects.filter(action="branches.create").count() == 1


def test_duplicate_branch_is_rejected(ti_client):
    Branch.objects.create(name="Matriz")
    response = ti_client.post("/admin/org/branch/add/", {"name": "Matriz"})
    assert "Ya existe una sucursal con ese nombre." in response.content.decode()
    assert Branch.objects.count() == 1


def test_deactivated_branch_stays_in_list_and_can_be_filtered(ti_client):
    branch = Branch.objects.create(name="Monterrey")
    Branch.objects.create(name="Matriz")
    ti_client.post(f"/admin/org/branch/{branch.pk}/change/", {"name": "Monterrey"}, follow=True)
    assert Branch.objects.get(name="Monterrey").is_active is False
    assert "Monterrey" in ti_client.get("/admin/org/branch/").content.decode()
    html = ti_client.get("/admin/org/branch/", {"is_active__exact": "0"}).content.decode()
    assert "Monterrey" in html and "Matriz" not in html


def test_branch_search_by_name(ti_client):
    Branch.objects.create(name="Matriz")
    Branch.objects.create(name="Monterrey")
    html = ti_client.get("/admin/org/branch/", {"q": "mont"}).content.decode()
    assert "Monterrey" in html and "Matriz" not in html


def test_account_without_console_access_cannot_open_branches(client):
    user = get_user_model().objects.create_user("ana", "clave-Segura-123")
    client.force_login(user)
    assert client.get("/admin/org/branch/").status_code == 302
