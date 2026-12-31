# Intranet LC

Intranet corporativa de Lopez Castro: login, empleados de RH, roles y permisos, expedientes y documentos. Monolito **Django 5.2 + HTMX + Bootstrap 5.3 + MySQL 8.4**, Python 3.13, `uv`. Se despliega con Docker Compose en un NAS; MySQL está en un Windows Server aparte.

Habla con el usuario en **español**. Código en inglés; interfaz, specs y comentarios en español.

## Documentos y jerarquía

Si dos documentos se contradicen, manda el de más arriba y el otro se corrige en el mismo commit:
**constitución** (`.specify/memory/constitution.md`) > `docs/PERMISOS.md` y `docs/ARQUITECTURA.md` > `design/mockups/README.md` > specs > `CONTEXTO_PROYECTO.md`.

Lee **solo la sección** que la tarea necesita (`grep -n "^#" archivo` y lee ese rango):

| Tarea | Leer |
|---|---|
| Inicio de sesión | `mem_context` + la fase activa de `tasks.md` (no el archivo entero) |
| Permisos | `docs/PERMISOS.md`: catálogo §3, alcances §4, algoritmo §5, reglas §6, matriz §7, código §9, auditoría §10, tests §12 |
| Arquitectura | `docs/ARQUITECTURA.md`: infraestructura §2, carpetas §3, capas §4, consola vs intranet §5, cuentas §7, HTMX §9.1, temas §9.2, verificación visual §9.4, despliegue §10, código de referencia §11 |
| Interfaz | `design/tokens.md`, la sección de tu spec en `design/mockups/README.md` (sus diferencias mandan sobre el boceto) y el `.png` del boceto solo como vista previa (la referencia que se mide es su `.html`) |
| Una spec | `specs/NNN-*/spec.md`, `plan.md`, `tasks.md` |
| Estado, pendientes, historial | `CONTEXTO_PROYECTO.md` (solo la sección que se pregunta) |

## Comandos

```bash
uv run pytest -q -x --tb=short [ruta::test]   # primero el test afectado; la suite completa antes del commit
uv run pytest -q --cov                         # cobertura (definición de terminado)
uv run python manage.py runserver              # también: migrate, makemigrations, seed_dev
docker compose -f compose.dev.yml up -d        # MySQL local
```

Ruff no se corre a mano: el hook `pre-commit` formatea y corrige los `.py` al hacer commit.

## Reglas (resumen de la constitución; si difieren, manda la constitución)

1. **Spec primero** para funcionalidades; **ODD** para cambios pequeños (ver abajo); **TDD siempre**: test en rojo → implementación → verde → commit.
2. **Permisos:** todo pasa por `authorize()`; los listados usan `scope_filter()`; denegar por defecto. Nunca `is_superuser`/`is_staff`, `Group` ni `Permission` de Django en lógica de negocio.
3. **Capas:** lecturas en `selectors.py`, escrituras en `services.py`; **nunca `Model.objects` en una vista**.
4. **Simplicidad:** stack fijo; ninguna dependencia nueva sin justificarla en `plan.md` y sin aprobación del usuario. Dependencias solo con `uv add`.
5. **Interfaz:** sin colores ni fuentes fijos fuera de `tokens.css` y `themes/`; HTMX según `ARQUITECTURA.md` §9.1; nada de JavaScript propio salvo que la spec lo justifique.
6. **Seguridad:** no leas ni edites `.env*` ni `private_media/`; nada de producción; **no hagas `git push`** (lo hace el usuario).
7. **Commits:** Conventional Commits, uno por tarea; con ID si viene de spec-kit (`feat(auth): T014 login con correo`), sin ID si es ODD. El hook `commit-msg` lo valida.

## Flujo de una funcionalidad (spec-kit)

Una sesión por fase; el usuario cambia el modelo del orquestador según la fase.

0. **Spec nueva fuera del plan:** agrégala a `CONTEXTO_PROYECTO.md` §4. Si tiene boceto, colócalo antes en `design/mockups/NNN-nombre/` y agrega su sección en `design/mockups/README.md`.
1. **Opus:** `/speckit.specify` → `/speckit.clarify` → el usuario revisa `spec.md` (la plantilla exige las secciones "Interfaz" y "Permisos") → commit.
2. **Opus:** `/speckit.plan` → revisión → commit.
3. **Sonnet:** `/speckit.tasks` → `/speckit.analyze` → revisión → commit.
4. **Sonnet:** `/speckit.implement` por fase de `tasks.md`; un commit por tarea. Al cerrar cada historia con interfaz: verificación visual (abajo).
5. PR con capturas → el usuario revisa, aprueba y hace merge.

