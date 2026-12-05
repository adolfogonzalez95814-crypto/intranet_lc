# Tasks: Fundación del proyecto (esqueleto)

**Input**: `specs/001-fundacion/` (spec.md, plan.md, research.md, data-model.md, quickstart.md)

**Prerequisites**: plan.md, spec.md, data-model.md, research.md

**Tests**: OBLIGATORIOS (constitución art. II). Cada historia empieza con sus tests, que deben FALLAR antes de implementar.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: se puede ejecutar en paralelo (archivos distintos, sin dependencias abiertas)
- **[Story]**: historia a la que pertenece (US1, US2, US3)
- Un commit por tarea (Conventional Commits con ID, p. ej. `feat(core): T010 ...`)

---

## Phase 1: Setup

**Purpose**: proyecto uv, configuración y herramientas de calidad

- [X] T001 Crear el proyecto con uv en `pyproject.toml` (Python 3.13, Django 5.2) y agregar con `uv add`: `mysqlclient`, `gunicorn`, `whitenoise`; dev: `pytest`, `pytest-django`, `pytest-cov`, `ruff` (FR-001, FR-022)
- [X] T002 [P] Configurar en `pyproject.toml` pytest-django (`DJANGO_SETTINGS_MODULE=config.settings.dev`), cobertura con `--cov-fail-under=80` y ruff (FR-022)
- [X] T003 [P] Crear `compose.dev.yml` con MySQL 8.4 local (`utf8mb4`, `utf8mb4_0900_ai_ci`, `sql_mode` estricto de FR-006) (FR-007)
- [X] T004 [P] Crear `.env.example` con cada variable que lee la configuración, comentario en español y valor de ejemplo no secreto (FR-003)
- [X] T005 Crear el esqueleto de carpetas: `manage.py`, `config/{__init__,urls,wsgi}.py`, `config/settings/__init__.py`, `apps/accounts/`, `apps/core/` con sus `__init__.py`, `apps.py` y `tests/` (plan: Source Code)

---

## Phase 2: Foundational (bloquea todas las historias)

**Purpose**: settings por entorno y conexión MySQL

- [X] T006 Escribir en `tests/test_settings_env.py` los tests RED: `prod` sin cada variable obligatoria de FR-004 lanza `ImproperlyConfigured` nombrándola; `DB_PORT` por defecto `3306`; `dev` usa los defaults permitidos de FR-002 y exige credenciales de BD; `prod` con `DEBUG` falso, cookies `Secure`, `SECURE_PROXY_SSL_HEADER` y `CSRF_TRUSTED_ORIGINS` tomado solo de la variable de entorno (FR-002, FR-004, FR-005)
- [X] T007 Implementar `config/settings/base.py` con helper `env(name, default=None, required=False)`, `TIME_ZONE="America/Mexico_City"`, `USE_TZ=True`, `LANGUAGE_CODE="es-mx"`, `AUTH_USER_MODEL="accounts.User"`, `INSTALLED_APPS` con `apps.accounts` (creada en T005), MySQL (`OPTIONS` charset, `init_command` con `sql_mode` estricto y `SET NAMES utf8mb4 COLLATE utf8mb4_0900_ai_ci`, `CONN_MAX_AGE=60`, `CONN_HEALTH_CHECKS=True`, `TEST` con mismo charset/colación), WhiteNoise y `STATIC_ROOT` (FR-002, FR-006, FR-008, FR-028)
- [X] T008 [P] Implementar `config/settings/dev.py` (defaults de FR-002) y `config/settings/prod.py` (obligatorias de FR-004, `DEBUG=False`, cookies `Secure`, `SECURE_PROXY_SSL_HEADER`, `CSRF_TRUSTED_ORIGINS`) hasta dejar T006 en verde (FR-002, FR-004, FR-005)

**Checkpoint**: settings verdes; las historias pueden empezar.

---

## Phase 3: User Story 1 - Arrancar el proyecto en local con su base de datos (P1) 🎯 MVP

**Goal**: el proyecto arranca, migra contra MySQL y permite crear una cuenta de TI con correo.

