# Implementation Plan: Fundación del proyecto (esqueleto)

**Branch**: `001-fundacion` | **Date**: 2026-11-30 | **Spec**: [spec.md](spec.md)

**Input**: `specs/001-fundacion/spec.md`

## Summary

Esqueleto Django 5.2 sin lógica de negocio: configuración por entorno, conexión MySQL 8.4, `User`
con correo como identificador (antes de la primera migración), layout base y público con los
tokens de `design/tokens.md`, páginas 403/404/500, endpoint de salud de "vida", recursos
estáticos locales, test anti-colores-fijos, Dockerfile, `deploy/compose.yml` y CI. Decisiones en
[research.md](research.md).

## Technical Context

**Language/Version**: Python 3.13 · Django 5.2 LTS (fijo)
**Primary Dependencies**: Django, HTMX, Bootstrap 5.3 (fijo). Nuevas (justificadas en Complexity Tracking, **aprobadas por el usuario el 2026-11-30**): `mysqlclient`, `gunicorn`, `whitenoise`; dev: `pytest`, `pytest-django`, `pytest-cov`, `ruff`
**Storage**: MySQL 8.4 (fijo). Modelo nuevo: `accounts.User` (→ [data-model.md](data-model.md)); archivos en `private_media/`: no
**Testing**: pytest-django; cobertura ≥ 80 % (`--cov-fail-under=80`); verificación visual con `ui-verifier` (historia 2)
**Target Platform**: Docker Compose en NAS (~4 GB RAM) + MySQL en Windows Server (fijo)
**Project Type**: Monolito web Django con plantillas en servidor (fijo)
**Apps afectadas**: `apps/accounts` (modelo, manager, admin mínimo), `apps/core` (vistas home y salud, errores, context processor `theme`)
**Permisos**: ninguno (la spec 004 los crea)
**Rutas nuevas**: ver tabla
**Constraints**: tests contra MySQL de desarrollo/CI (FR-008); imagen sin herramientas de desarrollo; < 512 MB en reposo

| URL | Método | Permiso | Plantilla / respuesta |
|---|---|---|---|
| `/` (`core:home`) | GET | público (la 002 lo hará privado) | `core/home.html` sobre `base.html` |
| `/salud/` (`core:health`) | GET | público siempre; sin BD | `JsonResponse({"status": "ok"})`, sin plantilla |
| `/admin/` | — | `is_staff` (solo consola de TI) | Django admin sin personalizar (FR-012) |
| 403 / 404 / 500 | — | público | `templates/errors/{403,404,500}.html` sobre `base_public.html`; la 500 es HTML autónomo con las mismas hojas de estilo, sin contexto ni BD |

## Constitution Check

| Artículo | Resultado |
|---|---|
| I Spec primero | Cumple: hay spec. |
| II TDD | Cumple: `tasks.md` pondrá cada test antes de su implementación (settings, `User`, salud, errores, colores, CI). |
| III Stack fijo / JS propio | Cumple con justificación: dependencias en Complexity Tracking; único JS propio: botón del logo (FR-027). |
| IV Permisos | N/A (sin datos de negocio); `is_staff`/`is_superuser` solo existen en el modelo. |
| V Capas | Cumple: vistas delgadas; sin `Model.objects` en vistas. |
| VI Interfaz | Cumple: colores/fuentes solo en `tokens.css`; el test FR-021 lo hace cumplir. |
| VII Seguridad | Cumple: solo se versiona el archivo de entorno de ejemplo. |
| VIII Auditoría | N/A: ninguna acción de PERMISOS §10. |
| IX Convenciones | Cumple. |
| X Terminado | Planeado: ruff, cobertura, `ui-verifier` y capturas en `capturas/`. |

Re-evaluación tras el diseño: sin cambios ni violaciones.

## Project Structure

### Documentation (this feature)

```text
specs/001-fundacion/
├── plan.md  research.md  data-model.md  quickstart.md
└── tasks.md             # /speckit.tasks (no se crea aquí)
```

Sin `contracts/`: no hay API; la tabla de rutas la sustituye.

### Source Code (repository root)

```text
manage.py  pyproject.toml  uv.lock  README.md  Dockerfile  compose.dev.yml  (+ archivo de entorno de ejemplo)
config/ settings/{base,dev,prod}.py  urls.py  wsgi.py
apps/accounts/  models.py (User, UserManager)  admin.py  migrations/0001_initial.py  tests/
apps/core/      views.py  urls.py  context_processors.py  templates/core/home.html  tests/
templates/      base.html  base_public.html  partials/_head.html _sidebar.html _topbar.html  errors/
static/css/     tokens.css  bootstrap-bridge.css  app.css  themes/.gitkeep
static/css/     bootstrap.min.css
static/js/      htmx.min.js  bootstrap.bundle.min.js  app.js (solo el botón del logo)
static/fonts/   Inter *.woff2, Material Symbols Outlined   static/img/logo.svg   static/LICENSES/ (licencias y versiones de terceros)
deploy/compose.yml
.github/workflows/ci.yml
tests/          test_no_hardcoded_colors.py  test_settings_env.py
```