## Cambios pequeños con ODD

Va por ODD (sin spec) solo si cumple **todo**: corrige o ajusta algo existente; no crea modelos, migraciones, pantallas ni flujos; no toca permisos ni roles; no agrega dependencias. Si falla uno, es funcionalidad. Ante la duda, pregunta.

1. Test que reproduce el bug (rojo) → corrección → suite completa.
2. Si toca `apps/authz` o permisos: revisión independiente (verify / lente Risk).
3. Si el bug revela una spec equivocada, corrige `spec.md` en el mismo commit.
4. Si el cambio es visible en pantalla, pasa `ui-verifier` **solo sobre esa pantalla** y reemplaza su captura en `specs/NNN-*/capturas/`.
5. **No crees documento de feature de ODD**: si hiciera falta uno, es funcionalidad y va con spec-kit.

## Verificación de interfaz

**Toda confirmación visual o de comportamiento en el navegador la hace el agente con ego-browser (ego lite), sin pedírsela al usuario.** Si hace falta servidor y la BD no está disponible, usa uno temporal con SQLite fuera del repo (settings en `$TEMP`) y apágalo al terminar.

Toda historia con interfaz, **con o sin boceto**, tiene en su `spec.md` una **referencia visual** y **"Criterios visuales"**. Sin boceto, la referencia es una pantalla ya aprobada (su captura en `specs/NNN-*/capturas/`) y se construye solo con `design/tokens.md`, el layout base y sus patrones: nunca se inventa un estilo nuevo. Los elementos clave de cada pantalla llevan atributos `data-ui` según el **mapa de elementos** de `design/mockups/README.md`. Los tests funcionales van primero; al cerrar la historia delega en el subagente **`ui-verifier`**, que mide la referencia y la intranet con ego-browser y compara los valores (procedimiento en `.pi/agents/ui-verifier.md`, contexto en `ARQUITECTURA.md` §9.4). Cada diferencia se corrige o se anota como intencional en `design/mockups/README.md`.

## Ahorro de tokens

- No leas como texto los `.html` de los bocetos (15–20 mil tokens): `ui-verifier` los **abre en ego-browser para medirlos**; para un texto exacto, `grep`. Tampoco abras completos `design/sistema-diseno.md` (los valores están en `tokens.md`), ni documentos largos cuando basta una sección.
- Búsquedas amplias en el código: delégalas al Explorer; tú recibe solo el mapa.
- Salidas de comandos: cortas (`-q`, `--tb=short`, `| tail`).
- Lo que ya está en `specs/` o en estos documentos no se guarda en engram: solo decisiones nuevas, problemas y el resumen de cierre.

## Restricciones activas (no intentes saltarlas)

- `.pi/permissions.json` (extensión `pi-permissions`) bloquea: `.env*`, `private_media/`, `git push`, `git reset --hard`, `git clean`, `rm -rf`, `pip install`, `docker push`, borrar volúmenes, `flush`, `dbshell`, el cliente `mysql`, y editar las propias restricciones o los hooks.
- Hooks de git (`.githooks/`): `pre-commit` (ruff) y `commit-msg` (Conventional Commits). Nunca `--no-verify` ni cambiar `core.hooksPath`.
- Si un bloqueo te impide algo necesario, explícalo y pídeselo al usuario.

## Rituales de sesión

- **Inicio:** traer lo último (abajo) → `mem_context` → fase activa de `tasks.md` → nada más hasta necesitarlo.
- **Cierre:** marcar tareas → `mem_session_summary` → `engram sync` → leer el paquete nuevo y comprobar que no lleve datos de la organización (el repositorio es público) → incluir `.engram/` en el último commit de la sesión (o `chore(engram): sync` si ya no hay cambios de código) → recordar al usuario el `git push`: sin él, el otro equipo no ve nada.

**El usuario alterna entre Windows y una Mac.** Para no chocar:
- **Traer lo último:** `git fetch`; si la rama está atrás, `git pull --ff-only`; y siempre `engram sync --import`, porque el usuario pudo haber hecho el pull. Si el pull falla, porque las ramas divergieron o hay cambios locales que chocan, no lo resuelvas solo: explícalo y pregunta.
- **Una rama se trabaja en un solo equipo a la vez.** Se cambia de equipo con todo en commit y push hecho.
- Los comandos y rutas de specs y documentos deben valer en los dos sistemas.
- Preparar un equipo nuevo: `CONTEXTO_PROYECTO.md` §3.