**Independent Test**: seguir README y `.env.example`; `migrate` sin errores; `createsuperuser` pide correo y contraseña, y `Ana@Empresa.com ` se guarda como `ana@empresa.com`; repetir con otra capitalización se rechaza.

### Tests for User Story 1 (RED primero)

- [X] T009 [P] [US1] Escribir en `apps/accounts/tests/test_models.py` los tests RED de `User` y `UserManager`: normaliza `email` (strip + minúsculas completo), único tras normalizar, rechaza vacío/mal formado/duplicado con mensaje de validación en español sin crear cuenta, `create_superuser` activa `is_staff` e `is_superuser`, `REQUIRED_FIELDS == []`, `username` inexistente; campo `User.email` según data-model.md `User.email` (FR-009, FR-010, FR-011)
- [X] T010 [P] [US1] Escribir en `apps/accounts/tests/test_commands.py` el test RED de `createsuperuser` (`call_command` con correo y contraseña, sin pedir username) y en `apps/accounts/tests/test_admin.py` el test RED de que `/admin/` lista cuentas por correo sin campo de usuario para una cuenta de TI (FR-011, FR-012)
- [X] T011 [P] [US1] Escribir en `apps/core/tests/test_i18n.py` el test RED de zona horaria `America/Mexico_City` y textos de `/admin/login/` en español (FR-028)

### Implementation for User Story 1

- [X] T012 [US1] Implementar `User` y `UserManager` en `apps/accounts/models.py` (`db_table="users"`, `AbstractUser` con `username=None`, `USERNAME_FIELD="email"`, `use_in_migrations=True`, `save()` normalizador) siguiendo `docs/ARQUITECTURA.md` §11.1; `User.email` y demás campos según data-model.md `User.email`, `User.is_staff`, `User.is_superuser` (FR-009, FR-010, FR-011)
- [X] T013 [US1] Generar `apps/accounts/migrations/0001_initial.py` con `makemigrations` (primera migración del proyecto, tras declarar `AUTH_USER_MODEL`) y aplicar `migrate` contra MySQL local (FR-009)
- [X] T014 [US1] Registrar `User` en `apps/accounts/admin.py` con `UserAdmin` ajustado a correo (sin `username`; `add_fieldsets` con correo y contraseña) y cablear `config/urls.py` con `/admin/` hasta dejar T009–T011 en verde (FR-012)
- [X] T015 [P] [US1] Escribir `README.md` en español: arranque local, tests y construcción de la imagen (FR-025)
- [X] T016 [US1] Validar US1 con `quickstart.md` pasos 1–4 y 8; verificar en MySQL que la BD usa `utf8mb4`/`utf8mb4_0900_ai_ci` y `sql_mode` estricto (AC1)

**Checkpoint**: US1 funcional e independiente (MVP).

---

## Phase 4: User Story 2 - Ver el layout base de la intranet (P2)

**Goal**: layout base y público con tokens, errores 403/404/500, logo que alterna la barra lateral, todo local.

**Independent Test**: `ui-verifier` mide `design/mockups/005-expedientes-rh/empleados.html` contra la página de inicio a 1920×1080 sin diferencias fuera de tolerancia; 0 peticiones externas.

### Tests for User Story 2 (RED primero)

