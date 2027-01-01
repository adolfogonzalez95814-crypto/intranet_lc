"""Alcance de departamento y documento ajeno en la dirección (FR-001, FR-039, FR-040)."""

import pytest
from django.urls import reverse

from apps.authz.models import Permission, Role, RolePermission
from apps.documents import samples
from apps.documents.tests.helpers import request_for, saved_file
from apps.employees.tests.helpers import HX, account, employee
from apps.org.models import Department

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("route", ["record", "viewer", "view", "download"])
def test_department_scope_reaches_only_its_active_people(client, route):
    mine, other = (Department.objects.create(name=name) for name in ("Uno", "Dos"))
    role = Role.objects.create(name="Consulta de área")
    RolePermission.objects.create(
        role=role, permission=Permission.objects.get(code="documents.view"), scope="department"
    )
    user = account("area", role.name)
    employee("1", department=mine, user=user)
    client.force_login(user)
    cases = [(mine, True, 200), (other, True, 403), (mine, False, 404)]
    for number, (department, active, expected) in enumerate(cases, start=2):
        person = employee(str(number), department=department, is_active=active)
        asked = request_for(person, "Copia INE", current_file=saved_file(samples.pdf()))
        pk = person.pk if route == "record" else asked.pk

        response = client.get(reverse(f"documents:{route}", args=[pk]), headers=HX)

        assert response.status_code == expected
        # Leer hasta el final cierra el archivo; `close()` cerraría también la conexión.
        if response.streaming:
            b"".join(response.streaming_content)


def test_the_record_ignores_a_document_of_someone_else(client):
    client.force_login(account("rh", "RH"))
    person, other = employee("1"), employee("2", first_name="Ajena")
    asked = request_for(other, "Copia INE", current_file=saved_file(samples.pdf()))
    url = reverse("documents:record", args=[person.pk])

    page = client.get(url, {"documento": asked.pk}).content.decode()

    assert "Ajena" not in page
    assert f"/documentos/{asked.pk}/" not in page
    assert "Seleccione un documento de la lista." in page
