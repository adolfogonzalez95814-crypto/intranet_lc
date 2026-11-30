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
el estilo propio usa solo `var(--…)`. HTMX MUST seguir las convenciones de
`docs/ARQUITECTURA.md` §9.1. `{% if_can %}` solo muestra u oculta; la protección real está en el
backend. Los bocetos son solo referencia visual; sus diferencias en `design/mockups/README.md`
mandan sobre el boceto.

### VII. Seguridad

El agente MUST NOT leer ni editar `.env*`, MUST NOT tocar `private_media/` ni nada de producción,
MUST NOT conectarse a la BD de producción y MUST NOT ejecutar `git push`; el push lo hace el
usuario. El agente MUST NOT desactivar ni saltarse los hooks de git (`.githooks/`, sin
`--no-verify`) ni modificar sus propias restricciones (`.pi/permissions.json`). Solo el personal de TI tiene `is_staff = True`, y ese campo solo controla el acceso a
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
`tasks.md` están actualizados (casillas marcadas, spec corregida si aplica). Una historia con
interfaz además MUST tener en su `spec.md` una sección "Criterios visuales", pasar la
verificación del subagente `ui-verifier` (ego-browser contra su referencia visual: el boceto o, si
no hay, una pantalla aprobada; `docs/ARQUITECTURA.md` §9.4) sin diferencias abiertas, y dejar sus capturas en `specs/NNN-*/capturas/` para la
aprobación del usuario en el PR.

## Flujo de trabajo

El flujo de spec-kit, los comandos, el procedimiento de ODD, la verificación visual y las reglas
de ahorro de tokens están en `AGENTS.md` (guía operativa). Lo que ya está en `specs/` no se
duplica en la memoria de engram.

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

**Version**: 1.2.1 | **Ratified**: 2026-11-30 | **Last Amended**: 2026-11-30

<!-- 1.1.0 (MINOR): art. X agrega la verificación visual a la definición de terminado.
     1.2.0 (MINOR): art. VII prohíbe saltarse hooks y editar las propias restricciones; art. VI y
     "Flujo de trabajo" remiten a ARQUITECTURA.md y AGENTS.md en lugar de duplicarlos.
     1.2.1 (PATCH): art. X aclara que las pantallas sin boceto se verifican contra una pantalla aprobada. -->
