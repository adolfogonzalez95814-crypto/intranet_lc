"""Subir, reemplazar, eliminar y desmarcar a la vez, con dos conexiones reales a MySQL.

La primera transacción se detiene antes de su primera escritura, ya con la versión comprobada, y
solo sigue cuando la segunda está parada en un bloqueo: sin él, la prueba falla (research R5;
FR-011, FR-014; SC-007). Entre dos personas distintas lo que las ordena es la fila de la
solicitud; en un doble envío, la cuenta.
"""

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction

from apps.accounts.services import lock_accounts
from apps.audit.models import AuditLog
from apps.authz.authorize import AccessDenied
from apps.core.tests.concurrency import paused_before, worker
from apps.documents import samples, services
from apps.documents.models import DocumentRequest, DocumentType, StoredFile
from apps.documents.tests.helpers import (
    assert_disk_matches_database,
    request_for,
    saved_file,
    seed_rh_role,
)
from apps.employees.tests.helpers import account, employee

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def people():
    seed_rh_role()
    return account("rh", "RH"), account("rh2", "RH")


@pytest.fixture
def pending():
    kind, _ = DocumentType.objects.get_or_create(name="Copia INE")
    return request_for(employee("1"), kind)


@pytest.fixture
def uploaded(pending):
    """Con actual y anterior: quien gane borra un archivo del disco."""
    pending.current_file = saved_file(samples.pdf("B"))
    pending.previous_file = saved_file(samples.pdf("A"))
    pending.save()
    return pending


def upload(actor, document, title):
    """Lo que envía una ventana abierta sobre `document`, con el actual que mostró."""
    seen = document.current_file_id
    file = SimpleUploadedFile("o.pdf", samples.pdf(title))
    return lambda: services.store_file(
        actor, DocumentRequest.objects.get(pk=document.pk), file, seen=seen
    )


def delete(actor, document):
    seen = document.current_file_id
    return lambda: services.delete_file(
        actor, DocumentRequest.objects.get(pk=document.pk), seen=seen
    )


def unmark(document):
    """Lo que hará `save_employee_record` al desmarcar (T728): con la solicitud bloqueada."""

    def run():
        with transaction.atomic():
            row = DocumentRequest.objects.select_for_update().get(pk=document.pk)
            row.is_requested = False
            row.save(update_fields=["is_requested"])

    return run


def at_once(first, second):
    """`second` llega mientras `first` está a medias. Devuelve el error de `second`."""
    with worker(second) as other, paused_before(other):
        first()
    return other.error


def current_content(document):
    stored = DocumentRequest.objects.get(pk=document.pk).current_file
    if stored is None:
        return None
    with stored.file.open("rb") as file:
        return file.read()


def actions():
    return list(
        AuditLog.objects.filter(action__startswith="documents.")
        .order_by("pk")
        .values_list("user__username", "action")
    )


def assert_refused(error):
    assert isinstance(error, ValidationError), repr(error)
    assert error.messages == [services.CHANGED_MEANWHILE]


@pytest.mark.parametrize("already", [True, False], ids=["replace", "first"])
def test_two_people_uploading_over_the_same_version(
    request, people, pending, private_files, already
):
    document = request.getfixturevalue("uploaded") if already else pending
    rh, other = people

    error = at_once(upload(rh, document, "C"), upload(other, document, "D"))

    assert_refused(error)
    assert current_content(document) == samples.pdf("C")
    assert actions() == [("rh", "documents.replace" if already else "documents.upload")]
    assert StoredFile.objects.count() == (2 if already else 1)
    assert_disk_matches_database(private_files)


def test_a_double_submit_of_the_first_upload(people, pending, private_files):
    rh, _ = people

    error = at_once(upload(rh, pending, "C"), upload(rh, pending, "C"))

    assert_refused(error)
    assert actions() == [("rh", "documents.upload")]
    assert StoredFile.objects.count() == 1
    assert_disk_matches_database(private_files)


@pytest.mark.parametrize("wins", ["replacement", "deletion"])
def test_a_replacement_and_a_deletion(people, uploaded, private_files, wins):
    rh, other = people
    replacing, deleting = upload(rh, uploaded, "C"), delete(other, uploaded)

    if wins == "replacement":
        error = at_once(replacing, deleting)
        expected, logged = samples.pdf("C"), ("rh", "documents.replace")
    else:
        error = at_once(deleting, replacing)
        expected, logged = None, ("rh2", "documents.delete")

    assert_refused(error)
    assert current_content(uploaded) == expected
    assert actions() == [logged]
    assert StoredFile.objects.count() == (2 if expected else 1)
    assert_disk_matches_database(private_files)


@pytest.mark.parametrize("first", ["upload", "unmarking"])
def test_an_upload_and_an_unmarking_never_lose_the_file(people, pending, private_files, first):
    uploading, unmarking = upload(people[0], pending, "C"), unmark(pending)

    if first == "upload":
        error = at_once(uploading, unmarking)
    else:
        error = at_once(unmarking, uploading)

    assert error is None
    assert DocumentRequest.objects.get(pk=pending.pk).is_requested is False
    assert current_content(pending) == samples.pdf("C")
    assert_disk_matches_database(private_files)


def test_a_deletion_that_waited_for_an_unmarking(people, uploaded, private_files):
    error = at_once(unmark(uploaded), delete(people[0], uploaded))

    assert_refused(error)
    assert current_content(uploaded) == samples.pdf("B")
    assert actions() == []
    assert_disk_matches_database(private_files)


def test_an_upload_waits_for_a_change_of_its_own_account(people, uploaded, private_files):
    # La cuenta va primero y se decide con lo recién leído (research R5).
    rh, _ = people

    def deactivate():
        with transaction.atomic():
            lock_accounts([rh.pk])
            type(rh).objects.filter(pk=rh.pk).update(is_active=False)

    error = at_once(deactivate, upload(rh, uploaded, "C"))

    assert isinstance(error, AccessDenied), repr(error)
    assert current_content(uploaded) == samples.pdf("B")
    assert actions() == []
    assert_disk_matches_database(private_files)