- [X] T017 [P] [US2] Escribir en `tests/test_no_hardcoded_colors.py` el test RED que recorre CSS y plantillas propias (incluido `style="…"`) y falla con `archivo:línea` ante hex, `rgb(a)`, `hsl(a)`, nombres de color (lista cerrada en el test: los 16 básicos de CSS más `gray`/`grey`, `orange`, `pink`, `brown`; se permiten `transparent`, `currentColor`, `inherit`) o `font-family` sin `var(--…)`, excluyendo `tokens.css`, `themes/`, `*.min.css`, `*.min.js` y `static/fonts/`; y su propio test RED con archivo temporal (FR-021)
- [X] T018 [P] [US2] Escribir en `apps/core/tests/test_views.py` los tests RED: `/` (`core:home`) usa `core/home.html` sobre `base.html`, muestra "Bienvenido a la Intranet LC", "Nombre Apellido", "Rol del usuario", "Home" con `aria-current="page"`, "Empleados/Usuarios" sin `href`, "Cerrar sesión" con `aria-disabled="true"`, atributos `data-ui` del plan, `lang="es"`, `data-theme=""`, logo como `<button>` con `aria-expanded`/`aria-controls`, y ningún recurso externo (FR-013, FR-014, FR-015, FR-020, FR-026, FR-027)
- [X] T019 [P] [US2] Escribir en `apps/core/tests/test_errors.py` los tests RED: 404 y 403 (`PermissionDenied` y POST sin CSRF) con los textos exactos de FR-016 sobre `base_public.html` y enlace/botón "Ir al inicio"; la 500 autónoma (`handler500`) con su texto, sin consultar BD (`assertNumQueries(0)`) ni heredar plantillas, probada con `Client(raise_request_exception=False)` ante una vista que lanza excepción y con `DEBUG=False` (FR-016)
- [X] T020 [P] [US2] Escribir en `apps/core/tests/test_context_processors.py` el test RED de que el context processor `theme` devuelve `theme_slug` vacío (FR-013)

### Implementation for User Story 2

- [X] T021 [P] [US2] Crear `static/css/tokens.css` con exactamente las variables y valores de `design/tokens.md` y `static/css/themes/.gitkeep` (FR-018)
- [X] T022 [P] [US2] Descargar y versionar recursos locales: Bootstrap 5.3.x (`static/css/bootstrap.min.css`, `static/js/bootstrap.bundle.min.js`), `static/js/htmx.min.js`, Inter `.woff2` 400/500/600/700 y Material Symbols Outlined en `static/fonts/`, `static/img/logo.svg` provisional y versiones/licencias en `static/LICENSES/` (FR-020)
- [X] T023 [US2] Crear `static/css/bootstrap-bridge.css` (según `docs/ARQUITECTURA.md` §11.4) y `static/css/app.css` (layout: barra lateral 256 px, topbar 64 px, píldora activa, foco, hover, tarjeta, páginas de error; solo `var(--…)`; sección 001 de `design/mockups/README.md`) (FR-019, criterios visuales 1–9)
- [X] T024 [US2] Implementar `apps/core/context_processors.py` (`theme`), `templates/partials/{_head,_sidebar,_topbar}.html`, `templates/base.html` y `templates/base_public.html` con `lang="es"`, `data-theme="{{ theme_slug }}"`, `data-ui` del mapa, script inline en `<head>` que aplica el estado inicial (`matchMedia('(min-width:1280px)')` + `localStorage`) (FR-013, FR-014, FR-026, FR-027)
- [X] T025 [US2] Implementar `static/js/app.js` (solo el botón del logo: alterna clase, actualiza `aria-expanded`, guarda en `localStorage`) (FR-027)
- [X] T026 [US2] Implementar `apps/core/views.py` (`home`, `health` aún no) y `apps/core/urls.py` (`core:home`), `apps/core/templates/core/home.html` con la tarjeta de bienvenida, y registrar `apps.core` y el context processor en `config/settings/base.py` y `config/urls.py` (FR-015)
- [X] T027 [P] [US2] Crear `templates/errors/{403,404}.html` sobre `base_public.html` y `templates/errors/500.html` autónoma (mismas hojas de estilo, sin herencia ni contexto) y cablear `handler403/404/500` en `config/urls.py` y `CSRF_FAILURE_VIEW` (FR-016)
- [X] T028 [US2] Dejar en verde T017–T020 y ejecutar la suite completa con `uv run pytest -q --cov`; ajustar CSS/plantillas que el test de colores señale (FR-021, FR-022)
- [X] T029 [US2] Cierre visual: delegar en `ui-verifier` la medición de la página de inicio a 1920×1080 contra `design/mockups/005-expedientes-rh/empleados.html` (mapa sección 001), comprobar 0 peticiones externas y guardar capturas aprobadas en `specs/001-fundacion/capturas/`; cada diferencia se corrige o se anota en `design/mockups/README.md` (SC-002, SC-003)

**Checkpoint**: US1 y US2 funcionan de forma independiente.

---

## Phase 5: User Story 3 - Desplegar y comprobar la salud del contenedor (P3)

**Goal**: endpoint de salud, imagen Docker, compose de referencia y CI.

