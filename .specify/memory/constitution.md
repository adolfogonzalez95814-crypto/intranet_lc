# Intranet LC Constitution

## Core Principles

### I. Spec primero para funcionalidades; ODD para cambios pequeños

Toda funcionalidad nueva MUST tener una spec aprobada en `specs/` antes de implementarse.
Un cambio va por ODD, sin spec, solo si cumple todo lo siguiente: corrige un bug o ajusta algo
existente (texto, estilo, validación, consulta lenta); no crea modelos ni migraciones; no crea
pantallas ni flujos nuevos; no cambia el catálogo de permisos, los roles ni las reglas de
`docs/PERMISOS.md`; no agrega dependencias. Si falla uno solo, es funcionalidad y MUST seguir
spec-kit. Ante la duda se MUST preguntar al usuario. Si un bug revela que una spec estaba mal, el
mismo commit MUST corregir `spec.md`.

### II. TDD obligatorio (NON-NEGOTIABLE)

Toda tarea y todo cambio ODD MUST empezar con un test que falla (rojo), seguido de la
implementación (verde) y el refactor. Las tareas generadas por `/speckit.tasks` MUST ubicar los
tests antes de la implementación que cubren. Los tests MUST verificar el comportamiento por la
interfaz pública, no el almacenamiento interno.

### III. Simplicidad: stack fijo

El stack es Python 3.13, Django 5.2, MySQL 8.4, HTMX, Bootstrap 5.3 y uv. Toda dependencia nueva
MUST justificarse en `plan.md` y contar con aprobación del usuario. No se escribe JavaScript
propio salvo que la spec lo justifique. Las extensiones previstas en `docs/PERMISOS.md` §14 no
se implementan hasta que se necesiten.

### IV. Permisos: una sola puerta

`docs/PERMISOS.md` es vinculante. Toda decisión de acceso MUST pasar por `authorize()`; los
listados MUST usar `scope_filter()`; el resultado por defecto MUST ser denegar. La lógica de
negocio, incluido `authorize()`, MUST NOT usar `is_superuser`, `is_staff`, `Group` ni
`Permission` de Django. Cambiar el catálogo, los roles o las reglas exige actualizar
`docs/PERMISOS.md` y pasa por spec. Todo cambio que toque `apps/authz` MUST tener revisión
independiente.

### V. Capas

Las vistas MUST ser delgadas. Las lecturas MUST vivir en `selectors.py` y las escrituras en
`services.py`. Las vistas MUST NOT usar `Model.objects`. La estructura de `docs/ARQUITECTURA.md`
es la referencia.

### VI. Interfaz

MUST NOT haber colores ni fuentes fijos fuera de `static/css/tokens.css` y `static/css/themes/`;
el estilo propio usa solo `var(--…)`. HTMX sigue `docs/ARQUITECTURA.md` §9.1: un parcial por
componente en la carpeta de su app, la página completa los incluye con `{% include %}` sin
duplicar HTML, y una sola vista devuelve el parcial si la petición trae `HX-Request` y la página
completa si no. `{% if_can %}` solo muestra u oculta; la protección real está en el backend. Los
bocetos de Stitch (Tailwind) son solo referencia visual; la implementación usa Bootstrap.

### VII. Seguridad

El agente MUST NOT leer ni editar `.env*`, MUST NOT tocar `private_media/` ni nada de producción,
MUST NOT conectarse a la BD de producción y MUST NOT ejecutar `git push`; el push lo hace el
usuario. Solo el personal de TI tiene `is_staff = True`, y ese campo solo controla el acceso a
la consola de TI (`/admin`).

### VIII. Auditoría

Las acciones listadas en `docs/PERMISOS.md` §10 MUST registrarse siempre en `audit_log`
mediante `log_event()` dentro de los `services`. Esa lista es la única fuente: si cambia, se
actualiza allí. Los cambios de la consola de TI quedan en `django_admin_log`.

### IX. Convenciones

La interfaz, las specs y los comentarios MUST estar en español; el código (identificadores) en
inglés. Los commits MUST seguir Conventional Commits, uno por tarea: con ID de tarea si viene de
spec-kit (`feat(auth): T014 login con correo`) y sin ID si es ODD
(`fix(documents): descarga fallaba con nombres con acentos`).

### X. Definición de terminado

Una tarea está terminada solo si: los tests pasan en verde; `ruff format` y `ruff check` no
reportan nada; la cobertura de `apps/authz` es 100 % y la del resto es ≥ 80 %; y la spec y el
`tasks.md` están actualizados (casillas marcadas, spec corregida si aplica).

## Flujo de trabajo y calidad

- Funcionalidades: `/speckit.specify` → `/speckit.clarify` → `/speckit.plan` → `/speckit.tasks`
  → `/speckit.analyze` → `/speckit.implement`.
- Comandos de verificación: `uv run pytest -q -x --tb=short` y
  `uv run ruff format . && uv run ruff check --fix .`.
- Lo que ya está en `specs/` no se duplica en memoria; solo decisiones, problemas y cierres.

## Restricciones adicionales

Despliegue con Docker Compose en un NAS; MySQL en un Windows Server aparte. Los documentos
`docs/ARQUITECTURA.md` y `docs/PERMISOS.md` complementan esta constitución; en caso de conflicto
prevalece esta constitución y el conflicto MUST resolverse enmendando el documento.

## Governance

Esta constitución prevalece sobre otras prácticas del proyecto. Una enmienda MUST documentarse
en un commit propio, ser aprobada por el usuario e incluir, si aplica, el plan de migración de
specs y tareas afectadas. El versionado es semántico: MAJOR para eliminar o redefinir principios
de forma incompatible, MINOR para añadir principios o ampliar guía de forma material, PATCH
para aclaraciones. Todo plan, revisión y PR MUST verificar el cumplimiento de estos artículos;
toda complejidad añadida MUST justificarse en `plan.md`. La guía operativa diaria está en
`AGENTS.md`.

**Version**: 1.0.0 | **Ratified**: 2026-11-30 | **Last Amended**: 2026-11-30
