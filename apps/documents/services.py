"""Escrituras de los expedientes.

Las que mueven archivos comprueban el permiso con la fila bloqueada (research R5); el registro de
una descarga, no: lo comprueba la vista antes de llamarlo.
"""

import logging
from contextlib import contextmanager
from contextvars import ContextVar

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounts.services import lock_accounts
from apps.audit.services import audit_values, log_event
from apps.authz.authorize import require

from .files import check_file
from .models import DocumentRequest, DocumentType, StoredFile, file_path
from .selectors import IN_FORCE
from .storage import private_storage

logger = logging.getLogger(__name__)

# Código del error, para que la pantalla lo distinga de un archivo rechazado.
CHANGED = "changed"
CHANGED_MEANWHILE = (
    "Este documento cambió mientras lo tenía abierto. No se guardó nada: revise el actual "
    "y vuelva a intentarlo."
)

# Lo escrito en disco por la operación en curso, que se borra si no llega a confirmarse.
_written = ContextVar("documents_written", default=None)


def document_audit_data(document, **extra):
    """Lo que guarda la auditoría de una solicitud (data-model.md): de quién, cuál y lo propio de
    cada acción. Nunca el contenido ni el nombre original del archivo."""
    return {
        **audit_values(document, ["employee"]),
        "document": {"id": document.pk, "label": document.name},
        **extra,
    }


def record_download(user, document):
    """Se llama antes de entregar: sin registro no hay descarga (research R14)."""
    log_event(
        user,
        "documents.download",
        "document",
        document.pk,
        data=document_audit_data(document, format=document.current_file.format),
    )


@contextmanager
def files_discarded_on_failure():
    """Borra los archivos escritos dentro del bloque si este termina con un error.

    Va **por fuera** de `transaction.atomic()`, para cubrir también un fallo al confirmar. Quien
    llame a `store_file` dentro de una transacción mayor envuelve esa transacción con otro: el de
    dentro le pasa sus archivos y, si la de fuera falla, se borran.
    """
    outer = _written.get()
    names = []
    token = _written.set(names)
    try:
        yield
    except BaseException:
        _discard(names)
        # Si MySQL deshizo la transacción entera, aquí no se pudo comprobar: lo intenta el de fuera.
        if outer is not None:
            outer.extend(names)
        raise
    else:
        if outer is not None:
            outer.extend(names)
    finally:
        _written.reset(token)


def _discard(names):
    for name in names:
        try:
            # El error puede ser posterior al commit: lo que la base señala no se borra nunca.
            # Ante la duda sobra un archivo sin registro, que nadie ve (research R5).
            if StoredFile.objects.filter(file=name).exists():
                continue
        except Exception:
            logger.exception("No se pudo comprobar si sobra el archivo %s", name)
            continue
        _delete_from_disk([name])


def _delete_from_disk(names):
    """Un borrado que falla no convierte en error lo que ya se guardó o ya había fallado."""
    storage = private_storage()
    for name in names:
        try:
            storage.delete(name)
        except Exception:
            # El nombre es un UUID: no lleva datos de la persona y TI puede buscarlo.
            logger.exception("No se pudo borrar el archivo %s", name)


def _write_file(upload, file_format, account):
    stored = StoredFile(format=file_format, size=upload.size, uploaded_by=account)
    name = file_path(stored, "")
    # Se anota antes de escribir: un disco lleno deja el archivo a medias.
    _written.get().append(name)
    stored.file = private_storage().save(name, upload)
    stored.save()
    return stored


def _delete_version(stored):
    """Borra el registro ya, y sus archivos solo cuando la transacción se confirme."""
    names = [name for name in (stored.file.name, stored.thumbnail.name) if name]
    stored.delete()

    def delete_old_files():
        _delete_from_disk(names)

    transaction.on_commit(delete_old_files)


def _lock_for_change(actor, document, seen):
    """Bloquea cuenta y solicitud, y comprueba permiso y versión a la vista (research R5).

    Devuelve las dos recién leídas. Solo dentro de una transacción.
    """
    # Primero la cuenta: el archivo y la auditoría bloquean su fila, y en otro orden que el
    # resto habría interbloqueo. Se decide con esta lectura, no con los permisos de `actor`.
    account = lock_accounts([actor.pk])[actor.pk]
    locked = DocumentRequest.objects.select_for_update().get(pk=document.pk)
    require(account, "documents.manage", locked.employee)
    if locked.current_file_id != seen:
        raise ValidationError(CHANGED_MEANWHILE, code=CHANGED)
    return account, locked


def store_file(actor, document, upload, *, seen):
    """Sube `upload` a la solicitud `document`, o reemplaza su actual (research R4).

    `seen` es el id del archivo actual que la persona tenía a la vista, o `None` si estaba
    pendiente; si ya es otro, `ValidationError` y no se guarda nada (FR-014). También la lanza un
    archivo no admitido, y `AccessDenied` quien no tenga `documents.manage` sobre el empleado.

    Una solicitud desmarcada o de un tipo retirado mientras tanto guarda igual: el archivo
    reaparece si se vuelve a pedir. Dentro de una transacción mayor, ver
    `files_discarded_on_failure`.
    """
    kind = document.document_type
    file_format = check_file(upload, photo=kind is not None and kind.key == DocumentType.PHOTO_KEY)
    with files_discarded_on_failure(), transaction.atomic():
        account, locked = _lock_for_change(actor, document, seen)
        new = _write_file(upload, file_format, account)
        replacing = locked.current_file
        displaced = None
        if replacing is not None:
            displaced, locked.previous_file = locked.previous_file, replacing
        locked.current_file = new
        locked.save(update_fields=["current_file", "previous_file"])
        log_event(
            actor,
            "documents.replace" if replacing else "documents.upload",
            "document",
            locked.pk,
            data=document_audit_data(locked, format=new.format, size=new.size),
        )
        # Después de mover los punteros: mientras algo lo señale, la base no deja borrarlo.
        if displaced is not None:
            _delete_version(displaced)


def delete_file(actor, document, *, seen):
    """Deja pendiente la solicitud `document`: su actual pasa a ser la anterior (research R4).

    `seen` es como en `store_file`. Además de un actual distinto, se rechaza con el mismo aviso si
    no había ninguno que eliminar, o si la solicitud se desmarcó o su tipo se retiró mientras
    tanto: ahí subir guarda para no perder el archivo, pero negarse a eliminar no pierde nada, y
    eliminar dejaría escondido un cambio que la persona ya no puede ver.
    """
    with transaction.atomic():
        _, locked = _lock_for_change(actor, document, seen)
        # Aparte del bloqueo: filtrarlo en él bloquearía también el tipo del catálogo.
        if seen is None or not DocumentRequest.objects.filter(IN_FORCE, pk=locked.pk).exists():
            raise ValidationError(CHANGED_MEANWHILE, code=CHANGED)

        current, displaced = locked.current_file, locked.previous_file
        locked.current_file, locked.previous_file = None, current
        locked.save(update_fields=["current_file", "previous_file"])
        log_event(
            actor,
            "documents.delete",
            "document",
            locked.pk,
            data=document_audit_data(locked, format=current.format),
        )
        if displaced is not None:
            _delete_version(displaced)
