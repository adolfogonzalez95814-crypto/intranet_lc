"""Comprobación de los archivos que se suben (research R7).

El formato sale del contenido, no del nombre, y no se decodifica más de lo
necesario: el contenedor tiene 512 MB.
"""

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
_TOO_MANY_PIXELS = "La imagen es demasiado grande. Redúzcala e inténtelo de nuevo."


def check_file(upload, *, photo=False):
    """Devuelve "PDF", "JPG" o "PNG", o lanza `ValidationError`.

    El archivo queda al principio, listo para guardarse.
    """
    if upload is None:
        raise ValidationError("Seleccione un archivo.")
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
            elif (scans := _scans(upload)) is None:
                return None
            elif scans > 1 and width * height > MAX_MULTISCAN_PIXELS:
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


def _scans(upload):
    """Cuántos barridos trae un JPG, o `None` si está cortado o son demasiados."""
    position = upload.tell()
    upload.seek(0)
    data = upload.read()
    upload.seek(position)  # Pillow sigue leyendo desde donde iba
    scans = data.count(b"\xff\xda")
    # La marca de fin va después del último barrido; detrás puede haber datos del teléfono.
    if scans > MAX_SCANS or data.rfind(b"\xff\xd9") < data.rfind(b"\xff\xda"):
        return None
    return scans
