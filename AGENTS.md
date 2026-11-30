# Intranet LC

Intranet corporativa (login, expedientes de RH, roles y permisos, documentos electrónicos). Monolito **Django 5.2 + HTMX + Bootstrap 5.3 + MySQL 8.4**, Python 3.13. Se despliega con Docker Compose en un NAS; MySQL vive en un Windows Server aparte.

Idioma: habla con el usuario en **español**. Código en inglés; interfaz, specs y comentarios en español.

## Comandos

```bash
uv run pytest -q -x --tb=short      # tests (salida corta)
uv run ruff format . && uv run ruff check --fix .
uv run python manage.py runserver
uv run python manage.py makemigrations && uv run python manage.py migrate
```

## Reglas no negociables

1. **Spec primero para funcionalidades; ODD para cambios pequeños; TDD siempre.** Toda funcionalidad nueva necesita spec aprobada en `specs/`. Los bugs y ajustes pequeños (ver "Cambios pequeños con ODD") van sin spec. En ambos casos: test en rojo → implementación → verde → ruff → commit.
2. **Permisos:** `docs/PERMISOS.md` es vinculante. Toda decisión pasa por `authorize()`; los listados usan `scope_filter()`; denegar por defecto. Nunca uses `is_superuser`/`is_staff`, `Group` ni `Permission` de Django en lógica de negocio.
3. **Capas:** vistas delgadas. Lecturas en `selectors.py`, escrituras en `services.py`. **Nunca `Model.objects` en una vista.**
4. **Simplicidad:** stack fijo. No agregues dependencias sin justificarlas en `plan.md` y sin aprobación del usuario.
5. **Interfaz:** sin colores ni fuentes fijos fuera de `static/css/tokens.css` y `static/css/themes/`.
   **HTMX:** un parcial por componente (`_fila.html`, `_formulario.html`) en la carpeta de su app; la página completa los incluye con `{% include %}` (nunca dupliques su HTML); una sola vista sirve ambos casos: si la petición trae la cabecera `HX-Request` devuelve el parcial, si no la página completa. Nada de JavaScript propio salvo que la spec lo justifique.
6. **Seguridad:** no leas ni edites `.env*`, `private_media/` ni nada de producción. No te conectes a la BD de producción. **No hagas `git push`**: lo hace el usuario.
7. **Commits:** Conventional Commits, uno por tarea. Con ID si viene de spec-kit (`feat(auth): T014 login con correo`); sin ID si es ODD (`fix(auth): ...`).

## Dónde leer según la tarea

No leas todo: abre solo lo que la tarea necesita.

| Tarea | Leer |
|---|---|
| Cualquier sesión nueva | `mem_context` de engram + casillas del `tasks.md` activo |
| Permisos, roles, `apps/authz` | `docs/PERMISOS.md` |
| Arquitectura, capas, despliegue | `docs/ARQUITECTURA.md` (mientras no exista: `CONTEXTO_PROYECTO.md` §2–§6 y §15) |
| Una spec concreta | `specs/NNN-*/spec.md`, `plan.md`, `tasks.md` |
| Decisiones pendientes o historial | `CONTEXTO_PROYECTO.md` §12, §14, §15 |
| Interfaz | `design/tokens.md` y `design/mockups/NNN-*/` (referencia visual; Stitch usa Tailwind, aquí es Bootstrap) |

## Flujo de trabajo

- **Funcionalidades:** spec-kit (`/speckit.specify` → `/speckit.clarify` → `/speckit.plan` → `/speckit.tasks` → `/speckit.analyze` → `/speckit.implement` por fase). Una sesión por fase.
- **Si está en `specs/`, no lo dupliques en engram;** guarda solo decisiones, problemas y el resumen de cierre.

## Cambios pequeños con ODD

Un cambio va por ODD (sin spec) si cumple **todo** esto:
- Corrige un bug o ajusta algo que ya existe (texto, estilo, validación, consulta lenta).
- No crea modelos ni migraciones, ni pantallas o flujos nuevos.
- No cambia el catálogo de permisos, los roles ni las reglas de `docs/PERMISOS.md`.
- No agrega dependencias.

Si falla uno solo, es funcionalidad: se hace con spec-kit. Ante la duda, pregunta al usuario.

Cómo se hace:
1. Escribe primero un test que reproduzca el bug (debe fallar).
2. Corrige hasta que pase; corre toda la suite y ruff.
3. Si el cambio toca `apps/authz` o permisos, pide revisión independiente (verify / lente Risk) aunque sea pequeño.
4. Si el bug revela que una spec estaba mal, corrige también `specs/NNN-*/spec.md` en el mismo commit.
5. Commit sin ID de tarea: `fix(documents): descarga fallaba con nombres con acentos`.

## Rituales de sesión

- **Inicio:** `mem_context` → leer el `tasks.md` activo → nada más hasta necesitarlo.
- **Cierre:** marcar tareas en `tasks.md` → commit → `mem_session_summary`.
