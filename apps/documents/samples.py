"""Archivos ficticios generados en memoria para las pruebas y `seed_dev` (R17).

El repositorio es público: no guarda binarios ni plantillas reales. La salida
es siempre la misma, salvo la del PDF con contraseña, que se cifra al azar.
"""

from io import BytesIO

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter

NOTICE = "Documento ficticio de prueba"
TEMPLATE_FIELDS = (
    "nombre",
    "numero_empleado",
    "puesto",
    "departamento",
    "sucursal",
    "equipo",
    "fecha",
    "marca",
    "serie",
)

_PAGE_WIDTH, _PAGE_HEIGHT = 612, 792
_EXIF_ORIENTATION = 0x0112
_EXIF_GPS = 0x8825


def pdf(title="Documento de prueba", pages=1):
    contents = [
        [
            (72, 720, title),
            (72, 696, NOTICE),
            (72, 672, f"Página {number} de {pages}"),
        ]
        for number in range(1, pages + 1)
    ]
    return _build_pdf(contents)


def template(
    fields=TEMPLATE_FIELDS,
    *,
    title="Responsiva de prueba",
    font_size=0,
    password=None,
):
    """Plantilla con campos de texto. `font_size=0` es tamaño automático.

    Un nombre repetido en `fields` da un solo campo en varios lugares.
    """
    rows = [(name, 660 - 30 * row) for row, name in enumerate(fields)]
    texts = [(72, 720, title), (72, 696, NOTICE)]
    texts += [(72, y + 6, f"{name}:") for name, y in rows]
    data = _build_pdf([texts], rows, font_size)
    if password is None:
        return data
    writer = PdfWriter(clone_from=PdfReader(BytesIO(data)))
    writer.encrypt(password)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def jpg(title="Foto de prueba", *, size=(640, 480), orientation=None, gps=False):
    """JPG con, si se pide, los datos que agrega una cámara."""
    exif = Image.Exif()
    if orientation:
        exif[_EXIF_ORIENTATION] = orientation
    if gps:
        # Latitud y longitud ficticias (en medio del océano).
        exif[_EXIF_GPS] = {1: "N", 2: (1.0, 2.0, 3.0), 3: "W", 4: (4.0, 5.0, 6.0)}
    return _save(_picture(title, size), "JPEG", exif=exif)


def png(title="Imagen de prueba", *, size=(640, 480), transparent=False):
    image = _picture(title, size)
    if transparent:
        image = image.convert("RGBA")
        # La mitad inferior queda transparente.
        image.paste((0, 0, 0, 0), (0, size[1] // 2, size[0], size[1]))
    return _save(image, "PNG")


def _picture(title, size):
    # La franja oscura marca cuál es el lado de arriba al girar la imagen.
    width, height = size
    image = Image.new("RGB", size, (214, 222, 235))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width, height // 5), fill=(40, 60, 100))
    _write(image, title, height * 0.35)
    _write(image, NOTICE, height * 0.45)
    return image


def _write(image, text, top):
    # La fuente de mapa de bits es la única incluida en Pillow con acentos y
    # eñes; se dibuja pequeña y se amplía.
    font = ImageFont.load_default_imagefont()
    text = text.encode("latin-1", "replace").decode("latin-1")
    size = (int(font.getlength(text)) + 2, 14)
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).text((1, 1), text, fill=255, font=font)
    scale = max(1, min(image.width // 320, image.width // size[0]))
    mask = mask.resize((size[0] * scale, size[1] * scale), Image.Resampling.NEAREST)
    image.paste("black", ((image.width - mask.width) // 2, int(top)), mask)


def _save(image, image_format, **options):
    output = BytesIO()
    image.save(output, image_format, **options)
    return output.getvalue()


def _escape(text):
    raw = text.encode("cp1252", "replace")
    for char in (b"\\", b"(", b")"):
        raw = raw.replace(char, b"\\" + char)
    return raw


def _build_pdf(pages, rows=(), font_size=0):
    """PDF mínimo escrito a mano; `rows` son los campos de la primera página."""
    objects = []

    def add(body=b""):
        objects.append(body)
        return len(objects)

    catalog, tree = add(), add()
    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    page_numbers = [add() for _ in pages]
    appearance = f"/Helv {font_size} Tf 0 g".encode()

    positions = {}
    for name, y in rows:
        positions.setdefault(name, []).append(y)

    fields, widgets = [], []
    for name, places in positions.items():
        field = add()
        head = b"/FT /Tx /T (%s) /DA (%s)" % (_escape(name), appearance)
        annotation = b"/Type /Annot /Subtype /Widget /F 4 /P %d 0 R /Rect [200 %d 500 %d]"
        if len(places) == 1:
            y = places[0]
            objects[field - 1] = b"<< %s %s >>" % (
                head,
                annotation % (page_numbers[0], y, y + 20),
            )
            widgets.append(field)
        else:
            kids = [
                add(b"<< %s /Parent %d 0 R >>" % (annotation % (page_numbers[0], y, y + 20), field))
                for y in places
            ]
            objects[field - 1] = b"<< %s /Kids [%s] >>" % (head, _refs(kids))
            widgets.extend(kids)
        fields.append(field)

    for index, (number, texts) in enumerate(zip(page_numbers, pages, strict=True)):
        stream = b"\n".join(
            b"BT /Helv 12 Tf %d %d Td (%s) Tj ET" % (x, y, _escape(text)) for x, y, text in texts
        )
        content = add(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
        annotations = b" /Annots [%s]" % _refs(widgets) if widgets and not index else b""
        objects[number - 1] = (
            b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %d %d] "
            b"/Resources << /Font << /Helv %d 0 R >> >> /Contents %d 0 R%s >>"
        ) % (tree, _PAGE_WIDTH, _PAGE_HEIGHT, font, content, annotations)

    form = b""
    if fields:
        form = (b" /AcroForm << /Fields [%s] /DA (%s) /DR << /Font << /Helv %d 0 R >> >> >>") % (
            _refs(fields),
            appearance,
            font,
        )
    objects[catalog - 1] = b"<< /Type /Catalog /Pages %d 0 R%s >>" % (tree, form)
    objects[tree - 1] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (
        len(page_numbers),
        _refs(page_numbers),
    )

    output = bytearray(b"%PDF-1.7\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(output)
    output += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    output += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    output += b"trailer\n<< /Size %d /Root %d 0 R >>\n" % (len(objects) + 1, catalog)
    output += b"startxref\n%d\n%%%%EOF\n" % xref
    return bytes(output)


def _refs(numbers):
    return b" ".join(b"%d 0 R" % number for number in numbers)