**Independent Test**: construir la imagen, levantarla con el MySQL local y `GET /salud/` → 200 `{"status":"ok"}` y contenedor *healthy*; un PR de prueba ejecuta ruff y pytest.

### Tests for User Story 3 (RED primero)

- [x] T030 [US3] Escribir en `apps/core/tests/test_health.py` el test RED de `/salud/` (`core:health`): 200, cuerpo exacto `{"status": "ok"}`, sin sesión, `assertNumQueries(0)`, sin cabeceras propias de versión/configuración (FR-017)

### Implementation for User Story 3

- [x] T031 [US3] Implementar `health` en `apps/core/views.py` (`JsonResponse({"status": "ok"})`, sin BD ni autenticación, marcada como pública con un comentario/atributo explícito para que la spec 002 la exceptúe del login obligatorio) y su ruta `/salud/` en `apps/core/urls.py` hasta dejar T030 en verde (FR-017)
- [x] T032 [P] [US3] Crear `Dockerfile` multi-stage (builder con cabeceras MySQL y `uv sync --no-dev --frozen`; final `python:3.13-slim`, usuario no root, `collectstatic`, `HEALTHCHECK` contra `/salud/`, Gunicorn con 2 workers) y `.dockerignore` (FR-023)
- [x] T033 [P] [US3] Crear `deploy/compose.yml` genérico de referencia para el NAS con `mem_limit` ~512 MB y `env_file` externo (FR-023)
- [x] T034 [P] [US3] Crear `.github/workflows/ci.yml`: push y PR, servicio `mysql:8.4`, `uv sync --frozen`, `ruff format --check`, `ruff check`, `pytest` (FR-024)
- [x] T035 [US3] Validar US3 con `quickstart.md` pasos 9 y 11: construir imagen, *healthy* en < 60 s, `/salud/` en 200 con MySQL detenido, uso < 512 MB en reposo (`docker stats` 60 s después del arranque, sin tráfico), y PR de prueba en rojo ante un color fijo (SC-004, SC-006) — *evidencia: imagen healthy en 10 s, 90 MiB en reposo; CI en rojo ante `#ff0000` en `static/css/app.css:329`, run 47554677795 (rama de prueba `test/ci-color-fijo`, ya borrada), con ruff en verde y 65 tests en verde*

**Checkpoint**: las tres historias completas.

---

## Phase 6: Polish & Cross-Cutting

- [x] T036 [P] Reemplazar `docs/ARQUITECTURA.md` §11.1 por la ruta real de `apps/accounts/models.py` (regla de §11) y actualizar `CONTEXTO_PROYECTO.md` con el estado de la spec 001
- [x] T037 Pasada final: `uv run pytest -q --cov` (≥ 80 %), `ruff` sin reportes, `quickstart.md` completo (SC-001, SC-005) y `git status` limpio de `.env*`

---

## Dependencies & Execution Order

- **Setup (F1)** → **Foundational (F2)** → historias. F2 bloquea todo.
- **US1 (P1)**: tras F2; es el MVP. T012 → T013 → T014; T015 en paralelo.
- **US2 (P2)**: tras F2; técnicamente independiente de US1, pero T026 usa `config/urls.py` (cableado en T014): ejecutar después de US1 para evitar conflictos.
- **US3 (P3)**: tras F2; T031 depende de T026 (`views.py`/`urls.py`); T032–T034 son independientes.
- Dentro de cada historia: tests RED → implementación → verde → commit.
- **Polish** al final.

## Parallel Opportunities

- F1: T002, T003, T004 juntos tras T001.
- US1: T009, T010, T011 (tests); T015 junto a la implementación.
- US2: T017–T020 (tests); T021, T022 y T027 en paralelo.
- US3: T032, T033, T034 en paralelo.

## Implementation Strategy

- **MVP**: F1 + F2 + US1 (T001–T016): proyecto que arranca, migra y crea cuentas de TI con correo.
- **Incremental**: US2 (layout, cierre visual con `ui-verifier`) → US3 (imagen, salud, CI) → Polish.
- Un commit por tarea; tras cada historia con interfaz, verificación visual (US2).
