"""Comprobación de un archivo subido (research R7; FR-010)."""

import struct
import zlib
from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageFile

from apps.documents import samples
from apps.documents.files import check_file

MB = 1024 * 1024
INVALID = "El archivo no es un PDF, JPG o PNG válido."
INVALID_PHOTO = "El archivo no es un JPG o PNG válido."
FORMAT = "Solo se aceptan archivos PDF, JPG o PNG."
FORMAT_PHOTO = "Solo se aceptan fotos JPG o PNG."
TOO_MANY_PIXELS = "La imagen es demasiado grande. Redúzcala e inténtelo de nuevo."


def upload(name, data):
    return SimpleUploadedFile(name, data)


def error_of(name, data, **options):
    file = upload(name, data)
    with pytest.raises(ValidationError) as raised:
        check_file(file, **options)
    assert file.tell() == 0
    return raised.value.messages


def padded(size):
    data = samples.pdf()
    return data + b"\n" * (size - len(data))


def multi_picture():
    # Así guardan muchas fotos los teléfonos: un JPG con otra imagen detrás.
    frame = Image.open(BytesIO(samples.jpg()))
    output = BytesIO()
    frame.save(output, "MPO", save_all=True, append_images=[frame.copy()])
    return output.getvalue()


def png_header(width, height):
    """PNG que solo declara sus dimensiones: no hay píxeles que decodificar."""

    def chunk(kind, data):
        crc = struct.pack(">I", zlib.crc32(kind + data))
        return struct.pack(">I", len(data)) + kind + data + crc

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", b"") + chunk(b"IEND", b"")


@pytest.mark.parametrize(
    ("name", "data", "expected"),
    [
        ("acta.pdf", samples.pdf(pages=2), "PDF"),
        ("ACTA.PDF", samples.pdf(), "PDF"),
        # La contraseña la pide el navegador al verlo.
        ("nomina.pdf", samples.template(password="secreta"), "PDF"),
        ("foto.jpg", samples.jpg(orientation=6, gps=True), "JPG"),
        ("FOTO.JPEG", samples.jpg(), "JPG"),
        ("telefono.jpg", multi_picture(), "JPG"),
        ("ine.png", samples.png(transparent=True), "PNG"),
    ],
)
def test_accepted_file_gives_its_format_and_stays_ready_to_save(name, data, expected):
    file = upload(name, data)

    assert check_file(file) == expected
    assert file.read() == data


def test_photo_accepts_jpg_and_png_only():
    assert check_file(upload("a.jpg", samples.jpg()), photo=True) == "JPG"
    assert check_file(upload("a.png", samples.png()), photo=True) == "PNG"
    assert error_of("a.pdf", samples.pdf(), photo=True) == [FORMAT_PHOTO]
    assert error_of("a.jpg", samples.pdf(), photo=True) == [INVALID_PHOTO]


def test_size_limits():
    assert check_file(upload("a.pdf", padded(10 * MB))) == "PDF"
    assert error_of("a.pdf", padded(10 * MB + 1)) == ["El archivo pesa más de 10 MB."]
    assert error_of("a.jpg", b"x" * (2 * MB + 1), photo=True) == ["La foto pesa más de 2 MB."]
    photo = samples.jpg()
    exact = photo + b"\0" * (2 * MB - len(photo))
    assert check_file(upload("a.jpg", exact), photo=True) == "JPG"


def test_missing_and_empty_file():
    with pytest.raises(ValidationError) as raised:
        check_file(None)
    assert raised.value.messages == ["Seleccione un archivo."]
    assert error_of("a.pdf", b"") == ["El archivo está vacío."]


@pytest.mark.parametrize("name", ["nota.txt", "carta.docx", "foto.gif", "sin_extension"])
def test_other_extensions_are_not_accepted(name):
    assert error_of(name, samples.pdf()) == [FORMAT]


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("texto.pdf", b"solo es texto"),
        ("pagina.jpg", b"<!DOCTYPE html><script>alert(1)</script>"),
        # El contenido y la extensión deben decir lo mismo.
        ("imagen.jpg", samples.png()),
        ("imagen.pdf", samples.jpg()),
        ("documento.png", samples.pdf()),
    ],
)
def test_content_must_correspond_to_the_name(name, data):
    assert error_of(name, data) == [INVALID]


def test_gif_renamed_as_image_is_not_opened():
    output = BytesIO()
    Image.new("RGB", (10, 10)).save(output, "GIF")

    assert error_of("a.png", output.getvalue()) == [INVALID]


def corrupted(data):
    position = len(data) // 2
    return data[:position] + bytes([data[position] ^ 0xFF]) + data[position + 1 :]


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("cortado.jpg", samples.jpg()[:-200]),
        ("cortado.png", samples.png()[:-20]),
        ("danado.png", corrupted(samples.png())),
        ("encabezado.jpg", samples.jpg()[:20]),
        ("encabezado.png", samples.png()[:20]),
    ],
)
def test_truncated_or_corrupt_image_is_rejected(name, data):
    assert error_of(name, data) == [INVALID]
    photo_error = error_of(name, data, photo=True)
    assert photo_error == [INVALID_PHOTO]


# 7100×7100 pasa de 50 MP; con 10 000 Pillow advierte y con 20 000 se niega.
@pytest.mark.parametrize("side", [7100, 10_000, 20_000])
@pytest.mark.filterwarnings("error::PIL.Image.DecompressionBombWarning")
def test_more_than_50_megapixels_is_rejected_without_decoding(side, monkeypatch):
    monkeypatch.setattr(ImageFile.ImageFile, "load", pytest.fail)

    assert error_of("a.png", png_header(side, side)) == [TOO_MANY_PIXELS]


def test_jpg_is_verified_at_reduced_size(monkeypatch):
    file = upload("a.jpg", samples.jpg(size=(1600, 800)))
    decoded = []
    load = ImageFile.ImageFile.load

    def spy(image):
        decoded.append(image.size)
        return load(image)

    monkeypatch.setattr(ImageFile.ImageFile, "load", spy)

    check_file(file)

    assert decoded == [(200, 100)]


def test_big_progressive_jpg_is_verified_without_decoding(monkeypatch):
    # Decodificarlo gasta unos 300 MB con 50 MP, aun a un octavo.
    data = progressive()
    monkeypatch.setattr(ImageFile.ImageFile, "load", pytest.fail)

    assert check_file(upload("a.jpg", data)) == "JPG"
    assert error_of("a.jpg", data[:-200]) == [INVALID]


def progressive(size=(5000, 4000)):
    output = BytesIO()
    Image.new("RGB", size).save(output, "JPEG", progressive=True)
    return output.getvalue()


def test_big_progressive_jpg_may_carry_data_after_its_end():
    assert check_file(upload("a.jpg", progressive() + b"\0" * 2048)) == "JPG"


def test_jpg_made_of_countless_scans_is_rejected_without_decoding(monkeypatch):
    # Un megabyte con miles de barridos tardaba minutos en comprobarse.
    data = progressive((640, 480))
    start = data.rindex(b"\xff\xda")
    data = data[:start] + data[start:-2] * 200 + data[-2:]
    monkeypatch.setattr(ImageFile.ImageFile, "load", pytest.fail)

    assert error_of("a.jpg", data) == [INVALID]
