---

description: "Tareas de la spec 006: usuarios en sistema, alta, edición, contraseña, activar y desactivar"
---

# Tasks: Usuarios en sistema

**Input**: `specs/006-catalogo-usuarios/` (spec.md, plan.md, research.md, data-model.md, quickstart.md)

**Prerequisites**: plan.md (tabla "Rutas nuevas" en lugar de `contracts/`), spec.md, research.md, data-model.md

**Tests**: OBLIGATORIOS (constitución art. II). Cada tarea de código empieza con sus tests en rojo, por la
interfaz pública (cliente de pruebas, consola, comandos, servicios, selectores), luego la implementación, la
suite completa en verde y **un commit por tarea** (`feat(accounts): T609 …`). Ninguna tarea deja la suite en
rojo: si una regla cambia, sus tests anteriores cambian en la misma tarea
([research R13](research.md#r13-pruebas-que-cambian)). Toda tarea que toca `apps/authz` termina además con su
cobertura al 100 % (comando en quickstart §1).

**Riesgo alto** (plan, "Verificación y riesgo"): T603 y T604 (a), T605 (b), T601 (c), T615 a T619 (d), T614 (e).
Cada una va en su propio commit. Las revisiones independientes son tareas: T606, T620 y T632. No se empieza la
fase siguiente con un hallazgo grave abierto.

**Orden obligatorio**: (a), (b) y (c) antes de la historia 1; T603 antes de T604, para que `users.manage` nunca
exista sin la regla B6; (d) y (e) antes de la historia 2.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: se puede hacer en paralelo (archivos distintos, sin dependencias pendientes)
- **[Story]**: historia de la spec (US1…US5)

## Path Conventions

`apps/<modulo>/{models,selectors,services,forms,views,urls,admin}.py`,
`apps/<modulo>/tests/test_<tema>.py` (`docs/ARQUITECTURA.md` §3–§4). Las plantillas de esta spec van en
`apps/accounts/templates/users/` (parciales `_xxx.html`). Los nombres `data-ui`, los íconos y los textos de las
ventanas salen de la sección 006 de `design/mockups/README.md`; los mensajes nuevos, de
[data-model.md](data-model.md#mensajes-nuevos).

---

## Phase 1: Setup (piezas que comparten las dos pestañas) ⚠️ riesgo (c)

**Purpose**: sacar de `apps/employees` lo que las dos pantallas usan igual. Nada cambia a la vista.

- [X] T601 Tests RED en `apps/core/tests/test_listing.py` y `apps/core/tests/test_windows.py` (nuevos) y extracción según research R11: los tamaños de página y `ListedChoiceField` pasan de `apps/employees/forms.py` a `apps/core/listing.py`; `_saved` pasa de `apps/employees/views.py` a `apps/core/windows.py`, con el nombre del evento como parámetro; `_paginacion.html`, `_campo.html` y `_encabezado.html` pasan de `apps/employees/templates/employees/` a `templates/partials/`. Las vistas, los formularios y las plantillas de empleados usan los nuevos sitios y no queda copia en los anteriores. La red de seguridad son las pruebas de `apps/employees/tests/`: siguen en verde sin cambiar lo que esperan (solo pueden cambiar un import). Commit `refactor(core): T601 …`
  - **Resultado (2026-12-25)**: 1313 pruebas en verde (1303 antes, más 10 nuevas) y cobertura del 99.88 %. Las
    pruebas de empleados no cambiaron. El HTML del directorio (tres páginas, completas y con HTMX), de las cuatro
    ventanas y de la respuesta al guardar es idéntico byte a byte al anterior. La función se llama
    `saved(request, text, event, level)`. `_paginacion.html` recibe `url_name`, `filters_id` y `list_id`: T609
    debe pasarle los suyos.
- [X] T602 Comprobar con `ui-verifier` que el directorio de empleados y sus ventanas de alta y edición coinciden con `specs/005-empleados/capturas/` (`directorio-ti.png`, `directorio-paginacion.png`, `ventana-alta.png`, `ventana-alta-errores.png`, `ventana-edicion.png`) después de T601 (quickstart §7). No se reemplaza ninguna captura; el resultado se anota aquí
  - **Resultado (2026-12-25)**: sin diferencias. `ui-verifier` midió a 1920×1080 la versión anterior (`23dc288`) y
    la nueva (`baa11c2`) con la misma base de datos: 42 128 medidas iguales y 0 distintas en el directorio, la
    paginación, las ventanas de alta (con y sin errores) y edición. "Mostrar", los números de página, "Siguiente" y
    guardar una edición funcionan y conservan filtros y página. Las capturas de la 005 coinciden a la vista, salvo
    los datos, la cuenta usada y el foco. No se probaron otros anchos ni la cuenta `rh` en el navegador: el HTML y
    el CSS son los mismos.

**Checkpoint**: "Empleados/Usuarios" se ve y funciona igual que en la 005.

---

## Phase 2: Foundational (permiso, regla B6 y nombre de la persona) ⚠️ riesgo (a) y (b)

**Purpose**: la puerta que protege todas las historias y el nombre que muestran la barra lateral y las tarjetas.

**⚠️ CRITICAL**: ninguna historia empieza antes de cerrar T606.

- [X] T603 Tests RED en `apps/authz/tests/test_scope_filter.py` (la equivalencia entre `authorize()` y `scope_filter()` se repite con el recurso `user` y con una regla de ejemplo sin tipo), `test_loader.py`, `test_decorators.py` y `test_templatetags.py`, y motor de reglas sin registro (research R2 y R3), todavía sin permiso nuevo: en `apps/authz/rules.py`, `Rule.resource_type` admite `None` y `applies` llama entonces a `matches(user, record)` también cuando no hay registro; en `apps/authz/scope_filter.py`, esas reglas valen para cualquier recurso; en `apps/authz/resources.py`, `RESOURCES["user"] = Resource(User, "pk", None)` y `department_field` admite `None` en `describe()` y `scope_filter()`, donde un alcance menor que "todos" niega en lugar de fallar; en `apps/authz/loader.py`, `load_access` deja `user.is_it` por la clave del rol, sin consultas nuevas (siguen siendo dos). Con `BLOCK_RULES` vacía, ninguna decisión de hoy cambia: la tabla de decisión queda igual. Mismo commit: `docs/PERMISOS.md` §4 (recurso `user`) y §9.3 (`is_it`) (FR-027)
  - **Resultado (2026-12-25)**: 1330 pruebas en verde (17 nuevas) y `apps/authz` al 100 %, también por ramas. Las
    decisiones de hoy no cambian: ninguna prueba anterior cambió lo que espera. En `user`, un alcance menor que
    "todos" escrito a mano deja ver solo la propia cuenta.
- [X] T604 Tests RED en `apps/authz/tests/test_permissions.py`, `test_admin.py` y `test_sync_permissions.py` (un permiso más en cada cuenta), `test_initial_roles.py` (solo TI tiene `users.manage`), `test_decision_table.py` (filas 31 a 33 de `docs/PERMISOS.md` §12) y `test_migrations.py`, y permiso `users.manage` con su regla (research R1 y R2): en `apps/authz/permissions.py`, con el alcance que fija [data-model.md](data-model.md#authz) en "Permiso `users.manage`"; en `apps/authz/rules.py`, `BLOCK_RULES = [ONLY_IT_MANAGES_ACCOUNTS]`, con `matches` y `query` equivalentes; migración `apps/authz/migrations/0005_users_manage.py`, idempotente y con reversa. La prueba de la migración cubre ida y vuelta con el permiso ya creado por `sync_permissions` y sin él, y que los demás roles, permisos, cuentas y vínculos quedan igual, también si TI ajustó roles a mano. La fila 33 se prueba con `@require_perm`, `require()`, `{% if_can %}` y `scope_filter()`. Checklist de `docs/PERMISOS.md` §11.2; mismo commit: §2 (quién llena la tabla de permisos) y §9.1 (FR-026, FR-028; caso borde "TI le da `users.manage` a otro rol")
  - **Resultado (2026-12-25)**: 1339 pruebas en verde (9 nuevas), cobertura del 99.88 % y `apps/authz` al 100 %,
    también por ramas; `makemigrations --check` sin cambios. En una BD vaciada, sin rol TI, la migración crea el
    permiso y no se lo da a nadie. La reversa quita `users.manage` también a los roles que lo hayan recibido a mano.
    Además de lo pedido, `docs/PERMISOS.md` §2 ya no dice que `authorize()` nunca mira la clave del rol: B6 la usa.
- [X] T605 Tests RED en `apps/core/tests/test_layout_auth.py` (`test_sidebar_shows_the_username_not_the_employee_email` pasa a esperar el nombre del empleado y se renombra), `apps/accounts/tests/test_models.py` y `apps/authz/tests/test_loader.py`, y `User.display_name` en `apps/accounts/models.py`, con el orden de [data-model.md](data-model.md#accountsuser-ya-existe) `User.first_name` y `User.last_name`; `load_access` (`apps/authz/loader.py`) pide además nombre y apellidos del empleado en la consulta que ya hace: siguen siendo dos consultas por petición; `templates/partials/_sidebar.html` usa `display_name`. La función `_role_label` pasa a ser pública, sin cambiar su regla, para que la tarjeta de T609 use la misma que la barra lateral. Casos: con empleado, sin empleado con nombre, sin empleado ni nombre, y RH corrige el nombre del empleado y se ve en la siguiente petición. Mismo commit: `docs/PERMISOS.md` §9.3 y `docs/ARQUITECTURA.md` §11.1 (FR-004, FR-032, SC-009; research R9 y R10)
  - **Resultado (2026-12-25)**: 1353 pruebas en verde (14 nuevas), cobertura del 99.88 % y `apps/authz` al 100 %,
    también por ramas. `load_access` deja además `employee_name`, con las mismas dos consultas. La consola sigue
    mostrando el nombre de la cuenta. Para T609: la función es `role_label(roles)`, con `{nombre: system_key}`, y
    `display_name` no cuesta consultas si la lista trae `select_related("employee")`.
- [X] T606 Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de los commits de T603, T604 y T605 contra FR-026 a FR-028, FR-032 y `docs/PERMISOS.md` §5, §6.1, §9.3 y §12. Comprobar además que T601 no cambia ninguna pantalla, que T605 solo cambia el nombre de la barra lateral y que la consola sigue igual. Los hallazgos se corrigen antes de la fase 3 y se anotan aquí
  - **Resultado (2026-12-25)**: aprobada, sin hallazgos críticos ni advertencias. `gentle-ai-verify` comparó
    `724d466` y `d0610ae` con los mismos datos: ninguna decisión anterior cambió (4 escenarios de 3 808 casos); las
    cuentas sin el rol TI no pasan por ninguna puerta aunque tengan `users.manage`; en las páginas solo cambia el
    nombre de la barra lateral, y en la consola, solo la fila del permiso nuevo. Nueve mutaciones del código hacen
    fallar alguna prueba. T601 no cambia ninguna pantalla.
  - **Corregido aquí**: `docs/PERMISOS.md` §2 no nombraba B5 ni las cuentas entre los usos de la clave del rol, y
    faltaba la prueba de que la 0005 es todo o nada.
  - **Para tener en cuenta**: desde T609, pasar por error una cuenta donde va un empleado ya no falla con
    `TypeError`: se decide como cuenta. Y si tras un despliegue se vuelve al código anterior y se corre su
    `sync_permissions`, `users.manage` se borra; al avanzar de nuevo lo repone `sync_permissions`, no la migración.
  - **Cierre de la fase**: revisión nativa del rango `724d466..9c246e8` (riesgo y fiabilidad) aprobada sin hallazgos.
    1354 pruebas en verde con la configuración real y cobertura del 99.88 %.

**Checkpoint**: TI tiene `users.manage`; ningún otro rol puede usarlo aunque lo reciba. La barra lateral muestra
el nombre del empleado. Todavía no hay pantalla nueva.

---

## Phase 3: User Story 1 - TI encuentra una cuenta (Priority: P1) 🎯 MVP

**Goal**: la pestaña "Usuarios en sistema" con tarjetas, búsqueda, filtros y paginación, solo para quien tiene
`users.view`.

**Independent Test**: con `ti`, buscar una cuenta por apellido, filtrar por rol y ver las desactivadas; con `rh`,
`jefe` y `empleado`, no hay pestaña y `/usuarios/` responde 403.

- [X] T607 [P] [US1] Tests RED en `apps/accounts/tests/test_commands.py` y cuentas de prueba en `apps/accounts/management/commands/seed_dev.py` (research R14): 20 de los empleados de prueba reciben cuenta, más una técnica sin empleado y dos desactivadas, una de ellas la de E-0137, dado de baja; en total, 25 activas y 2 desactivadas; una con los roles Jefe y RH, algunas con último acceso y otras que nunca han entrado. Repetirlo no duplica ni cambia nada, y funciona igual sobre una BD ya sembrada con la 005, donde E-0137 ya está dado de baja. Mismo commit: la lista de datos de `seed_dev` en `docs/ARQUITECTURA.md` §9.4 (FR-035)
  - **Resultado (2026-12-25)**: 18 pruebas nuevas; la suite, junto con T608, queda en 1404 en verde. Las cuentas
    nuevas comparten la contraseña de desarrollo `Dev-Cuenta-1234` y `seed_dev` la imprime. Solo se crean si faltan:
    lo que TI cambie después (estado, roles o vínculo) no se vuelve a tocar. La segunda desactivada,
    `hugo.benavides`, tiene a su empleado activo, así que TI puede activarla. Las pruebas anteriores de `seed_dev`
    que contaban todas las cuentas ahora miran las cuatro principales o el total nuevo.
- [X] T608 [P] [US1] Tests RED en `apps/accounts/tests/test_selectors.py` (nuevo) y `account_directory(user, …)` en `apps/accounts/selectors.py`, según research R9: parte de `scope_filter(user, "users.view", "user")` (sin permiso, vacío); orden por `username`; búsqueda por palabras en usuario, nombre, apellidos y correo del empleado o, sin empleado, en el nombre de la cuenta, y nunca por número de empleado; filtros de rol (el rol Empleado trae solo a quien no tiene otro), sucursal, departamento y estado, combinables; empleado, departamento, sucursal y roles sin una consulta por tarjeta. Casos: "LOPEZ", "lópez" y " López " dan lo mismo; "Ana López" combina nombre y apellidos; la cuenta sin empleado solo sale con todas las sucursales y todos los departamentos (FR-008, FR-009; escenarios 5 y 6)
  - **Resultado (2026-12-25)**: 32 pruebas nuevas; 1404 en verde. La lista cuesta dos consultas con 2 y con 10
    cuentas. Una cuenta sin ningún rol ("Sin rol") no sale con el filtro Empleado. Para T609: los roles vienen en
    `user_roles`, ya ordenados por nombre; la etiqueta se arma con `role_label`.
- [X] T609 [US1] Tests RED en `apps/accounts/tests/test_users_list.py` (nuevo) y lista en `GET /usuarios/`: `apps/accounts/urls_users.py` (espacio de nombres `users`, ruta `directory`), `config/urls.py`, vista `directory` en `apps/accounts/views.py` (nuevo; solo lectura, `@require_perm("users.view")`, `@never_cache`, con `HX-Request` devuelve `_usuarios.html`), plantillas `usuarios.html`, `_usuarios.html`, `_lista.html` y `_tarjeta.html` en `apps/accounts/templates/users/` y estilos en `static/css/app.css`, reutilizando las clases del directorio. La tarjeta muestra los datos de FR-003 en su orden, con [data-model.md](data-model.md#accountsuser-ya-existe) `User.username`, `User.last_login` y `User.is_active`, y los textos de las cuentas sin empleado, sin nombre, desactivadas y con empleado dado de baja; los roles y textos largos se recortan y se leen completos con el cursor. Paginación compartida, título "Usuarios en sistema", "Mostrando X de Y" y el orden como texto. `templates/partials/_sidebar.html` marca "Empleados/Usuarios" en los dos espacios de nombres. `/usuarios/` se suma a la prueba de páginas de solo lectura de `tests/test_routes_permissions.py`. Los roles salen con la función de T605. Si el cambio pasa de unas 400 líneas, los estilos van en una tarea nueva, T635, con su propio commit. Casos: "Último acceso: 24 diciembre 2026"; empleado sin departamento o sin sucursal; escenarios 1 a 4 y 8 (`rh`, `jefe` y `empleado`: 403, sin registro de auditoría); página inexistente; a lo más 14 consultas, las mismas con 6 y con 48 tarjetas; la respuesta no contiene el hash de ninguna contraseña (FR-002 a FR-007, FR-010, FR-011, FR-027, FR-030)
  - **Resultado (2026-12-25)**: 31 pruebas nuevas; 1435 en verde. Ocho consultas con 6 y con 48 tarjetas. No hizo
    falta CSS nuevo, así que no hay T635. La línea del último acceso no lleva etiqueta oculta: su texto ya dice qué
    es. La barra con una sola pestaña y el formulario con solo `mostrar` son provisionales: los completan T611 y
    T610.
- [X] T610 [US1] Tests RED en `apps/accounts/tests/test_users_filters.py` (nuevo) y búsqueda y filtros: `AccountFilterForm` en `apps/accounts/forms.py` con los parámetros de [data-model.md](data-model.md#dirección-de-la-lista) (`q`, `rol`, `sucursal`, `departamento`, `estado`, `mostrar`, `pagina`), `_filtros.html`, y HTMX como en el directorio (`docs/ARQUITECTURA.md` §9.1): actualiza sin recargar, guarda la dirección, vuelve a la página 1 al filtrar y al inicio de la lista al paginar. "Limpiar filtros" conserva el tamaño de página. Casos: escenarios 5 a 7; combinación de filtros con su contador; se conservan al paginar y recargar; valores inválidos ignorados; sin resultados, "No se encontraron usuarios con esos filtros."; el título no cambia con "Desactivadas" (FR-008 a FR-010)
  - **Resultado (2026-12-25)**: 52 pruebas nuevas; 1486 en verde. A lo más 11 consultas con todos los filtros
    puestos, las mismas con 6 y con 48 tarjetas. `authz.selectors` gana `all_roles()`, porque el filtro incluye al
    rol Empleado. Sin CSS nuevo: la franja cabe en una fila a 1920 px, también con el botón de T623. Para T623: con
    ese botón cada campo queda en unos 239 px y hay que ver si el texto de la búsqueda se recorta.
- [X] T611 [US1] Tests RED en `apps/core/tests/test_views.py`, `apps/employees/tests/test_directory.py` y `apps/accounts/tests/test_users_list.py`, y barra de pestañas `templates/partials/_pestanas.html` en `apps/employees/templates/employees/directorio.html` y `apps/accounts/templates/users/usuarios.html`, con sus contadores (empleados activos y cuentas activas, sin que los cambien los filtros) y estilos en `static/css/app.css`. Las vistas de las dos apps calculan el contador de la otra pestaña solo si la persona puede verla (research R12). Sin `users.view`, `/empleados/` queda exactamente como en la 005, con una sola pestaña a todo el ancho y sin consultas de más. Cambiar de pestaña no arrastra los filtros (FR-001, FR-002; escenarios 1 y 8; SC-004)
  - **Resultado (2026-12-25)**: 18 pruebas nuevas; la suite, junto con T612, queda en 1507 en verde. Para `rh`,
    `jefe` y `empleado`, `/empleados/` es igual que antes: mismo HTML, sin contar espacios, y las mismas consultas
    en 30 de 30 páginas. Con `ti` solo cambia la pestaña nueva, que cuesta una consulta: 10 a lo más en
    `/empleados/` y 12 en `/usuarios/`. Quien reciba `users.view` sin `employees.view` ve solo la pestaña de
    usuarios y no tiene la entrada en el menú, que depende de `employees.view`; con los roles iniciales no ocurre.
- [X] T612 [US1] Test RED en `apps/accounts/tests/test_admin.py` y `site_url` de la consola hacia `users:directory` en `apps/accounts/admin.py`: con T616, es lo único que cambia de `/admin` en toda la spec (FR-033, FR-034)
  - **Resultado (2026-12-25)**: 3 pruebas nuevas; 1507 en verde. En español de México, Django escribe el enlace
    como "Ver sitio"; se deja así y solo cambia su destino.
- [X] T613 [US1] Verificación visual con `ui-verifier` contra `design/mockups/006-catalogo-usuarios/usuarios.html` y las notas de la sección 006 de `design/mockups/README.md` (criterios 1 a 6; el botón y el menú ⋮ se miden en T623 y T626), a 1920×1080 y con 3, 2 y 1 columnas. Incluye la pestaña de empleados con `ti` y, con `rh`, `jefe` y `empleado`, que coincide con sus capturas de la 005. Comprobar recargar y "Atrás" con filtros. Capturas `usuarios-*.png` en `specs/006-catalogo-usuarios/capturas/`
  - **Resultado (2026-12-25)**: criterios 1 a 6 cumplidos tras corregir cuatro detalles, y 1507 pruebas en verde.
    `ui-verifier` midió unas 140 propiedades iguales al boceto a 1920×1080 y comprobó búsqueda, filtros, páginas,
    recargar, "Atrás", "Adelante" y el paso entre pestañas, sin errores en la consola. Corregido: la tarjeta
    desactivada medía 4 px más que las otras; la pestaña inactiva y su contador tenían contraste de 4.13 y 3.86
    (ahora 5.80 y 5.42); el texto de la búsqueda se recortaba, y ahora dice "Usuario, nombre o correo…"; en
    teléfono, los textos de las dos pestañas quedaban sin centrar. Con un botón simulado de 180 px, la franja sigue
    en una fila y nada se recorta (T623 lo mide con el real). `/empleados/` con `rh`, `jefe` y `empleado` queda
    igual que antes, y las tarjetas dadas de baja miden lo mismo a 1920, 390 y 360 px. A 1024 px, "Todos los
    departamentos" y el texto de la búsqueda se recortan un poco.

**Checkpoint**: TI sabe quién tiene acceso, con qué roles y si lo usa. Entregable sola: no escribe nada.

---

## Phase 4: Foundational de escritura (servicios de cuentas y ventana que no se cierra) ⚠️ riesgo (d) y (e)

**Purpose**: las cuatro escrituras de la intranet, revisadas antes de que exista una pantalla que las use
(research R4 a R6 y R8).

**⚠️ CRITICAL**: las historias 2 a 5 no empiezan antes de cerrar T620.

Vale para T615 y T617 a T619, en `apps/accounts/services.py`, con tests en `apps/accounts/tests/test_account_services.py`
(nuevo) y `test_concurrency.py`:

- Cada función empieza con `require(actor, "users.manage")` y va en una sola transacción: si falla la auditoría,
  no queda ningún cambio ni se devuelve contraseña.
- Toda negación sale como `AccessDenied("users.manage", account)`, también la de quien pierde el rol TI a media
  operación y la de quien recibió `users.manage` sin tener el rol TI.
- Cada función tiene una prueba en la que falla la escritura de la auditoría: la cuenta queda como estaba.
- Cada prueba comprueba el registro exacto de [data-model.md](data-model.md#auditoría-audit_log) y que la
  contraseña no aparece en él.
- Las pruebas de la consola (`test_admin.py`, `test_services.py`, `test_reset_password.py`) siguen en verde **sin
  cambios** (FR-033). La única excepción es T616.

- [X] T614 Ventana que solo se cierra con "Listo" (research R6): en `static/js/app.js`, unas 8 líneas que cancelan `hide.bs.modal` mientras la ventana contenga `data-keep-open`; "Listo" quita el atributo y cierra. El proyecto no tiene pruebas automáticas de JavaScript, así que la prueba es un guion de ego-browser sobre una página temporal fuera del repositorio. Se corre primero con el `app.js` actual y debe fallar (hoy Escape cierra la ventana con `data-keep-open`); después del cambio debe pasar: Escape y el clic fuera no la cierran, "Listo" sí, y las ventanas de empleados se cierran como siempre y devuelven el foco. Mismo commit: `docs/ARQUITECTURA.md` §9.1 (FR-021)
  - **Resultado (2026-12-26)**: guion de ego-browser con teclas y clics reales, cinco escenarios. Con el `app.js`
    anterior fallan los cuatro de la ventana nueva y pasa el de las ventanas de siempre; con el cambio pasan los
    cinco. Son 15 líneas, no 8, porque "Listo" también cierra si se pulsa durante la animación de apertura. Para
    T622: el contenido lleva `data-keep-open` y "Listo" lleva `data-modal-done`, sin X ni `data-bs-dismiss`.
- [X] T615 Tests RED y `create_account(actor, data, roles)` en `apps/accounts/services.py`: `create_user` gana `roles=()` y deja un solo `users.create` con todos los roles, incluido Empleado; devuelve la contraseña, que se guarda según [data-model.md](data-model.md#accountsuser-ya-existe) `User.password`. Con empleado, ignora nombre y apellidos. El usuario repetido, también si otra persona lo tomó después de validar, y el empleado con cuenta o dado de baja se devuelven como error de su campo, sin crear nada. Concurrencia (MySQL, dos conexiones): dos altas con el mismo usuario y dos con el mismo empleado; solo procede una. Mismo commit: `docs/ARQUITECTURA.md` §11.1, con los cuatro servicios (FR-014 a FR-017, FR-021, FR-029, FR-030)
  - **Resultado (2026-12-26)**: 18 pruebas nuevas; 1525 en verde. `create_user` sin `roles` hace lo mismo que
    antes y las pruebas de la consola no cambiaron. `_denied_as_intranet(account)` convierte las negaciones de los
    servicios de la consola en `AccessDenied`; lo usan también T617 a T619. El formato del nombre de usuario lo
    valida el formulario (T621), no el servicio. Desde esta fase las pruebas corren con un MySQL descartable y, para
    ir rápido, con un cifrado de contraseñas más ligero; la suite con la configuración real se corre al cerrar.
- [X] T616 Tests RED en `apps/accounts/tests/test_services.py` y `apps/accounts/tests/test_admin.py`, y nombre en la auditoría de `update_user` (`apps/accounts/services.py`): cuando cambian, [data-model.md](data-model.md#accountsuser-ya-existe) `User.first_name` y `User.last_name` van en `changes`, con el valor anterior y el nuevo, dentro del mismo `users.update` que los demás cambios. La función la usa también la consola: ahí, cambiar solo el nombre deja ahora un registro y todo lo demás queda igual. Casos: solo el nombre; nombre y roles a la vez, un solo registro; sin cambios, ninguno; si falla la auditoría, el nombre queda como estaba; `users.create` no cambia. Una prueba más fija lo que no debe cambiar, y pasa desde el principio: cambiar el empleado en `/admin` conserva la contraseña y las sesiones de la cuenta. Commit propio, porque toca una función compartida (FR-029, FR-033; SC-006; research R4)
  - **Resultado (2026-12-26)**: 7 pruebas nuevas; 1532 en verde. Dos pruebas anteriores cambian lo que esperan,
    porque editaban el nombre junto con otro dato: `test_update_user_saves_other_fields_of_the_own_account` y
    `test_other_fields_of_the_own_account_can_be_saved`. Cambiar el empleado en `/admin` sigue sin tocar la
    contraseña ni las sesiones.
- [X] T617 Tests RED y `update_account(actor, account, data, roles, seen_state)` en `apps/accounts/services.py`: escribe sobre la cuenta leída con bloqueo, así que un acceso ocurrido entre medias conserva su [data-model.md](data-model.md#accountsuser-ya-existe) `User.last_login`; devuelve la contraseña nueva o `None`. Casos: cambiar o quitar el empleado restablece la contraseña, cierra las sesiones y deja `users.update` y `users.reset_password`, todo o nada; lo mismo en una cuenta desactivada, que sigue desactivada; vincular por primera vez conserva contraseña y sesiones, también en la cuenta propia sin empleado; si el usuario, el empleado, el nombre, los roles o el estado cambiaron desde que se abrió (cinco casos), el mensaje de data-model.md, sin guardar, sin registro y sin contraseña nueva (research R4); en una cuenta sin empleado, cambiar solo el nombre deja un `users.update`, y con empleado el nombre enviado se ignora y no se registra; sin cambios, sin registro; en la cuenta propia, otros roles (B2) u otro empleado, `AccessDenied`, y su nombre de usuario sí se puede cambiar. Fila 36 de `docs/PERMISOS.md` §12 en `apps/authz/tests/test_decision_table.py`. Concurrencia: dos personas de TI que se quitan el rol mutuamente; cambio de empleado y baja de ese empleado; edición en la intranet y en `/admin` a la vez: si la consola guardó primero, la intranet no guarda y avisa (FR-016, FR-018, FR-020, FR-029 a FR-031, FR-037; SC-007)
  - **Resultado (2026-12-26)**: 42 pruebas nuevas; 1574 en verde. La consola no cambia: de `update_user` solo se
    sacó a una función la lectura con bloqueo del empleado, para usarla también aquí. Una ventana desactualizada se
    avisa antes de mirar B2: no es una manipulación y no deja `DENY`. Para T624: el campo oculto lleva
    `edit_state(account, employee, roles)`, con el empleado actual aunque esté dado de baja.
- [X] T618 Tests RED y `reset_account_password(actor, account)` en `apps/accounts/services.py`: devuelve la contraseña nueva; la anterior y las sesiones abiertas dejan de servir. En la cuenta propia, `AccessDenied` (B7, fila 35 de `docs/PERMISOS.md` §12, en `apps/authz/tests/test_decision_table.py`); en una desactivada, el mensaje de data-model.md y sin registro (FR-022, FR-025, FR-029, FR-030; SC-007)
  - **Resultado (2026-12-26)**: 11 pruebas nuevas; 1585 en verde. Manda el estado guardado en la BD, no el que traiga
    la ventana. `/admin` sigue pudiendo restablecer una cuenta desactivada.
- [X] T619 Tests RED y `set_account_active(actor, account, active)` en `apps/accounts/services.py`: cambia solo [data-model.md](data-model.md#accountsuser-ya-existe) `User.is_active`, con un `users.update`; devuelve `False`, sin registro, si ya estaba así. Desactivar cierra las sesiones y conserva roles, vínculo y contraseña; activar no revive una sesión anterior y se rechaza si el empleado está dado de baja, con el mensaje de la 005. En la cuenta propia, desactivar es `AccessDenied` (B7, fila 34 de `docs/PERMISOS.md` §12, en `apps/authz/tests/test_decision_table.py`). Concurrencia: dos personas de TI que se desactivan mutuamente; siempre queda una activa (FR-023 a FR-025, FR-029 a FR-031; SC-007)
  - **Resultado (2026-12-26)**: 19 pruebas nuevas; 1604 en verde y cobertura del 99.90 %. Devuelve `True` si cambió el
    estado y `False` si ya estaba así; el aviso de cada caso lo pone la vista (T629).
- [X] T635 Tests RED en `apps/accounts/tests/test_concurrency.py` y `with_locked_account` en `apps/accounts/views.py`, para "Cambiar contraseña" en la intranet (`apps/accounts/urls.py`) y en la consola (`apps/accounts/admin.py`): el envío se atiende con la cuenta bloqueada y recién leída (`lock_own_account`, en `apps/accounts/services.py`). Tarea añadida el 2026-12-26 por decisión del usuario, a partir de un hallazgo de T620 que ya existía antes de la 006: si TI restablecía la contraseña o quitaba el empleado mientras la persona guardaba la suya, ganaba la persona y conservaba el acceso. En pantalla no cambia nada. Casos, en las dos pantallas y en los dos órdenes: vale la contraseña que vio TI, el nombre de usuario que puso TI se conserva y la sesión de la persona deja de servir. Mismo commit: `docs/ARQUITECTURA.md` §7 (FR-037, SC-007)
  - **Resultado (2026-12-26)**: 4 pruebas nuevas, en rojo antes del cambio; 1618 en verde. Las pruebas anteriores de
    "Cambiar contraseña" no cambiaron. Si TI llega primero, la persona ve el error de siempre en su contraseña
    actual; si llega después, espera a que termine el guardado y manda lo que hizo TI.
    El rechequeo pidió además que, si falla el propio bloqueo, el informe de error de Django no lleve las
    contraseñas escritas: 2 pruebas más.
- [X] T620 Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de los commits completos de T615 a T619 (`apps/accounts/services.py` y sus pruebas, también las de `apps/authz/tests/`) contra FR-018, FR-020 a FR-031, FR-033 y FR-037, con atención a las transacciones, los bloqueos, las negaciones registradas y que la consola solo cambia en lo que dice T616. Los hallazgos se corrigen antes de la fase 5 y se anotan aquí
  - **Resultado (2026-12-26)**: aprobada, sin hallazgos críticos. `gentle-ai-verify` hizo fallar cada escritura, una
    por una, y nada quedó a medias; con seis operaciones a la vez no hubo interbloqueos y siempre quedó una persona de
    TI activa; 900 operaciones de la consola dan lo mismo que antes, salvo el nombre en la auditoría (T616).
  - **Corregido aquí**: si RH corregía el nombre del empleado con la edición abierta, guardar sin cambios dejaba un
    cambio de empleado falso en la auditoría; y unos roles propios manipulados, enviados con un estado de ventana
    falso, se rechazaban sin dejar `DENY`. Ahora los roles propios se miran antes que la ventana desactualizada, y
    el empleado propio, después. Además, 10 pruebas para reglas que ninguna protegía. El fallo de "Cambiar
    contraseña" fue a T635.
  - **Para tener en cuenta en T624**: en la cuenta propia, si los roles no llegan, el formulario debe pasar los
    guardados; pasar los que mostró la ventana daría un 403 a quien solo la tenía desactualizada.
  - **Aceptado**: el cifrado de la contraseña nueva se calcula con la cuenta bloqueada, menos de un segundo.
  - **Cierre de la fase**: revisión nativa del rango `9e97fd4..cfbc04d` (riesgo y fiabilidad) aprobada sin hallazgos.
    1620 pruebas en verde con la configuración real, cobertura del 99.90 % y `apps/authz` al 100 %.

**Checkpoint**: las cuatro escrituras funcionan y están revisadas; en pantalla no cambia nada.

---

## Phase 5: User Story 2 - TI crea una cuenta (Priority: P1)

**Goal**: "+ Nuevo Usuario" abre la ventana de usuario, empleado y roles, y al guardar muestra la contraseña una
sola vez.

**Independent Test**: con `ti`, crear la cuenta de un empleado con el rol Jefe, entrar con la contraseña en otra
sesión y ver su nombre y su rol en la barra lateral.

- [X] T621 [US2] Tests RED en `apps/accounts/tests/test_users_forms.py` (nuevo) y `AccountForm` para el alta en `apps/accounts/forms.py`, con los campos en el orden de FR-013: usuario con las reglas de [data-model.md](data-model.md#accountsuser-ya-existe) `User.username`; "Empleado" con "Seleccione un empleado…" (sin valor, se rechaza con el mensaje de data-model.md), "Sin empleado" (`ninguno`) y los empleados activos y sin cuenta como "Ana López (1024)" (research R7); [data-model.md](data-model.md#accountsuser-ya-existe) `User.first_name` y `User.last_name`, opcionales y solo sin empleado; roles en casillas, sin el rol Empleado (FR-013 a FR-017; escenarios 4 a 6)
  - **Resultado (2026-12-31)**: 30 pruebas nuevas. Si el empleado elegido recibió cuenta o baja con la ventana
    abierta, el error dice cuál de las dos, con los mensajes que ya existían (`link_block`, en `services.py`). Los
    empleados salen por apellidos, como en la consola.
- [X] T622 [US2] Tests RED en `apps/accounts/tests/test_users_create.py` (nuevo) y alta en `/usuarios/nuevo/`: vista `create` (`@require_perm("users.manage")`, `@never_cache`, `@sensitive_variables("password")`), ruta en `urls_users.py`, `_formulario.html` y `_contrasena.html`, botón `user-new` en `_filtros.html` con `{% if_can "users.manage" %}` y estilos en `static/css/app.css` (nombre y apellidos con `:has()`, casillas, contraseña). La respuesta que genera la contraseña la lleva solo en la ventana, con `data-keep-open`, sin X, y lanza `users-changed`, que actualiza la lista por detrás conservando búsqueda, filtros y página; no usa los avisos. `hx-sync="this:drop"` y `hx-disabled-elt` contra el doble envío. Casos: escenarios 1 a 7, con entrada real por usuario y por correo; errores bajo su campo con lo escrito; aviso junto al rol TI; GET sin HTMX redirige a la lista; `rh`: 403, sin cambios y con su `DENY`; quien tiene `users.view` sin `users.manage` no ve el botón; la contraseña no aparece en `audit_log`, `django_admin_log`, la sesión, los avisos, los registros ni en una segunda petición, y su respuesta lleva `Cache-Control: no-store` (FR-012 a FR-017, FR-019, FR-021, FR-029, FR-030; SC-005, SC-006; research R5)
  - **Resultado (2026-12-31)**: 29 pruebas nuevas; 1679 en verde. La contraseña sale solo de `_password_window`, que
    usan también T625 y T627. "Nombre de usuario" ocupa todo el ancho, como "Empleado": a media fila quedaba un hueco
    cuando nombre y apellidos están ocultos.
- [X] T623 [US2] Verificación visual con `ui-verifier` contra `specs/005-empleados/capturas/ventana-alta.png` y la sección 006 de `design/mockups/README.md` (criterios 3, 8 y 9), y en el navegador: "Nombre" y "Apellidos" solo con "Sin empleado"; Escape y el clic fuera no cierran la contraseña; doble clic en "Registrar Usuario"; cerrar con el alta en camino; sesión vencida con la ventana abierta. Capturas `ventana-alta*.png` y `ventana-contrasena.png` en `specs/006-catalogo-usuarios/capturas/`
  - **Resultado (2026-12-31)**: criterios 3, 8 y 9 cumplidos: 328 medidas iguales a las de la ventana de empleados y
    ninguna distinta. Escape y el clic fuera no cierran la contraseña, no queda en el DOM ni al volver atrás, y con la
    sesión vencida se llega a la pantalla de acceso completa.
  - **Corregido aquí**: con una respuesta rápida, el segundo clic de un doble clic en "Registrar Usuario" caía sobre
    "Listo" y cerraba la contraseña sin que nadie la viera. Ahora "Listo" no responde durante el primer segundo
    (`static/js/app.js`); comprobado con clics a 120, 250, 400 y 600 ms y con Enter sostenido.
  - **Se queda así**: tras enviar con el ratón, Escape no hace nada hasta que llega la respuesta, igual que en
    empleados. A 1280 px se recortan el texto de la búsqueda y "Todos los departamentos", como en el directorio. Si se
    cierra la ventana con el alta en camino, al pulsar "Listo" el foco queda en la página (límite ya conocido).

**Checkpoint**: TI da acceso a una persona nueva sin entrar a la consola.

---

## Phase 6: User Story 3 - TI modifica una cuenta y sus roles (Priority: P2)

**Goal**: ⋮ → "Editar" abre la ventana del alta con los datos cargados.

**Independent Test**: con `ti`, agregar el rol RH a `empleado`, ver sus opciones en otra sesión, quitárselo y
comprobar que las pierde.

- [X] T624 [US3] Tests RED en `apps/accounts/tests/test_users_forms.py` y modo edición de `AccountForm` en `apps/accounts/forms.py`: datos cargados; "Empleado" ofrece además el actual; lo que la cuenta tenía al abrir (usuario, empleado, nombre, roles y estado), resumido en un campo oculto; una cuenta con empleado conserva su propio nombre y lo ofrece al elegir "Sin empleado". En la cuenta propia, los roles y el empleado que ya tiene se dibujan deshabilitados; si no llegan, valen los guardados, y si llegan distintos pasan al servicio, nunca se descartan en silencio (research R8; FR-013, FR-015, FR-016, FR-018, FR-037)
  - **Resultado (2026-12-31)**: 22 pruebas nuevas. En la cuenta propia, lo que el navegador no envía vale lo guardado
    en ese momento. Si el empleado con el que se abrió la ventana ya no es el de la cuenta, el formulario lo deja pasar
    para que el servicio avise de que los datos cambiaron, en lugar de culpar al campo.
- [X] T625 [US3] Tests RED en `apps/accounts/tests/test_users_update.py` (nuevo) y edición en `/usuarios/<id>/editar/`: vista `update` con las mismas protecciones de T622, ruta, `_formulario.html` con el título, la descripción y el botón de edición y el aviso `employee-notice`, y menú ⋮ con "Editar" en `_tarjeta.html` (`{% if_can "users.manage" %}`), con las clases del directorio. Si cambió el empleado, responde `_contrasena.html`; si no, cierra la ventana con "Cambios guardados." y la lista conserva búsqueda, filtros y página. Casos: escenarios 1 a 6, con las sesiones reales de la otra persona (rol nuevo en su siguiente petición; sesión, contraseña y correo anteriores sin acceso); envío manipulado de la cuenta propia: 403, sin cambios y con `DENY`; cambio en dos pasos por "Sin empleado"; primera vinculación; quien edita pierde el rol TI con la ventana abierta; empleado que recibió cuenta o baja entre medias; otra persona cambió el empleado con la ventana abierta y aquí solo se marca un rol: aviso en `form-error`, y el nuevo empleado conserva su acceso; la advertencia junto a "Empleado" sale solo si la cuenta tiene empleado; misma prueba de fugas de T622 (FR-012, FR-013, FR-018 a FR-020, FR-029, FR-030, FR-037; SC-007)
  - **Resultado (2026-12-31)**: 45 pruebas nuevas; 1746 en verde. La cuenta se carga con `visible_accounts`, que ahora
    usa también la lista: con `users.manage` y sin `users.view`, la dirección responde 404, como en el directorio.
- [X] T626 [US3] Verificación visual con `ui-verifier` contra `specs/005-empleados/capturas/ventana-edicion.png` y `menu-tarjeta.png` y la sección 006 de `design/mockups/README.md` (criterios 7 y 8): menú ⋮, edición de otra cuenta y de la propia, con sus campos deshabilitados, y contraseña nueva tras cambiar el empleado. Capturas `ventana-edicion*.png` en `specs/006-catalogo-usuarios/capturas/`
  - **Resultado (2026-12-31)**: criterio 8 cumplido, y el 7 en la medida, el estilo y "Editar"; las demás opciones del
    menú se miden en T628 y T630. 216 medidas iguales a las de empleados. Probado con sesiones reales: el rol nuevo vale
    en el siguiente clic, el cambio de empleado cierra la sesión anterior y dos ventanas de TI con la misma cuenta no se
    pisan.
  - **Corregido aquí**: el aviso de que los datos cambiaron quedaba pegado al primer campo; y en la cuenta propia,
    "Empleado" parecía una lista sin elegir: ahora va sin fondo ni flecha.
  - **Sin comprobar**: elegir en las listas con el ratón. ego-browser no puede pulsar la lista nativa; se usó el
    teclado, como en T623.

**Checkpoint**: los cambios de puesto se atienden en la intranet.

---

## Phase 7: User Story 4 - TI restablece una contraseña (Priority: P2)

**Goal**: ⋮ → "Restablecer contraseña" pide confirmar y muestra la nueva una sola vez.

**Independent Test**: con la sesión de `empleado` abierta, restablecer su contraseña: la sesión y la contraseña
anteriores dejan de servir y la nueva entra.

- [X] T627 [US4] Tests RED en `apps/accounts/tests/test_users_password.py` (nuevo) y restablecimiento en `/usuarios/<id>/contrasena/`: vista `reset_password` con las protecciones de T622, ruta, `_restablecer.html` (pregunta con el usuario y el nombre de la persona, y sus consecuencias) y opción en el menú ⋮, solo en cuentas activas y ajenas. Al confirmar responde `_contrasena.html`. Casos: escenarios 1 a 4; el GET no cambia nada; cuenta desactivada con la ventana abierta, con el mensaje de data-model.md; cuenta sin empleado; envío a la cuenta propia y de `rh`: 403, sin cambios y con `DENY`; un solo `users.reset_password`; misma prueba de fugas de T622 (FR-012, FR-021, FR-022, FR-025, FR-029, FR-030; SC-006, SC-007)
  - **Resultado (2026-12-31)**: 24 pruebas nuevas; 1770 en verde. La regla de la cuenta propia está en un solo sitio
    (`require_password_reset`), que usan el servicio y la ventana. La ventana de la contraseña muestra el nombre de
    usuario guardado en ese momento, aunque otra persona lo haya cambiado. "ana.lopez (Ana López)" sale de
    `_account_label`, que usa también T629.
- [X] T628 [US4] Verificación visual con `ui-verifier` contra `specs/005-empleados/capturas/ventana-baja.png` y la sección 006 de `design/mockups/README.md` (criterios 7, 9 y 10): confirmación, foco inicial en "Cancelar", contraseña nueva y doble clic en "Restablecer". Capturas `ventana-restablecer*.png` en `specs/006-catalogo-usuarios/capturas/`
  - **Resultado (2026-12-31)**: criterio 9 cumplido, y el 7 y el 10 en lo que toca a restablecer. 170 medidas iguales a
    las de la ventana de baja; la única distinta es la prevista: "Restablecer" va en el color primario. "Cancelar",
    Escape y la X no cambian nada; con doble clic hay un solo envío y la contraseña a la vista es la que sirve. Son
    cinco pasos desde que se abre la pestaña (SC-003). El README de bocetos dice ahora qué descripción lleva la
    variante bloqueada.

**Checkpoint**: una contraseña olvidada se resuelve en menos de 30 segundos (SC-003).

---

## Phase 8: User Story 5 - TI desactiva y activa una cuenta (Priority: P2)

**Goal**: ⋮ → "Desactivar" corta el acceso en el momento y "Activar" lo devuelve.

**Independent Test**: desactivar `empleado` con su sesión abierta: la pierde y no entra; activarlo: entra con su
contraseña de siempre.

- [X] T629 [US5] Tests RED en `apps/accounts/tests/test_users_status.py` (nuevo) y vistas `deactivate` y `activate` en `/usuarios/<id>/desactivar/` y `/usuarios/<id>/activar/`, con sus rutas, `_desactivar.html`, `_activar.html` y las opciones del menú ⋮ según la tabla de estados de [data-model.md](data-model.md#estados). Al confirmar, la ventana se cierra con el aviso de data-model.md y la lista se actualiza. Casos: escenarios 1 a 4, con sesiones reales y la persona todavía en el directorio; cuenta sin empleado, sin la consecuencia del directorio; empleado dado de baja: la ventana dice por qué y solo ofrece "Cerrar", y un envío directo se rechaza; regreso completo de una baja (RH reactiva y después TI activa); estado que cambió con la confirmación abierta, sin segundo registro; envío a la cuenta propia y de `rh`: 403, sin cambios y con `DENY` (FR-012, FR-023 a FR-025, FR-029, FR-030; SC-006, SC-007)
  - **Resultado (2026-12-31)**: 31 pruebas nuevas; 1801 en verde. Las tres confirmaciones comparten `_confirm_window`
    y la regla B7, `require_other_account` (antes `require_password_reset`). "Seguirá en el directorio de empleados."
    sale solo si el empleado está activo: con uno dado de baja no sería cierto.
- [X] T630 [US5] Verificación visual con `ui-verifier` contra `specs/005-empleados/capturas/ventana-baja.png` y `ventana-reactivar.png` y la sección 006 de `design/mockups/README.md` (criterios 6, 7 y 10): las dos confirmaciones, la variante bloqueada, el menú de una cuenta desactivada y el de la propia. Capturas `ventana-desactivar.png`, `ventana-activar*.png` y `menu-*.png` en `specs/006-catalogo-usuarios/capturas/`
  - **Resultado (2026-12-31)**: criterios 6, 7 y 10 cumplidos: 477 medidas iguales a las de la baja, la reactivación y
    el menú de empleados. Recorrido completo con sesiones reales: desactivar saca a la persona, activar le devuelve su
    contraseña de siempre, y el regreso de una baja pasa por RH y después por TI. Se rehicieron las capturas de la lista
    que ya no mostraban el menú ni "+ Nuevo Usuario".
  - **Corregido aquí** (`static/js/app.js`, vale también para las ventanas de empleados): mientras la ventana se
    cerraba, un segundo clic enviaba otra vez el formulario; en una edición bien guardada podía abrirse "Los datos de
    esta cuenta cambiaron…". Y si la contraseña llegaba en esos 300 ms, se perdía sin que nadie la viera. Comprobado
    con 36 respuestas durante el cierre y 42 guardados con uno y dos clics.
  - **Se queda así**: al desactivar o activar, la tarjeta desaparece y el foco queda en la página, como en la baja de
    empleados.

**Checkpoint**: las cinco historias funcionan completas y por separado.

---

## Phase 9: Polish & Cross-Cutting Concerns

- [X] T631 Prueba de B6 de punta a punta en `apps/accounts/tests/test_users_permissions.py` (nuevo): con `users.manage` y `users.view` dados al rol RH desde la consola, `rh` ve la lista sin "+ Nuevo Usuario" ni ⋮, los GET de las cinco ventanas responden 403 sin registro, y los cinco POST responden 403, no cambian nada y dejan su `DENY`; con `users.manage` solo, `/usuarios/` sigue en 403. Primero se corre con `BLOCK_RULES` vacía en la copia de trabajo, sin commit, y debe fallar; con B6 en su lugar, pasa. Si algo falla entonces, se corrige en este commit (FR-012, FR-026, FR-027, FR-030; SC-004, SC-005)
  - **Resultado (2026-12-31)**: 21 pruebas nuevas; 1822 en verde. Con `BLOCK_RULES` vacía fallan seis: la lista sin
    botones y las cinco ventanas. Los cinco envíos se niegan también sin B6, porque los servicios exigen el rol TI por
    su cuenta: son dos barreras. No hubo que corregir nada; `apps/authz` no cambia.
- [X] T632 Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de los commits completos de T614 (`static/js/app.js`), T622, T625, T627, T629 y T631 (`apps/accounts/views.py`, `forms.py` y `templates/users/`), y de cualquier corrección que T631 haya hecho en `apps/authz`, contra FR-012, FR-018, FR-019, FR-021, FR-022, FR-025, FR-030 y FR-037: por dónde podría salir una contraseña, qué se niega y qué queda registrado. Los hallazgos se corrigen antes de T634 y se anotan aquí
  - **Resultado (2026-12-31)**: sin hallazgos críticos ni graves. `gentle-ai-verify` probó 9 tipos de persona, 5
    ventanas y 7 métodos: nadie sin el rol TI administra cuentas, cada escritura negada deja un solo `DENY`, y la
    contraseña no sale en cabeceras, sesión, auditoría ni registros. De 71 cambios hechos a propósito en el código, los
    que nadie notaba y tenían consecuencias ya tienen su prueba.
  - **Corregido aquí**, con 28 pruebas en `test_users_hardening.py` (21 en rojo antes del cambio):
    - En la cuenta propia, un envío manipulado con valores inválidos se rechazaba como error de campo, sin quedar en la
      auditoría. Ahora se niega antes de validar, con su `DENY` (FR-018, FR-030).
    - Si fallaba el dibujo o el cifrado de la contraseña, el informe de error de Django la mostraba.
    - Un `employee` de miles de cifras o un estado de ventana malformado daban error 500.
    - Una respuesta lenta de otra opción del menú podía tapar la contraseña a la vista (`static/js/app.js`);
      comprobado en el navegador con la versión anterior y la nueva.
  - **Aceptado**: en la cuenta propia, otro empleado enviado con un estado de ventana falso responde "los datos
    cambiaron", sin `DENY` y sin guardar nada: no se distingue de una ventana vieja (T617). Y un envío sin HTMX sobre
    una cuenta ajena vuelve a la lista sin guardar: quien lo envía sí tiene permiso.
- [X] T633 Rendimiento con 2,000 cuentas según `specs/006-catalogo-usuarios/quickstart.md` §6, en una BD descartable: abrir, buscar, filtrar por rol, cambiar de página y abrir "+ Nuevo Usuario", con 48 tarjetas. Menos de 1 segundo cada uno y a lo más 14 consultas por petición de la lista. Las medidas se anotan aquí; si falta un índice, se detiene y se consulta, porque el plan no prevé cambios de tablas (SC-008)
  - **Resultado (2026-12-31)**: SC-008 cumplido sin índices nuevos. Con 2,000 cuentas (1,899 activas), 48 tarjetas y el
    servidor en el mismo equipo, medianas de cinco medidas en el navegador: abrir la pestaña, 240 ms; buscar "lopez",
    429 ms, de los que 311 son la espera del campo; filtrar por rol, 126 ms; cambiar de página, 175 ms;
    "Desactivadas", 110 ms; y "+ Nuevo Usuario", 111 ms más la animación, con 315 empleados en la lista. El máximo de
    todas fue 565 ms. La lista usa 12 consultas con cualquier filtro. Falta medirlo en el NAS, con la red y el MySQL
    aparte.
- [X] T634 Recorrido completo de `specs/006-catalogo-usuarios/quickstart.md` (§1 a §5), incluida la migración sobre una BD con la 005 y los tiempos de SC-001 a SC-003; ruff y cobertura (`apps/authz` 100 %, resto ≥ 80 %); capturas completas; comprobar que los documentos de FR-036 dicen lo que se construyó; estado de la 006 en `CONTEXTO_PROYECTO.md` §4, "Status" de `spec.md` en "Implementada" con su fecha y casillas de este archivo
  - **Resultado (2026-12-31)**: 1850 pruebas en verde con la configuración real, cobertura del 99.91 % y `apps/authz` al
    100 %, también por ramas; ruff sin avisos y `makemigrations --check` sin cambios.
    - **Migración** (quickstart §2): sobre una BD con la 005 y un rol ajustado a mano, agrega `users.manage` a TI y no
      cambia ningún otro permiso, cuenta, rol ni vínculo; igual si `sync_permissions` lo creó antes. `seed_dev` se puede
      repetir sin duplicar.
    - **Recorrido** (§4 y §5): hecho en el navegador, por historias, en T623, T626, T628 y T630. B6, la cuenta propia y
      que la contraseña no quede guardada están en las pruebas (T631 y T632). La consola no se recorrió a mano otra vez,
      salvo desactivar y activar una cuenta en T628; la cubren sus pruebas, que siguen en verde.
    - **Tiempos**: SC-001, 2.3 s; SC-002, 3.8 s; y SC-003, 2.7 s. Son del navegador automatizado, sin pausas para leer;
      una persona tardará más, con margen de sobra.
    - **Documentos** (FR-036): dicen lo que se construyó. FR-023 precisa ahora que "seguirá en el directorio" vale si el
      empleado está activo.
  - **Cierre de la fase**: revisión nativa (riesgo y fiabilidad) del código de producto de las fases 5 a 9, aprobada con
    cuatro avisos que no bloquean. Por tamaño, las pruebas, las capturas y los documentos quedaron fuera de ella; las
    pruebas las revisó T632. Dos avisos no aplican. Los otros dos se aceptan, por raros, y se resuelven restableciendo de
    nuevo: si se cancela un restablecimiento en camino y se confirma otro, solo se ve la primera contraseña que llegue; y
    si alguien cambia el nombre de usuario en el mismo instante, la ventana muestra el anterior.

---

## Dependencies & Execution Order

```text
Fase 1 (T601 → T602) → Fase 2 (T603 → T604 → T605 → T606) → US1 (T607 a T613)
  → Fase 4 (T614 → T615 → T616 → T617 → T618 → T619 → T620) → US2 → US3 → US4 → US5 → Fase 9
```

- **US1** depende de las fases 1 y 2. Es entregable sola y no necesita la fase 4.
- **US2** depende de la US1 (el botón y la lista que se actualiza) y de la fase 4.
- **US3, US4 y US5** dependen de la US2 (`_contrasena.html`, `users-changed`) y no entre sí. El menú ⋮ lo crea la
  primera que se haga; en este orden, T625.
- **T607** y **T608** pueden empezar después de T606. T609 necesita T608; T610 y T611 necesitan T609; T612, también.
- Dentro de cada historia: tests → selector o servicio → formulario → vista → estilos → verificación visual.

### Parallel Opportunities

- T607 y T608 entre sí (archivos distintos).
- La fase 4 va en orden: T614 y T615 editan `docs/ARQUITECTURA.md`, y T615 a T619, `services.py`.
- Las historias 3, 4 y 5 no dependen entre sí, pero comparten `views.py`, `urls_users.py` y `_tarjeta.html`: se
  hacen en orden.

```text
# Ejemplo, historia 1:
T607  apps/accounts/management/commands/seed_dev.py + test_commands.py
T608  apps/accounts/selectors.py + test_selectors.py
```

---

## Implementation Strategy

- **MVP**: fases 1 y 2 más la US1. TI ve quién tiene acceso; las cuentas se siguen administrando en `/admin`.
- **Entrega incremental**: + fase 4 y US2 (alta) → + US3 (edición) → + US4 (contraseña) → + US5 (activar y
  desactivar). La consola sirve de respaldo en cada paso.
- **Sesiones**: una por fase; al cerrar cada una, casillas marcadas y `engram sync` en el último commit.
- **PR**: dos, con capturas (decisión del usuario, 2026-12-25). El primero, con las fases 1 a 3: la lista se entrega
  sola, porque no escribe nada. El segundo, con las fases 4 a 9, en una rama nueva desde `main`. El push y el merge
  los hace el usuario.

## Notes

- **Despliegue**: `0005_users_manage` escribe en la BD. En el NAS exige respaldo previo de MySQL, que hace el
  usuario (quickstart §2).
- **JavaScript**: sin pruebas automáticas en el proyecto. Lo de T614 se vuelve a comprobar con las pantallas
  reales en T623, T626 y T628.
- **Límite conocido del foco** (research, "Comprobado en el navegador"): si se cierra la ventana con el alta en
  camino, se reabre con la contraseña y, al pulsar "Listo", el foco queda en la página y no en el botón. El plan
  no lo corrige; T623 lo anota.
- **Límite conocido** (research R5): si dos personas de TI restablecen la misma cuenta a la vez, vale la última.
- **Tratamiento**: los mensajes nuevos van de usted. "reactívalo", de la 005, se reutiliza tal cual; pasarlo a
  "reactívelo" toca código y pruebas de la 005, y va aparte, por ODD.
- Las pruebas de concurrencia (T615, T617 y T619) necesitan MySQL; con SQLite no dicen nada.
- FR-036 se cumplió en su mayor parte con el commit de la spec. Lo que falta (`docs/PERMISOS.md` §2, §4 y §9;
  `docs/ARQUITECTURA.md` §9.1 y §11) va en T603 a T605, T614 y T615.