**Structure Decision**: la de `docs/ARQUITECTURA.md` §3 limitada a lo que esta spec crea. Tests por app; los transversales (colores, settings) en `tests/` raíz.

## Decisiones de diseño clave

- **Settings**: `base.py` lee todo con un helper propio `env(name, default=None, required=False)` (sin `django-environ`); `prod.py` marca obligatorias las variables de FR-004 (`SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`), fija `SECURE_PROXY_SSL_HEADER` y lanza `ImproperlyConfigured` nombrando la variable. `DEBUG` falso y cookies `Secure` en prod.
- **MySQL**: `OPTIONS` con `charset=utf8mb4` y `init_command` que fija `sql_mode` estricto y `SET NAMES utf8mb4 COLLATE utf8mb4_0900_ai_ci`; `CONN_MAX_AGE=60`, `CONN_HEALTH_CHECKS=True`; `TEST` con el mismo charset y colación.
- **User**: código de `ARQUITECTURA.md` §11.1 (modelo, manager, `save` normalizador). Al cerrar la spec, §11.1 se reemplaza por la ruta real (regla de §11).
- **Layout**: `base.html` y `base_public.html` independientes que comparten `partials/_head.html` (CSS, `data-theme="{{ theme_slug }}"`); el context processor `theme` devuelve cadena vacía en esta spec. Atributos `data-ui` según el mapa de `design/mockups/README.md` (sección 001): `topbar`, `logo`, `company`, `sidebar`, `user-block`, `avatar`, `user-name`, `user-role`, `nav`, `nav-item` (el activo con `aria-current="page"`), `logout`, `content`. Los textos de ejemplo no se comparan; la medición se hace con la lateral visible (estado inicial a 1920 px).
- **Barra lateral**: el logo es un `<button>` con `aria-expanded`/`aria-controls`; `app.js` (pocas líneas) alterna una clase y guarda la elección en `localStorage`; un script inline mínimo en `<head>` aplica el estado antes de pintar (inicial según `matchMedia('(min-width:1280px)')`).
- **Estáticos**: `STATIC_ROOT` + WhiteNoise.
- **Zona horaria e idioma (FR-028)**: `TIME_ZONE = "America/Mexico_City"`, `USE_TZ = True`, `LANGUAGE_CODE = "es-mx"`.
- **Marcadores (FR-014/FR-015)**: "Home" (activo, enlaza a `core:home`) y "Empleados/Usuarios" (inerte); avatar con ícono `person`; "Cerrar sesión" con `aria-disabled`; tarjeta de bienvenida en el inicio.
- **Test de colores (FR-021)**: recorre CSS y plantillas propias (incluidos `style="…"`) buscando hex, `rgb(a)`, `hsl(a)`, nombres de color (salvo `transparent`, `currentColor`, `inherit`) y `font-family` sin `var(--…)`; excluye `tokens.css`, `themes/`, `*.min.css`, `*.min.js` y `static/fonts/`; reporta `archivo:línea`. Tiene su propio test (RED con archivo temporal).
- **CI**: servicio `mysql:8.4`, `uv sync --frozen`, `ruff format --check`, `ruff check`, `pytest`.
- **Docker**: multi-stage (builder con cabeceras de MySQL y `uv sync --no-dev`; final `python:3.13-slim`), usuario no root, `HEALTHCHECK` contra `/salud/`, Gunicorn con 2 workers.

## Complexity Tracking

| Dependencia | Por qué es necesaria | Alternativa rechazada |
|---|---|---|
| `mysqlclient` | Conector MySQL oficial de Django | `PyMySQL`: sin soporte oficial |
| `gunicorn` | Servidor WSGI pedido por arquitectura (2 workers) | `runserver` no es apto para producción |
| `whitenoise` | Sirve `static/` desde Gunicorn sin exigir Nginx en el NAS | Nginx obligatorio: otro contenedor y más RAM en el NAS compartido |
| `pytest`, `pytest-django`, `pytest-cov`, `ruff` (dev) | Pruebas, cobertura ≥ 80 % y formato/lint (art. II y X) | `unittest`: sin umbral de cobertura ni estilo del proyecto |
