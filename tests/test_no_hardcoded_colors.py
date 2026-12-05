"""Ningún color ni fuente fijos fuera de tokens.css y themes/ (FR-021)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Lista cerrada: los 16 colores básicos de CSS más gray/grey, orange, pink y brown.
COLOR_NAMES = (
    "black silver gray grey white maroon red purple fuchsia green lime olive yellow navy "
    "blue teal aqua orange pink brown"
).split()
ALLOWED = ("transparent", "currentcolor", "inherit")

HEX = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b")
FUNC = re.compile(r"\b(?:rgba?|hsla?)\(", re.IGNORECASE)
NAME = re.compile(r"(?<![\w#.-])(" + "|".join(COLOR_NAMES) + r")(?![\w-])", re.IGNORECASE)
FONT_FAMILY = re.compile(r"(?<![\w-])font-family\s*:(?!\s*var\(--)", re.IGNORECASE)
COMMENT = re.compile(r"/\*.*?\*/|<!--.*?-->|\{#.*?#\}", re.DOTALL)
# @font-face declara el nombre de una familia local; no es un uso de fuente fija.
FONT_FACE = re.compile(r"@font-face\s*\{[^}]*\}", re.DOTALL | re.IGNORECASE)


def _blank(match):
    """Reemplaza el texto conservando los saltos de línea para no mover los números de línea."""
    return re.sub(r"[^\n]", " ", match.group(0))


def is_excluded(path, root):
    rel = path.relative_to(root).as_posix()
    return (
        rel == "static/css/tokens.css"
        or rel.startswith("static/css/themes/")
        or rel.startswith("static/fonts/")
        or path.name.endswith((".min.css", ".min.js"))
    )


def project_files(root):
    """CSS y plantillas propias."""
    files = []
    for pattern in ("static/css/**/*.css", "templates/**/*.html", "apps/*/templates/**/*.html"):
        files.extend(p for p in root.glob(pattern) if p.is_file())
    return sorted(p for p in files if not is_excluded(p, root))


def find_violations(files, root):
    found = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        text = COMMENT.sub(_blank, text)
        text = FONT_FACE.sub(_blank, text)
        for number, line in enumerate(text.splitlines(), start=1):
            for regex, what in (
                (HEX, "color hexadecimal"),
                (FUNC, "color rgb/hsl"),
                (NAME, "nombre de color"),
                (FONT_FAMILY, "font-family sin var(--…)"),
            ):
                match = regex.search(line)
                if match and match.group(0).lower() not in ALLOWED:
                    rel = path.relative_to(root).as_posix()
                    found.append(f"{rel}:{number}: {what}: {match.group(0)}")
    return found


def test_project_has_no_hardcoded_colors_or_fonts():
    violations = find_violations(project_files(ROOT), ROOT)
    assert not violations, "Colores o fuentes fijos:\n" + "\n".join(violations)


def _write(root, rel, content):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def test_detector_reports_file_and_line(tmp_path):
    _write(tmp_path, "static/css/app.css", "a {\n  color: #fff;\n}\nb { color: rgba(0,0,0,.5) }\n")
    _write(
        tmp_path,
        "templates/x.html",
        '<p style="color: red">x</p>\n<i style="background:hsl(1,2%,3%)">\n',
    )
    _write(tmp_path, "static/css/more.css", "p { font-family: Arial, sans-serif; }\n")
    found = find_violations(project_files(tmp_path), tmp_path)
    assert any(v.startswith("static/css/app.css:2:") for v in found)
    assert any(v.startswith("static/css/app.css:4:") for v in found)
    assert any(v.startswith("templates/x.html:1:") for v in found)
    assert any(v.startswith("templates/x.html:2:") for v in found)
    assert any(v.startswith("static/css/more.css:1:") for v in found)


def test_detector_allows_tokens_themes_fonts_min_and_safe_values(tmp_path):
    _write(tmp_path, "static/css/tokens.css", ":root { --c: #fff; font-family: Inter; }\n")
    _write(tmp_path, "static/css/themes/navidad.css", "[data-theme] { --c: #b91c1c; }\n")
    _write(tmp_path, "static/css/bootstrap.min.css", "a{color:#fff}\n")
    _write(tmp_path, "static/fonts/x.css", "a{color:red}\n")
    _write(
        tmp_path,
        "static/css/app.css",
        "/* white #fff */\n@font-face { font-family: 'Inter'; src: url(x.woff2); }\n"
        "a { color: var(--color-text); background: transparent; border-color: currentColor;\n"
        "  font-family: var(--font-base); white-space: nowrap; }\n"
        ".text-red-ish { color: inherit }\n",
    )
    _write(
        tmp_path,
        "templates/ok.html",
        '<a href="#" class="x" style="color: var(--color-link)">a</a>\n',
    )
    assert find_violations(project_files(tmp_path), tmp_path) == []
