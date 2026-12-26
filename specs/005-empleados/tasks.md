---

description: "Tareas de la spec 005: directorio de empleados, alta, edición, baja y reactivación"
---

# Tasks: Directorio de empleados

**Input**: `specs/005-empleados/` (spec.md, plan.md, research.md, data-model.md, quickstart.md)

**Prerequisites**: plan.md (tabla de rutas en lugar de `contracts/`), spec.md, research.md, data-model.md

**Tests**: OBLIGATORIOS (constitución art. II). Cada tarea de código empieza con sus tests en rojo, por la
interfaz pública (cliente de pruebas, consola, comandos, servicios, selectores), luego la implementación, la
suite completa en verde y **un commit por tarea** (`feat(employees): T508 …`). Ninguna tarea deja la suite en
rojo: si una regla cambia, sus tests anteriores cambian en la misma tarea
([research R14](research.md#r14-pruebas-y-documentos-que-cambian)).

**Riesgo alto**: las partes (a) a (e) del plan ("Verificación y riesgo"): T503 (a), T514 y T512 (b), T521 (c),
T525 (d), T501 y T502 (e). Cada una va en su propio commit y las revisiones independientes son tareas: T504 y
T528. No se empieza la fase siguiente con un hallazgo grave abierto.

**Orden obligatorio**: T503 antes de la historia 1; T512 y T514 antes del formulario; T521 antes de T525, y
las dos en el mismo despliegue.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: se puede hacer en paralelo (archivos distintos, sin dependencias pendientes)
- **[Story]**: historia de la spec (US1…US5)

## Path Conventions

`apps/<modulo>/{models,selectors,services,forms,views,urls,admin}.py`,
`apps/<modulo>/templates/<modulo>/` (parciales `_xxx.html`), `apps/<modulo>/tests/test_<tema>.py`
(`docs/ARQUITECTURA.md` §3–§4). Los nombres `data-ui` salen del mapa de elementos de
`design/mockups/README.md`.

---

## Phase 1: Setup (base HTMX de la intranet) ⚠️ riesgo (e)

**Purpose**: lo que toda pantalla con HTMX necesita y todavía no existe. Las pantallas actuales no cambian.

- [X] T501 Tests RED en `apps/core/tests/test_htmx_base.py` y base HTMX: `templates/base.html` carga `js/htmx.min.js` antes de `js/app.js` (las páginas públicas no lo cargan); `templates/partials/_head.html` lleva `<meta name="htmx-config" content='…'>` con el JSON de research R9 y R11 (`historyCacheSize: 0`, `refreshOnHistoryMiss: true` y la lista `responseHandling` completa, con `swap: true` y `error: true` en `[45]..`); el bloque de mensajes pasa a `templates/partials/_messages.html`, con el contenedor `id="messages" data-ui="messages"` siempre presente, a la vista al desplazarse (`static/css/app.css`) y con los mismos textos y clases de hoy. El test comprueba además que las páginas 403, 404 y 500 contienen `.error-card`, y sigue en verde el de la 004 que exige la misma 403 con y sin HTMX. `docs/ARQUITECTURA.md` §9.1: configuración, errores y `hx-select` sobre un parcial por pantalla (research R9 y R11)
- [X] T502 Tests RED en `apps/core/tests/test_middleware.py` y `HtmxLoginRequiredMiddleware`, subclase de `LoginRequiredMiddleware`, en `apps/core/middleware.py`, que la reemplaza en el mismo lugar de `MIDDLEWARE` (`config/settings/base.py`): sin sesión y con `HX-Request`, responde 204, nunca 302, con `HX-Redirect` al acceso y `next` = ruta y parámetros de `HX-Current-URL` (nunca su dominio; sin esa cabecera, la ruta pedida); sin `HX-Request`, el mismo 302 de siempre. `tests/test_auth_settings.py` pasa a exigir la subclase en la misma posición, y `docs/ARQUITECTURA.md` §9.1 explica la sesión vencida. Incluye el caso "la cuenta se desactiva con la sesión abierta": la siguiente petición, con y sin HTMX, llega al acceso (US1 escenario 9; FR-019; caso borde "la sesión vence con la ventana abierta"; research R2 y R11)

**Checkpoint**: Home, el cambio de contraseña, el acceso y la consola funcionan igual que antes.

---

## Phase 2: Foundational (permisos del rol `Empleado`) ⚠️ riesgo (a)

**Purpose**: el alcance con el que todos ven el directorio, sin pisar los ajustes de TI.

- [X] T503 Tests RED en `apps/authz/tests/test_migrations.py` (con `MigrationExecutor`, como en la 004) y migración `apps/authz/migrations/0004_directory_for_everyone.py`, con literales y sin importar el catálogo: los cuatro casos de [quickstart § 2](quickstart.md#2-migración-del-rol-empleado-fr-028-a-fr-030-sc-009), la descripción del rol solo si sigue siendo la original, los demás roles y permisos iguales, ningún registro de auditoría, e ida, vuelta e ida (la reversa, según data-model.md). En la misma tarea: matriz de `apps/authz/tests/test_initial_roles.py`; filas 20 a 23 y las nuevas 27 a 30 en `apps/authz/tests/test_decision_table.py`, con una fixture en `apps/authz/tests/conftest.py` que devuelve el rol base a los valores de la 004 para seguir cubriendo los alcances propio y departamento (también la fila 11 y la equivalencia de `scope_filter`); `test_selectors.py`, `test_admin.py` y `test_sync_permissions.py` de `apps/authz/tests/`; y `docs/PERMISOS.md` §7 (matriz, y nota de que los dados de baja se excluyen en `visible_employees`) y §12. `apps/authz` sigue al 100 % (FR-027 a FR-031, SC-009, research R1 y R14)
- [X] T504 Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de los commits de T501 a T503 contra FR-027 a FR-031 de `specs/005-empleados/spec.md` y `docs/PERMISOS.md` §5, §7 y §12, y de que las pantallas actuales y la consola no cambian; correcciones en su propio commit y resultado anotado bajo esta tarea
  - **Resultado (2026-12-24)**: sin hallazgos graves ni medios. Las 16 combinaciones de los dos permisos,
    ida y vuelta, cambian solo lo que seguía en *propio*; ninguna ruta privada responde sin sesión, con
    ningún método; ningún valor de `HX-Current-URL` saca de la intranet; hoy ninguna pantalla muestra datos de
    más por el alcance *todos*. 71 mutaciones, 53 detectadas antes de las correcciones. Las revisiones
    nativas de T501 y T502 y de T503 quedaron aprobadas.
  - Corregido: tests para todos los métodos y para el acceso de la consola, para un fallo a mitad de la
    migración, para la posición y el papel del contenedor de mensajes y para la 403 por token CSRF; la fila
    24 vuelve a probar la regla del jefe directo; `docs/PERMISOS.md`, `CONTEXTO_PROYECTO.md` y quickstart § 2.
  - Se deja como está: con alcance *todos*, `authorize()` concede sin mirar el tipo del registro (paso 8 de
    `docs/PERMISOS.md` §5; ya pasaba con RH y TI, y nadie llama con otro tipo).

**Checkpoint**: toda cuenta tiene `employees.view` con alcance *todos* y ninguna sin rol RH ni TI tiene `documents.view`; todavía no hay pantalla que lo use.

---

## Phase 3: User Story 1 - Cualquier persona encuentra a un compañero (Priority: P1) 🎯 MVP

**Goal**: el directorio con búsqueda, filtros y páginas, igual para toda la empresa.

**Independent Test**: con la cuenta `empleado`, abrir el directorio, buscar a una persona de otro departamento y otra sucursal, leer su teléfono y su correo, y comprobar que no aparece ninguna opción de alta, edición, baja ni "Ver expediente".

- [X] T505 [P] [US1] Tests RED en `apps/accounts/tests/test_commands.py` y datos nuevos en `apps/accounts/management/commands/seed_dev.py`: 36 empleados activos sin cuenta ni jefe directo (E-0101 a E-0136) y uno dado de baja (E-0137), de una lista fija con nombres largos, acentos, un nacimiento un 29 de febrero, uno sin departamento y uno sin sucursal; dos ejecuciones dan el mismo número de empleados y no cambian los que ya existían (FR-035, US1 escenario 12, research R15)
- [X] T506 [P] [US1] Tests RED en `apps/core/tests/test_dates.py` y `age_on(birth_date, day)` y `add_years(day, years)` en `apps/core/dates.py`: víspera, día y día siguiente del cumpleaños; quien nació un 29 de febrero cumple el 1 de marzo en años no bisiestos (FR-003, FR-014, caso borde "Cumpleaños")
- [X] T507 [US1] Tests RED en `apps/employees/tests/test_selectors.py` y lecturas en `apps/employees/selectors.py`: `visible_employees(user)` (con `scope_filter`; sin `employees.manage`, solo activos) y `directory(user, …)` con búsqueda por palabras, filtros combinados, orden `first_name, last_name, pk` y `select_related`. Casos: "LOPEZ", "lópez", " López ", "Ana López" con "Ana María López Pérez", puesto, correo, `%` y `_` como texto; homónimos entre páginas; empleado sin departamento o sin sucursal; un rol ajustado por TI a *departamento* o *propio* solo ve su alcance. En `apps/org/selectors.py`, departamentos y sucursales para los filtros, con las sucursales inactivas incluidas (FR-002, FR-004 a FR-006, FR-009, FR-027, research R7 y R8)
- [X] T508 [US1] Tests RED en `apps/employees/tests/test_directory.py` y la pantalla: `apps/employees/urls.py` (`app_name = "employees"`) incluida en `config/urls.py` bajo `empleados/`, vista `directory` en `apps/employees/views.py` (`@require_safe`, `@require_perm("employees.view")`, `@never_cache`) y plantillas `directorio.html`, `_directorio.html`, `_lista.html` y `_tarjeta.html` en `apps/employees/templates/employees/`, con barra "Directorio de Empleados", contadores y tarjeta con los datos y el formato de FR-003 ("05 marzo 1990 (36 años)", correo como enlace, "Sin departamento" y "Sin sucursal"); sin fecha de ingreso, jefe ni estado de la cuenta. "Ver expediente" deshabilitado y con "Disponible próximamente" dentro de `{% if_can "documents.view" empleado %}`. Entrada "Empleados/Usuarios" en `templates/partials/_sidebar.html` dentro de `{% if_can "employees.view" %}` y activa en esta pantalla; se actualizan `apps/core/tests/test_layout_auth.py` y `apps/core/tests/test_views.py`. Probar con `empleado`, `jefe`, `rh` y `ti`, y que, si TI le quita `employees.view` al rol Empleado, la respuesta es 403 y el menú no la muestra, también para un jefe directo (nota de la 004, T414) (FR-001 a FR-003, FR-008, FR-026, US1 escenarios 1, 2, 7, 9 y 10)
- [X] T509 [US1] Tests RED en `apps/employees/tests/test_directory_filters.py` y, en `apps/employees/forms.py`, `DirectoryFilterForm` con los parámetros de [data-model.md § Dirección del directorio](data-model.md#dirección-del-directorio) menos `estado`, que llega en T527: valores inválidos ignorados, `?pagina=999` da la última, `?mostrar=500` da 12, `?estado=bajas` sin efecto, primera página al cambiar un filtro, y "Todos los departamentos" y "Todas las sucursales" incluyen a quien no tiene. Paginación con páginas numeradas, "Mostrar", "Mostrando X de Y" y mensaje de lista vacía sin paginación. HTMX en las plantillas con los atributos exactos de research R9 (`hx-target`, `hx-select`, `hx-swap`, `hx-select-oob`), `hx-push-url`, espera de 300 ms, `hx-sync`; "Limpiar filtros" conserva el tamaño de página. Con `HX-Request` responde solo `_directorio.html`. A lo más 10 consultas, las mismas con 6 que con 48 tarjetas (FR-004 a FR-009, US1 escenarios 3 a 6 y 8, research R8 y R9)
- [X] T510 [US1] Estilos del directorio en `static/css/app.css`, solo con `var(--…)`: barra, franja de filtros, rejilla de 4, 3, 2 y 1 columnas, tarjeta con textos largos recortados, paginación y lista vacía, con las medidas del mapa de `design/mockups/README.md`; si el boceto lleva sombra, su token en `static/css/tokens.css` y `design/tokens.md`. `tests/test_no_hardcoded_colors.py` en verde (Criterios visuales 1 a 4 y 10)
- [X] T511 [US1] Verificación visual con `ui-verifier` contra `design/mockups/005-empleados/empleados.html` (criterios 1 a 4 y 10, con `empleado` y `jefe`, y a 3, 2 y 1 columnas) y comprobación en el navegador de la búsqueda sin perder el foco, recargar, volver atrás y que `sessionStorage` solo guarda la última ruta, ninguna página; diferencias corregidas o anotadas en `design/mockups/README.md` y capturas en `specs/005-empleados/capturas/`
  - **Resultado (2026-12-24)**: 28 elementos del mapa sin diferencias; criterios 1 a 4 y 10 cumplidos.
    Corregido: la flecha de "Mostrar" quedaba lejos de su control, y el foco se perdía al cambiar de página
    con el teclado. Búsqueda sin perder el foco y con una sola petición; recargar y volver atrás conservan
    todo; en `sessionStorage` solo queda la última ruta.
  - Después (2026-12-25): al cambiar de página la vista vuelve al inicio de la lista, y en el teléfono la
    barra lateral va encima del contenido (decisión 33 de `CONTEXTO_PROYECTO.md`).

**Checkpoint**: el directorio sirve a toda la empresa por sí solo; la captura sigue en la consola.

---

## Phase 4: User Story 2 - RH o TI registra a un empleado (Priority: P1) ⚠️ riesgo (b)

**Goal**: RH y TI dan de alta sin salir del directorio y sin crear cuentas.

**Independent Test**: con la cuenta `rh`, registrar a una persona con todos sus datos, verla en el directorio con la cuenta `empleado`, e intentar registrar a otra con el mismo número y el mismo correo.

- [X] T512 [US2] Tests RED en `apps/employees/tests/test_models.py` y `apps/employees/tests/test_admin.py`, y límites de fechas en `Employee.clean()` de `apps/employees/models.py`, según data-model.md `Employee.birth_date` y data-model.md `Employee.hire_date`, con sus mensajes: los límites exactos se aceptan y un día más se rechaza; 17 años, 18 cumplidos ese mismo día y nacido un 29 de febrero; sin error 500 si una de las fechas falta. Valen en la consola, que conserva su campo de fecha; sin migración de tablas (FR-014, US2 escenario 10, research R6)
- [X] T513 [P] [US2] Tests RED en `apps/core/tests/test_widgets.py` y `DateListsWidget` en `apps/core/widgets.py`, con su plantilla en `apps/core/templates/core/widgets/`: orden día, mes y año también con el inglés activo (`translation.override("en")`) y con `Accept-Language: en`, meses en español, "Día", "Mes" y "Año" como primera opción y como nombre accesible de cada lista; 31 de Febrero y una fecha incompleta se rechazan y conservan lo elegido; una fecha guardada fuera de la lista muestra su año. `docs/ARQUITECTURA.md` §9.5 ya lo nombra: quitar "lo crea la spec 005, T513" (FR-036, US2 escenarios 8 y 9, research R6)
- [X] T514 [US2] Tests RED en `apps/employees/tests/test_services.py`, y `save_employee` en `apps/employees/services.py`: `require()` de `employees.manage` con la cuenta de quien actúa recién leída y bloqueada (si perdió el rol o se desactivó después de empezar la petición, se niega); la edición guarda `EDITED_FIELDS` y nunca el estado (una edición con datos viejos no reactiva a quien se dio de baja; se ajusta el test que exige guardar todos los campos menos el vínculo), y un choque de número o correo al guardar sale como `ValidationError` de su campo, sin registro de auditoría. Si falla la auditoría no se guarda nada; sin cambios no hay registro; dos personas que editan al mismo empleado dejan el último valor y dos registros. Doble envío del alta con dos conexiones de MySQL en `apps/employees/tests/test_concurrency.py`: un empleado y un registro. Se ajustan los actores de `apps/accounts/tests/test_concurrency.py`; la consola sigue igual (FR-013, FR-027, FR-032 a FR-034, research R4)
- [X] T515 [US2] Tests RED en `apps/core/tests/test_htmx_base.py` y ventana común: `templates/base.html` carga `js/bootstrap.bundle.min.js` e incluye `#modal` con `#modal-content` vacío, centrada, desplazable y con `data-bs-backdrop="static"`; bloque de unas 25 líneas en `static/js/app.js` que abre solo si llegó contenido, cierra con `modal-close`, vacía al cerrar, y pone y devuelve el foco (se actualiza el comentario inicial del archivo). `docs/ARQUITECTURA.md` §9.1: ventanas sin página propia y eventos al guardar. El comportamiento se comprueba en el navegador en T518 (FR-011, FR-016, research R10)
- [X] T516 [US2] Tests RED en `apps/employees/tests/test_forms.py` y `EmployeeForm` en `apps/employees/forms.py`, con base común con `EmployeeAdminForm`: campos de FR-012, en el orden, con los nombres `data-ui` y con los textos de ejemplo de `empleados-modal` en `design/mockups/README.md`; data-model.md `Employee.department` y data-model.md `Employee.branch` obligatorios solo aquí; sucursales activas más la actual; jefes activos más el actual, marcado "Dado de baja" si lo está, sin el propio empleado; `DateListsWidget` con los años de research R6; teléfono sin más validación que ser obligatorio; ayuda del correo: es con el que la persona entra a la intranet (FR-011 a FR-015, FR-017, FR-036, research R12)
- [X] T517 [US2] Tests RED en `apps/employees/tests/test_create.py` y vista `create` en `apps/employees/views.py` con la ruta `nuevo/`, parcial `_formulario.html` y "+ Nuevo Empleado" en `_directorio.html` dentro de `{% if_can "employees.manage" %}`: ventana "Nuevo Empleado"; con errores, el mismo parcial con lo escrito y cada mensaje bajo su campo; al guardar, `HX-Reswap: none`, `HX-Trigger-After-Swap: employees-changed, modal-close` (el orden importa, research R10) y "Empleado registrado." como fragmento de `#messages`, y `_lista.html` se vuelve a pedir con su dirección. Número o correo repetido (con otras mayúsculas o espacios), ingreso futuro visible desde ya, GET sin HTMX redirige al directorio, botón desactivado mientras guarda, sin cuenta creada. `empleado` y `jefe`: 403 en GET y POST, nada guardado y `DENY` en la auditoría solo en el POST; lo mismo si pierde el permiso con la ventana abierta (FR-010 a FR-013, FR-016, FR-017, FR-032, FR-033, US2 escenarios 1 a 7 y 11, SC-003)
- [X] T518 [US2] Estilos de la ventana y del formulario en `static/css/app.css` y verificación visual con `ui-verifier` contra `design/mockups/005-empleados/empleados-modal.html` (criterios 5, solo el botón "+ Nuevo Empleado", 6 y 8). En el navegador: Escape, X y "Cancelar" cierran sin guardar, un clic fuera no cierra, el foco, elegir y teclear "5", "mar" y "1990", y sesión cerrada en otra pestaña con la ventana abierta. Capturas en `specs/005-empleados/capturas/`
  - **Resultado (2026-12-25)**: 55 medidas del mapa conformes; criterios 5 (solo el botón), 6 y 8 cumplidos.
    En el navegador: Escape, X y "Cancelar" cierran sin guardar y devuelven el foco al botón; un clic fuera no
    cierra; Escape con una lista abierta cierra solo la lista; "5", "mar" y "1990" eligen 5 de Marzo de 1990;
    el doble clic guarda un empleado; al guardar en la página 2 con búsqueda se conserva todo y el historial no
    crece; con la sesión cerrada en otra pestaña sale el acceso completo, con regreso al mismo listado.
  - Corregido: con errores, el foco iba al primer campo y no al primero que falla; la tarjeta 403 quedaba
    descentrada en la ventana y se repetía con cada intento; peso y sombra del botón; el mensaje de error va
    pegado a su campo, antes de la ayuda. Diferencias intencionales en `design/mockups/README.md`.

**Checkpoint**: RH registra empleados sin la consola.

---

## Phase 5: User Story 3 - RH o TI corrige los datos de un empleado (Priority: P2)

**Goal**: la misma ventana, con los datos cargados.

**Independent Test**: con la cuenta `rh`, editar a una persona, cambiarle teléfono, departamento y jefe, y comprobar la tarjeta y el registro de auditoría con los valores anteriores y nuevos.

- [X] T519 [US3] Tests RED en `apps/employees/tests/test_update.py` y vista `update` en `apps/employees/views.py` con la ruta `<id>/editar/`, que reutiliza `_formulario.html` ("Editar Empleado", "Guardar Cambios"), y menú ⋮ con "Editar" en `_tarjeta.html` dentro de `{% if_can "employees.manage" empleado %}`: mismos campos y orden que el alta; departamento y jefe cambiados con un solo registro y sus valores anterior y nuevo; el correo nuevo sirve para entrar y el anterior ya no; jefe de sí mismo o en ciclo rechazado bajo su campo; guardar sin cambios cierra y no registra; fecha guardada fuera de los límites, visible y por corregir; sucursal inactiva y jefe dado de baja conservados; id inexistente, 404. "Cambios guardados." y la lista conserva búsqueda, filtros y página. Sin permiso, también si se pierde con la ventana abierta: 403, sin cambios y con `DENY` (FR-010, FR-011, FR-013, FR-016, FR-032, FR-033, US3 escenarios 1 a 6)
- [X] T520 [US3] Verificación visual con `ui-verifier`: ventana de edición con las mismas medidas que la de alta (criterio 7) y menú ⋮ con `rh` y `ti` (criterio 5, salvo el filtro de estado); en el navegador, editar en la página 2 con un filtro puesto. Capturas en `specs/005-empleados/capturas/`
  - **Resultado (2026-12-25)**: 52 medidas conformes; criterios 5 (salvo el filtro de estado) y 7 cumplidos. La
    ventana de edición mide lo mismo que la de alta; solo cambia el ancho del botón, por su texto. En el
    navegador: al editar en la página 2 con sucursal y "Mostrar: 6" se conserva todo y el historial no crece;
    el foco vuelve al ⋮ de la misma tarjeta al cerrar, tras un error y al guardar; Escape, X, "Cancelar" y
    guardar sin cambios no dejan registros; a 390 px no hay desborde.
  - Si el cambio saca a la persona de la lista filtrada, su ⋮ ya no existe y el foco no vuelve a ningún
    control.

**Checkpoint**: alta y edición completas desde el directorio.

---

## Phase 6: User Story 4 - RH o TI da de baja a un empleado (Priority: P2) ⚠️ riesgo (c)

**Goal**: la baja y el corte de acceso ocurren juntos.

**Independent Test**: con la cuenta `rh`, dar de baja a una persona que tiene sesión abierta en otro navegador, y comprobar que pierde el acceso en su siguiente clic, que ya no aparece para la cuenta `empleado` y que la auditoría registra la baja y la desactivación de la cuenta.

- [X] T521 [US4] Tests RED en `apps/employees/tests/test_deactivation.py` y `apps/accounts/tests/test_services.py`. En `apps/accounts/services.py`: `lock_accounts(pks)`, extraído de `_lock_accounts_as_it_actor` sin cambiar su comportamiento, y `deactivate_account(actor, account)`, que solo desactiva y registra `users.update`. En `apps/employees/services.py`: `deactivation_block(actor, employee)` y `deactivate_employee(actor, employee)`, con los pasos y el orden de bloqueos de research R2, que cambia data-model.md `Employee.is_active` y registra `employees.deactivate`. Casos: con cuenta activa, con cuenta ya inactiva (sin registro de cuenta) y sin cuenta; B4; B5 con `rh` y permitido con otra persona de TI; sin permiso (también perdido después de empezar la petición) o B4/B5, `AccessDenied` y nada cambia; cuenta vinculada o cambiada entre la lectura y el bloqueo, no guarda y pide intentarlo de nuevo; repetida, no escribe; si falla cualquiera de los dos registros no cambia nada; se conservan datos, vínculo, roles, subordinados y unicidad. `docs/PERMISOS.md` §6.1 (B4 y B5), nota de §7 sobre las reglas que aplican a TI, y §10 (FR-018 a FR-022, FR-031 a FR-033, research R2, R3 y R13)
- [X] T522 [US4] Tests en `apps/employees/tests/test_concurrency.py` (MySQL, `transaction=True`, dos conexiones, la primera abierta hasta que la segunda espera, como en la 004): dos personas de TI que se dan de baja mutuamente → una sola procede y queda una activa; baja y edición del mismo empleado → sigue dado de baja; doble envío de la baja → un registro por entidad; sin interbloqueos. Comprobar que cada test falla al quitar el bloqueo; si uno falla con el código de T521, la corrección va en `apps/employees/services.py` en esta tarea (FR-020, FR-032, SC-008)
- [X] T523 [US4] Tests RED en `apps/employees/tests/test_deactivate_view.py` y vista `deactivate` en `apps/employees/views.py` con la ruta `<id>/baja/`, parcial `_baja.html` y "Dar de baja" en el menú ⋮ de `_tarjeta.html`: nombre y consecuencias; menciona la cuenta solo si está activa; "1 persona tiene…" y "3 personas tienen a este empleado como jefe directo.", contando solo activas; B4 y B5 con su texto exacto y solo "Cerrar"; nada cambia con el GET. Al confirmar, "Empleado dado de baja." y lista y contador actualizados; si ya lo estaba, se informa. Envío directo sin permiso (también perdido con la ventana abierta), sobre uno mismo o de RH sobre TI: 403, sin cambios y con `DENY`. La persona dada de baja, con sesión abierta, llega al acceso en su siguiente petición y no entra ni con usuario ni con correo; deja de salir para `empleado` (FR-010, FR-018 a FR-022, FR-033, US4 escenarios 1 a 8, SC-003, SC-005)
- [X] T524 [US4] Verificación visual con `ui-verifier` de la ventana de baja, contra el encabezado y el pie de la ventana de alta (criterio 9), en sus cuatro variantes: con cuenta y subordinados, sin cuenta, B4 y B5. Capturas en `specs/005-empleados/capturas/`
  - **Resultado (2026-12-25)**: sin diferencias; criterio 9 cumplido en la baja. Ventana, encabezado, pie y
    botones miden lo mismo que en el alta, y las variantes bloqueadas solo tienen "Cerrar" y la X. En el
    navegador: el foco empieza en "Cancelar" o "Cerrar"; Escape, la X y "Cancelar" no cambian nada y el foco
    vuelve al ⋮; con filtro y en la página 2 se conservan los dos y bajan los contadores; a 390 px no hay
    desborde. Con dos sesiones, el siguiente clic de la persona dada de baja llega a la pantalla de acceso
    completa, también al paginar.
  - Tras una baja el foco no vuelve a ningún control, porque la tarjeta ya no existe (igual que en T520).

**Verificación independiente de T521 a T523 (2026-12-25)**: sin defectos. 88 envíos directos sin permiso o
bloqueados (403, sin cambios y un `DENY` cada uno), un error forzado en cada consulta de la baja (nada a medias)
y la baja intercalada con las demás escrituras de cuentas y empleados (sin interbloqueos y siempre con una
persona de TI activa). Revisión nativa de T521 y T523 aprobada sin hallazgos. T528 repasa el conjunto cuando
estén T525 a T527.

**Checkpoint**: dar de baja corta el acceso en el momento. No se despliega sin T525: hasta entonces, TI todavía
puede activar o vincular la cuenta de alguien dado de baja en `/admin`.

---

## Phase 7: User Story 5 - RH o TI consulta, corrige y reactiva a un empleado dado de baja (Priority: P3) ⚠️ riesgo (d)

**Goal**: los errores y los reingresos se resuelven sin devolver el acceso por accidente.

**Independent Test**: con la cuenta `rh`, filtrar "Dados de baja", reactivar a una persona, comprobar que vuelve al directorio para todos, y que su cuenta sigue sin entrar hasta que TI la activa.

- [X] T525 [US5] Tests RED en `apps/accounts/tests/test_services.py`, `apps/accounts/tests/test_admin.py` y `apps/accounts/tests/test_concurrency.py`, y FR-025: `update_user` y `_move_link` en `apps/accounts/services.py` rechazan, con las filas bloqueadas, activar la cuenta de un empleado dado de baja (mensaje exacto de la spec) y vincular a uno dado de baja, también en `create_user`; `linkable_employees` en `apps/employees/selectors.py` no los ofrece, salvo el que la cuenta ya tiene. Casos: con el vínculo sin cambiar y con uno nuevo, alta de cuenta, envío manipulado, baja confirmada con el formulario de `/admin` abierto, otros cambios en una cuenta inactiva siguen permitidos, y baja y activación simultáneas con dos conexiones → nunca queda activa la cuenta de un dado de baja (FR-025, US5 escenario 5, SC-005, research R5)
- [X] T526 [US5] Tests RED en `apps/employees/tests/test_deactivation.py` y `reactivate_employee(actor, employee)` en `apps/employees/services.py`: exige `employees.manage`, cambia data-model.md `Employee.is_active`, registra `employees.reactivate` y no toca la cuenta; repetida, no escribe; si falla la auditoría no cambia nada. `docs/PERMISOS.md` §10 (FR-023, FR-024, FR-031 a FR-033, research R13)
- [X] T527 [US5] Tests RED en `apps/employees/tests/test_reactivate_view.py` y `apps/employees/tests/test_directory_filters.py`: campo `estado` en `DirectoryFilterForm`, solo con `employees.manage`; título "Colaboradores Dados de Baja", búsqueda y filtros también entre los dados de baja, etiqueta "Dado de baja" en la tarjeta y menú ⋮ con "Editar" y "Reactivar"; vista `reactivate` en `apps/employees/views.py` con la ruta `<id>/reactivar/` y parcial `_reactivar.html`, que avisa de la cuenta solo si la tiene; "Empleado reactivado.". Editar a un dado de baja queda en la auditoría y no lo reactiva; el contador de activos no los suma; tras reactivar, vuelve para `empleado` y su cuenta no entra hasta que TI la activa en `/admin`, con su contraseña de siempre. Sin permiso, también perdido con la ventana abierta: 403, sin cambios y con `DENY` (FR-009, FR-010, FR-023, FR-024, FR-033, US5 escenarios 1 a 4, SC-002)
- [X] T528 [US5] Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de los commits de T512, T514, T521 a T523 y T525 a T527 contra FR-009, FR-010, FR-013, FR-014, FR-018 a FR-025 y FR-032 a FR-034 de `specs/005-empleados/spec.md`, incluidos envíos manipulados, un solo registro por operación (SC-006) y que la consola no cambia fuera de FR-014 y FR-025; correcciones en su propio commit y resultado anotado bajo esta tarea
  - **Resultado (2026-12-25)**: sin hallazgos graves; FR-009, FR-010, FR-014, FR-018 a FR-025 y FR-032 a FR-034
    se cumplen. Se probaron todas las rutas de escritura con envíos directos (403, sin cambios y un `DENY` cada
    uno), un error forzado en cada registro, recorridos aleatorios de consola y directorio y 8 hilos durante 50
    segundos: nunca quedó activa la cuenta de un dado de baja y siempre hubo TI activa. El HTML de la consola es
    igual al de `main`. Revisión nativa de T525 y de T526 con T527: aprobada, dos sugerencias, atendidas.
  - **Corregido (FR-013, ya existía en `main`)**: dos personas que se ponen como jefe una a la otra a la vez, o un
    cambio de jefe mientras TI mueve la cuenta de ese jefe, se interbloqueaban o guardaban un ciclo. Ahora
    `save_employee` y `update_user` bloquean a los empleados juntos y por id, y el ciclo se comprueba otra vez al
    guardar. La consola muestra esos rechazos como aviso en lugar de un error 500.
    El verificador repitió sus sondas: 1,350 cruces y 11,320 operaciones con 8 hilos, sin interbloqueos ni ciclos.
  - **Queda, sin corregir**: un ciclo de cuatro o más personas si dos ediciones simultáneas no comparten a nadie.
    Evitarlo obliga a bloquear toda la cadena; el recorrido de jefes ya tolera ciclos.
  - **Decidido por el usuario (2026-12-25)**: una sesión abierta antes de la baja ya no vuelve a servir si TI activa
    la cuenta después (T532). El ciclo de cuatro o más jefes se queda anotado, sin corregir.
- [X] T529 [US5] Verificación visual con `ui-verifier`: filtro de estado en la misma franja y tarjetas completas con `rh` y `ti` (criterio 5), lista de dados de baja con su etiqueta y ventana de reactivación (criterio 9). Capturas en `specs/005-empleados/capturas/`
  - **Resultado (2026-12-25)**: criterios 5 y 9 cumplidos. Con `rh` y con `ti`, los cuatro filtros y los dos botones
    van en una fila de 44 de alto; las tarjetas de los dados de baja miden 378×315, como las activas; la ventana
    de reactivación mide lo mismo que la de alta en ancho, encabezado, pie y botones. En el navegador: reactivar
    con búsqueda y filtro los conserva y actualiza la lista y el contador; Escape, la X y "Cancelar" no cambian
    nada y el foco vuelve al ⋮; atrás y adelante conservan el filtro; con `empleado` no hay filtro ni con
    `?estado=bajas` escrito a mano; de 1920 a 390 px no hay desborde ni errores en la consola del navegador.
  - **Corregido**: con un número largo o en una tarjeta angosta (1366, 768 y 390 px), los textos del pie se
    partían en dos líneas. Ahora el botón baja a otra fila; se volvió a medir y está bien.
  - **Encontrado (viene de T515, se corrige en T533)**: si se confirma antes de unos 300 ms de abierta la ventana,
    la operación se guarda pero la ventana no se cierra sola, porque Bootstrap ignora el cierre durante la
    animación.
- [X] T532 [US5] Tests RED en `apps/accounts/tests/test_admin.py` y `apps/employees/tests/test_reactivate_view.py`, y cierre de sesiones en `apps/accounts/services.py`: desactivar una cuenta, con la baja o en `/admin`, borra sus sesiones vigentes en la misma operación; las de otras personas y las de una cuenta que solo cambia de nombre o de roles siguen (FR-037; decisión 34)
  - **Verificación independiente (2026-12-25)**: sin defectos que corregir. Ninguna sesión anterior sirve después de
    activar la cuenta, ni en la intranet ni en `/admin`, tampoco si alguien entra justo mientras se desactiva; las de
    los demás siguen intactas; si algo falla, no cambia nada; 2,848 entradas simultáneas sin interbloqueos. Revisión
    nativa aprobada sin observaciones. Único hueco conocido: una entrada que dure desde antes de la desactivación
    hasta después de la activación; TI tendría que hacer las dos cosas en ese instante.
- [X] T533 [US5] `static/js/app.js`: si el servidor manda cerrar la ventana mientras todavía se está abriendo, se cierra al terminar. Se comprueba en el navegador con las cuatro ventanas (FR-010, research R10)
  - **Resultado (2026-12-25)**: en alta, edición, baja y reactivación, confirmando a 0, 100, 250 y 800 ms: un solo
    envío, su aviso y la ventana cerrada sola en menos de 0.8 s; la siguiente ventana se abre y se queda abierta.
  - **Corregido también**: si se cerraba con Escape un guardado lento y se abría otra ventana, la respuesta atrasada
    la cerraba. Ahora solo cierra la ventana del formulario que guardó.
  - **Queda, gravedad baja (ya pasaba)**: en ese mismo caso el cambio se guarda y la lista se actualiza, pero no sale
    el aviso, porque htmx busca `#messages` desde un formulario que ya no está. Evitarlo obliga a no dejar cerrar la
    ventana mientras guarda.

**Checkpoint**: las cinco historias completas; la baja y FR-025 se pueden desplegar juntas.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: medir y cerrar la spec. Los documentos se actualizan en la tarea que cambia cada regla.

- [X] T530 Rendimiento con 2,000 empleados ([quickstart § 6](quickstart.md#6-rendimiento-con-2000-empleados-sc-007)) en una BD descartable: abrir, buscar, filtrar, paginar con 48 tarjetas y abrir "+ Nuevo Empleado"; tiempos y número de consultas anotados bajo esta tarea. Si el formulario pasa de 1 segundo, se detiene y se consulta al usuario por el buscador de jefes (SC-007, research R12)
  - **Resultado (2026-12-25)**: SC-007 cumplido; el formulario no necesita un buscador de jefes. 2,000 empleados
    activos, 48 tarjetas por página, cuenta `rh`, `DEBUG` apagado y MySQL 8.4 en un contenedor descartable, todo
    en el mismo equipo. Mediana de 7 repeticiones en el navegador (15 en el servidor), del clic a la lista pintada:

    | Acción | Navegador (máximo) | Servidor | Consultas |
    |---|---|---|---|
    | Abrir el directorio | 135 ms (165) | 27 ms | 9 |
    | Buscar "lopez" (279 resultados) | 436 ms (469), con los 300 ms de espera al teclear | 26 ms | 9 |
    | Filtrar por sucursal | 140 ms (148) | 27 ms | 9 |
    | Pasar de página | 147 ms (168) | 31 ms | 9 |
    | Abrir "+ Nuevo Empleado" (2,000 jefes, 142 KB) | 700 ms (737) con la animación; contenido a los 199 ms | 142 ms | 7 |
    | Abrir "Editar" | 699 ms (718) con la animación; contenido a los 202 ms | 148 ms | 9 |

    Con la caché del navegador vacía, abrir tarda de 201 a 317 ms. Con `empleado`, los tiempos del servidor son
    parecidos (hasta 36 ms) y también son 9 consultas.
  - **Límite de la medición**: no incluye la red ni el procesador del NAS. El formulario es lo que más pesa en el
    servidor: conviene repetir esa medida después de desplegar.
- [X] T531 Recorrido completo de `specs/005-empleados/quickstart.md` (§ 1 a 5), con el teléfono de un compañero encontrado en menos de 15 segundos y un alta en menos de 2 minutos (SC-001, SC-004); ruff y cobertura (`apps/authz` 100 %, resto ≥ 80 %); capturas completas; estado de la 005 en `CONTEXTO_PROYECTO.md` §4 y casillas de este archivo
  - **Recorrido (2026-12-25)**: § 2 a § 5 en el navegador, con dos sesiones a la vez y una BD nueva; todo como dice
    la guía, sin corregir nada. La migración respeta los cuatro casos de ajustes de TI. Cada alta, edición, baja y
    reactivación dejó un solo registro, más el de la cuenta en la baja; los dos intentos sin permiso, un `DENY` cada
    uno y ningún cambio.
  - **SC-001**: 3.7 s desde el menú hasta ver el teléfono de alguien de otra sucursal. **SC-004**: 43 s para un alta con
    todos los campos y sin tocar el ratón entre ellos. Las dos las hizo el agente al ritmo de una persona (220 ms por
    tecla y, en el alta, 1 s de pausa por campo); no son mediciones con personal de RH.
  - **Capturas**: se agregan `directorio-ti.png` y `ventana-sin-permiso.png`; las demás siguen vigentes, porque
    ninguna plantilla ni estilo cambió desde T529.
  - **Pruebas**: 1303 en verde con la configuración real; cobertura 99.88 % en total y 100 % en `apps/authz` (347
    pruebas). Ruff sin observaciones.

---

## Dependencies & Execution Order

```text
Fase 1 (T501 → T502) → Fase 2 (T503 → T504) → US1 → US2 → US3 → US4 → US5 → Fase 8
```

- **US1** depende de las fases 1 y 2. Es entregable sola.
- **US2** depende de la pantalla de la US1 (el botón y la lista que se actualiza).
- **US3** depende de la US2 (la misma ventana y el mismo formulario).
- **US4** depende de la US3 por el menú ⋮, y de T514: sin él, una edición simultánea desharía la baja.
- **US5** depende de la US4. T525 va primero: no se despliega la baja sin él.
- Dentro de cada historia: tests → modelo → servicio → vista → estilos → verificación visual.

### Parallel Opportunities

- T505 y T506 entre sí y con T507 (archivos distintos).
- T513 con T512 o T514.
- Las historias van en orden: comparten `views.py`, `_tarjeta.html` y `_directorio.html`.

```text
# Ejemplo, historia 1:
T505  apps/accounts/management/commands/seed_dev.py + test_commands.py
T506  apps/core/dates.py + test_dates.py
```

---

## Implementation Strategy

- **MVP**: fases 1 y 2 más la US1. Toda la empresa encuentra a sus compañeros; RH sigue capturando con TI.
- **Entrega incremental**: + US2 (RH registra) → + US3 (RH corrige) → + US4 y US5 juntas (bajas y
  reactivación).
- **Sesiones**: una por fase; al cerrar cada una, casillas marcadas y `engram sync` en el último commit.
- **PR**: con capturas, cuando la fase 8 esté completa. El push y el merge los hace el usuario.

## Notes

- El JavaScript no tiene pruebas automáticas en el proyecto: lo de T515 se comprueba en el navegador en
  T518, T520, T524 y T529.
- Las listas de fecha se prueban solo en Chromium (decisión del usuario, 2026-12-24).
- Las pruebas de concurrencia (T514, T522, T525) necesitan MySQL; con SQLite no dicen nada.
