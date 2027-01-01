"""Comprobación de los archivos que se suben (research R7).

El formato sale del contenido, no del nombre, y no se decodifica más de lo
necesario: el contenedor tiene 512 MB.
"""

import re
from pathlib import Path

from django.core.exceptions import ValidationError
from PIL import Image

MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
MAX_PHOTO_BYTES = 2 * 1024 * 1024
MAX_IMAGE_PIXELS = 50_000_000
# Un JPG de varios barridos (los progresivos) se decodifica entero en memoria, aunque se pida
# reducido, y cada barrido lo recorre otra vez.
MAX_MULTISCAN_PIXELS = 12_000_000
MAX_SCANS = 100

_EXTENSIONS = {".pdf": "PDF", ".jpg": "JPG", ".jpeg": "JPG", ".png": "PNG"}
# MPO es el JPG con varias imágenes que guardan muchos teléfonos.
_IMAGE_FORMATS = {"JPEG": "JPG", "MPO": "JPG", "PNG": "PNG"}
# Marca de un segmento JPG: dentro de los datos, 0xFF va seguido de 0x00 o de D0 a D7.
_JPG_MARKER = re.compile(rb"\xff[\x01-\xcf\xd8-\xfe]")
_SCAN, _END = 0xDA, 0xD9
NO_FILE = "Seleccione un archivo."
_TOO_MANY_PIXELS = "La imagen es demasiado grande. Redúzcala e inténtelo de nuevo."


def check_file(upload, *, photo=False):
    """Devuelve "PDF", "JPG" o "PNG", o lanza `ValidationError`.

    El archivo queda al principio, listo para guardarse.
    """
    if upload is None:
        raise ValidationError(NO_FILE)
    if not upload.size:
        raise ValidationError("El archivo está vacío.")
    if upload.size > (MAX_PHOTO_BYTES if photo else MAX_DOCUMENT_BYTES):
        raise ValidationError(
            "La foto pesa más de 2 MB." if photo else "El archivo pesa más de 10 MB."
        )

    expected = _EXTENSIONS.get(Path(upload.name).suffix.lower())
    if expected is None or (photo and expected == "PDF"):
        raise ValidationError(
            "Solo se aceptan fotos JPG o PNG."
            if photo
            else "Solo se aceptan archivos PDF, JPG o PNG."
        )

    try:
        upload.seek(0)
        # Del PDF solo se mira el encabezado: abrirlo entero rechazaría
        # escaneos con defectos menores y los protegidos con contraseña.
        if expected == "PDF":
            found = "PDF" if upload.read(5) == b"%PDF-" else None
        else:
            found = _image_format(upload)
    finally:
        upload.seek(0)

    if found != expected:
        raise ValidationError(
            "El archivo no es un JPG o PNG válido."
            if photo
            else "El archivo no es un PDF, JPG o PNG válido."
        )
    return found


def _image_format(upload):
    """Formato de una imagen íntegra, o `None`."""
    try:
        with Image.open(upload, formats=("JPEG", "PNG")) as image:
            # Las dimensiones salen del encabezado, antes de decodificar.
            width, height = image.size
            if width * height > MAX_IMAGE_PIXELS:
                raise ValidationError(_TOO_MANY_PIXELS)
            found = _IMAGE_FORMATS.get(image.format)
            if found == "PNG":
                # Revisa la suma de cada bloque sin decodificar.
                image.verify()
            elif (structure := _read_jpg(upload)) is None:
                return None
            elif width * height > MAX_MULTISCAN_PIXELS and (
                image.info.get("progressive") or structure != (1, len(image.getbands()))
            ):
                pass  # no está cortado, y decodificarlo agotaría la memoria
            else:
                # `verify` no revisa un JPG: hay que leerlo entero, a un
                # octavo de su tamaño para gastar poca memoria.
                image.draft(image.mode, (max(1, width // 8), max(1, height // 8)))
                image.load()
    except ValidationError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise ValidationError(_TOO_MANY_PIXELS) from error
    except Exception:  # Pillow falla de muchas formas con un archivo dañado.
        return None
    return found


def _read_jpg(upload):
    """(barridos, componentes del primero) de la imagen principal, o `None` si está cortada.

    Se recorren sus segmentos: la vista previa de la cámara y lo que venga después de la imagen
    (otra foto o un video del teléfono) traen sus propias marcas y no cuentan.
    """
    position = upload.tell()
    upload.seek(0)
    data = upload.read()
    upload.seek(position)  # Pillow sigue leyendo desde donde iba
    scans, components = 0, 0
    cursor = 2
    while marker := _JPG_MARKER.search(data, cursor):
        kind, cursor = data[marker.end() - 1], marker.end()
        if kind == _END:
            return scans, components
        if kind == _SCAN:
            scans += 1
            if scans > MAX_SCANS:
                return None
            components = components or data[cursor + 2]
        cursor += max(2, int.from_bytes(data[cursor : cursor + 2]))
    return None
