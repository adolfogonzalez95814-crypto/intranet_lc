import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.org.models import Department

pytestmark = pytest.mark.django_db


def test_name_is_stripped_on_save():
    Department.objects.create(name="  Finanzas ")
    assert Department.objects.get().name == "Finanzas"


def test_receives_tickets_defaults_to_false():
    assert Department.objects.create(name="Finanzas").receives_tickets is False


def test_clean_rejects_duplicate_name_ignoring_case_and_spaces_on_the_name_field():
    Department.objects.create(name="Finanzas")
    with pytest.raises(ValidationError) as exc:
        Department(name=" finanzas ").full_clean()
    assert exc.value.message_dict["name"] == ["Ya existe un departamento con ese nombre."]


def test_clean_allows_editing_the_same_department():
    dept = Department.objects.create(name="Finanzas")
    dept.receives_tickets = True
    dept.full_clean()


def test_database_constraint_backs_up_case_insensitive_uniqueness():
    Department.objects.create(name="Finanzas")
    with pytest.raises(IntegrityError), transaction.atomic():
        Department.objects.create(name="FINANZAS")
    assert Department.objects.count() == 1


def test_name_is_required():
    with pytest.raises(ValidationError) as exc:
        Department(name="   ").full_clean()
    assert "name" in exc.value.message_dict


def test_meta_and_str():
    assert Department._meta.db_table == "departments"
    assert str(Department(name="Sistemas")) == "Sistemas"
    assert Department._meta.verbose_name == "departamento"
    assert Department._meta.verbose_name_plural == "departamentos"
    Department.objects.create(name="Sistemas")
    Department.objects.create(name="Finanzas")
    assert [d.name for d in Department.objects.all()] == ["Finanzas", "Sistemas"]
