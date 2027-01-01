"""Archivos ficticios generados en memoria (research R17; FR-038)."""

from io import BytesIO

from PIL import Image
from pypdf import PdfReader, PdfWriter

from apps.documents import samples

EXIF_ORIENTATION = 0x0112
EXIF_GPS = 0x8825


def read_pdf(data):
    return PdfReader(BytesIO(data))


def appearances(reader):
    fields = reader.trailer["/Root"]["/AcroForm"]["/Fields"]
    return {field.get_object()["/DA"] for field in fields}


def read_image(data):
    image = Image.open(BytesIO(data))
    image.load()
    return image


def test_pdf_has_the_requested_pages_with_readable_accented_text():
    reader = read_pdf(samples.pdf("Identificación de Muñoz (copia)", pages=3))

    assert len(reader.pages) == 3
    text = reader.pages[2].extract_text()
    assert "Identificación de Muñoz (copia)" in text
    assert "Página 3 de 3" in text
    assert "ficticio" in text


def test_jpg_carries_orientation_and_location_only_when_asked():
    plain = read_image(samples.jpg())
    camera = read_image(samples.jpg(size=(300, 200), orientation=6, gps=True))

    assert plain.format == "JPEG" and not plain.getexif()
    assert camera.size == (300, 200)
    assert camera.getexif()[EXIF_ORIENTATION] == 6
    assert camera.getexif().get_ifd(EXIF_GPS)


def test_png_can_be_transparent():
    opaque = read_image(samples.png(size=(300, 200)))
    transparent = read_image(samples.png(transparent=True))

    assert (opaque.format, opaque.mode, opaque.size) == ("PNG", "RGB", (300, 200))
    assert transparent.mode == "RGBA"
    assert transparent.getchannel("A").getextrema()[0] == 0


def test_template_has_the_recognised_fields_and_brand_and_serial():
    reader = read_pdf(samples.template())

    assert set(reader.get_fields()) == {
        "nombre",
        "numero_empleado",
        "puesto",
        "departamento",
        "sucursal",
        "equipo",
        "fecha",
        "marca",
        "serie",
    }


def test_template_with_chosen_fields_font_size_and_a_repeated_field():
    reader = read_pdf(samples.template(("NOMBRE", "fecha", "NOMBRE"), font_size=12))

    assert set(reader.get_fields()) == {"NOMBRE", "fecha"}
    assert len(reader.get_fields()["NOMBRE"]["/Kids"]) == 2
    assert appearances(reader) == {"/Helv 12 Tf 0 g"}
    assert appearances(read_pdf(samples.template(("fecha",)))) == {"/Helv 0 Tf 0 g"}


def test_template_fields_can_be_filled_with_accents():
    writer = PdfWriter(clone_from=read_pdf(samples.template(("nombre", "nombre"))))
    writer.update_page_form_field_values(writer.pages[0], {"nombre": "Muñoz Peña"})
    output = BytesIO()
    writer.write(output)

    assert read_pdf(output.getvalue()).get_fields()["nombre"]["/V"] == "Muñoz Peña"


def test_template_with_password_or_without_fields():
    assert read_pdf(samples.template(password="secreta")).is_encrypted
    assert read_pdf(samples.template(())).get_fields() is None


def test_output_is_deterministic():
    assert samples.pdf("A") == samples.pdf("A")
    assert samples.jpg(orientation=3, gps=True) == samples.jpg(orientation=3, gps=True)
    assert samples.png() == samples.png()
    assert samples.template() == samples.template()
