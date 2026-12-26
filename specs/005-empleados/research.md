# Research: Directorio de empleados (005)

Decisiones técnicas. El stack y las decisiones 30 a 32 de `CONTEXTO_PROYECTO.md` no se reabren. Lo
marcado **Comprobado** se ejecutó contra Django 5.2.20, o en el navegador (Chromium) con el `htmx.min.js`
2.0.8 y el Bootstrap del repositorio sobre un servidor de prueba.

## R1. Cambiar los permisos iniciales sin pisar los ajustes de TI

- **Decisión**: migración `authz/0004_directory_for_everyone`. Busca el rol por `system_key="base"` y
  trata cada permiso por separado, comparando su **valor actual** con el que cargó la 004:
  `employees.view` pasa a `all` solo si está en `own`; `documents.view` se borra solo si está en `own`.
  Con cualquier otro valor, o si TI ya quitó el permiso, no toca nada. La descripción del rol ("ve su
  propio registro y sus documentos") se actualiza solo si sigue siendo la original, porque quedaría
  falsa en `/admin`. La reversa devuelve los valores de la 004: `employees.view` de `all` a `own`, y
  `documents.view` en `own` si falta. No puede saber si la ausencia era un ajuste de TI, así que sirve para
  deshacer un despliegue, no para conservar ajustes.
- **Razón**: `RolePermission` no guarda fechas y las migraciones no registran auditoría: el valor es la
  única señal que existe en todas las instalaciones. En una instalación nueva, la 0002 carga los
  valores de la 004 y la 0004 los cambia a continuación. Se escribe con valores propios, sin importar
  el catálogo, como la 0002.
- **Límite aceptado**: si TI cambió un permiso y después lo dejó otra vez en `own`, cuenta como valor
  inicial y se cambia (FR-030 habla del valor, no del historial).
- **Alternativas**: buscar `roles.update` en `audit_log`: distingue ese caso, pero ata una migración al
  formato de la auditoría y no ve cambios hechos fuera de la consola. Editar la 0002: no hace nada en
  las instalaciones existentes.

## R2. Baja: empleado y cuenta en la misma transacción

- **Decisión**: `employees.services.deactivate_employee(actor, employee)` dirige la operación, dentro
  de un `transaction.atomic()` y en este orden:
  1. Bloquea las cuentas de quien actúa y del empleado, por id ascendente.
  2. Bloquea y relee al empleado. Si su cuenta ya no es la que se bloqueó, no guarda nada y pide
     intentarlo de nuevo.
  3. Con la cuenta de quien actúa **recién leída y bloqueada**, `require(cuenta, "employees.manage",
     empleado)`, que recalcula sus permisos y niega si ya no está activa o perdió el rol, y las reglas B4 y
     B5 ([R3](#r3-las-reglas-de-fr-020-van-en-el-servicio-no-en-block_rules)).
  4. Si ya estaba dado de baja, termina sin escribir y la vista lo informa.
  5. Marca al empleado, registra `employees.deactivate`, y si la cuenta estaba activa llama a
     `accounts.services.deactivate_account(actor, account)`, que guarda solo `is_active` y registra
     `users.update`.
- **Razón**: es el mismo orden de bloqueos (cuentas por id → empleado) que ya usan `save_employee` y
  `update_user`, así que no aparece un interbloqueo nuevo. Con dos personas de TI que se dan de baja
  mutuamente, la segunda espera, ve su propia cuenta desactivada y se le niega: siempre queda una (FR-020,
  SC-008). No hace falta contar cuántas quedan: quitar a una persona de TI exige a otra de TI, activa y
  bloqueada.
- **Pérdida inmediata del acceso** (FR-019). **Comprobado**: `ModelBackend.get_user` devuelve `None` para
  una cuenta inactiva, así que la siguiente petición llega sin sesión y va a la pantalla de acceso. Se fija
  con un test, porque hoy ninguno lo cubre.
- **Sesiones** (FR-037, decisión del usuario del 2026-12-25; al principio no se borraban): la sesión de una
  cuenta inactiva no entra, pero sigue guardada y revivía si TI activaba la cuenta antes de que venciera (9
  horas). Al cambiar el estado de una cuenta se borran sus filas de `django_session`, en la misma transacción.
  También al activarla: alguien pudo entrar justo mientras se desactivaba. Django guarda de quién es cada sesión
  dentro de sus datos, así que se leen todas las vigentes (medido: 41 ms con 2,000 sesiones).
  Alternativa descartada: un contador por cuenta dentro del hash de sesión, que pide migración.
- **Alcance de la excepción a la 004**: `deactivate_account` solo desactiva y solo la llama la baja. RH no
  obtiene ninguna otra escritura sobre cuentas. `_lock_accounts_as_it_actor` conserva su exigencia de rol
  TI; el bloqueo ordenado se extrae a `lock_accounts(pks)` y lo comparten los dos.
- **Alternativas**: usar `update_user`: exige rol TI y maneja roles y vínculo. Una señal `post_save` en
  `Employee`: esconde un cambio de acceso en un efecto secundario y no conoce a quien actúa.

## R3. Las reglas de FR-020 van en el servicio, no en `BLOCK_RULES`

- **Decisión**: se documentan como B4 (nadie se da de baja a sí mismo) y B5 (a quien tiene el rol TI solo
  lo da de baja otra persona de TI) en `docs/PERMISOS.md` §6.1 y se aplican en `deactivate_employee`, como
  la B2. Una sola función, `deactivation_block(actor, employee)`, devuelve el motivo o `None`: la usan la
  ventana, para explicarlo, y el servicio, para negarlo. Si coinciden, gana B4. El rol TI se reconoce con
  `has_it_role()`, que mira `system_key`.
- **Razón**: `BLOCK_RULES` bloquea un permiso entero sobre un registro. La baja comparte
  `employees.manage` con la edición, así que ahí impediría también editar los datos propios o los de una
  persona de TI, y la spec dice que no. El acceso lo sigue decidiendo `authorize()`: B4 y B5 solo pueden
  negar después, nunca conceder.
- **Al negar**: el servicio lanza `AccessDenied("employees.manage", empleado)`, nunca `PermissionDenied` a
  secas: responde 403 y el intento queda en la auditoría (`docs/PERMISOS.md` §9.5 y §10).
- **Alternativas**: un permiso `employees.deactivate`: cambia el catálogo y la spec lo descarta.

## R4. `save_employee`: permiso, estado y choques de unicidad

- **Decisión**: sigue siendo la única escritura de los datos del empleado, desde la consola y desde la
  intranet, con tres cambios:
  - Llama a `require(…, "employees.manage", employee)` con la cuenta de quien actúa recién leída y
    bloqueada, para no decidir con permisos de antes del bloqueo. TI ya lo tiene: la consola no cambia.
  - La edición deja de escribir `is_active`: guarda `EDITED_FIELDS`, que son los `AUDITED_FIELDS` menos el
    estado. El estado solo lo cambian la baja y la reactivación.
  - Si el guardado choca con un número o un correo registrado un instante antes, el `IntegrityError` se
    traduce, ya fuera de la transacción, con `employee.validate_unique()`: sale el mensaje de siempre bajo
    su campo, no un error 500. En la consola, ese choque simultáneo sigue dando error y no guarda nada, como
    hoy.
- **Razón**: hoy la edición reescribe todos los campos con lo que leyó al empezar. Con la baja ya
  disponible, una edición simultánea volvería a activar al empleado sin que nadie lo pidiera. El tercer
  punto cubre el doble clic en "Registrar Empleado".
- **Límite aceptado**: dos ediciones simultáneas de personas distintas pueden formar un ciclo de jefes,
  igual que hoy en la consola. `manager_chain_ids` tolera ciclos y la siguiente edición lo señala.
- **Alternativas**: un servicio aparte para la intranet: dos caminos de escritura con las mismas reglas.

## R5. Nadie activa la cuenta de un empleado dado de baja (FR-025)

- **Decisión**: en `accounts.services`, con las filas ya bloqueadas:
  - `update_user` rechaza pasar la cuenta de inactiva a activa si el empleado con el que queda vinculada
    está dado de baja, con el mensaje de la spec.
  - `_move_link` solo vincula a empleados activos, en el mismo `UPDATE` que ya comprueba que estén libres.
    Vale también para `create_user`.
  - `linkable_employees` deja de ofrecer empleados dados de baja, salvo el que la cuenta ya tiene.
- **Razón**: la lista del formulario sola no basta; una baja puede ocurrir con el formulario abierto. El
  admin ya muestra los `ValidationError` del servicio como mensaje.
- **Alternativas**: validar solo en `UserChangeForm`: deja ese hueco.

## R6. Fechas: límites y tres listas

- **Decisión**:
  - Los límites de FR-014 van en `Employee.clean()`, así valen en la intranet y en la consola sin migración
    de tablas. Los cálculos (`age_on`, `add_years`) van en `apps/core/dates.py`, con el 1 de marzo para
    quien nació un 29 de febrero. "Hoy" es `timezone.localdate()`.
  - El error de los 18 años va bajo la fecha de ingreso. Se comprueba con `age_on(nacimiento, ingreso)`:
    restar 18 años a un ingreso del 29 de febrero aceptaría a alguien que cumple al día siguiente.
  - `apps/core/widgets.py` agrega `DateListsWidget`, subclase de `SelectDateWidget`, para todas las fechas
    de la intranet: orden día, mes y año fijo en el código, etiquetas "Día", "Mes" y "Año", un nombre accesible en cada lista y el año guardado
    agregado a la lista si no está.
  - Años ofrecidos, del más reciente al más antiguo: nacimiento, de (este año − 17) a (este año − 100);
    ingreso, de (este año + 1) a (este año − 82).
- **Comprobado** con `LANGUAGE_CODE = "es-mx"`:

  | Entrada | Resultado de `SelectDateWidget` |
  |---|---|
  | 5 / 3 / 1990 | 1990-03-05; orden día, mes, año; el mes se lee "Marzo" |
  | 31 / 2 / 1990 | rechazada, con las tres elecciones a la vista |
  | 5 / — / 1990 | rechazada, conserva día y año |
  | 5 / 3 / 1800, fuera de la lista | **aceptada**: la lista no valida; por eso los límites van en el modelo |
  | fecha guardada en 1910 con una lista desde 1926 | el año sale **vacío**: por eso hace falta la subclase |

- **Idioma**: `SelectDateWidget` ordena según el idioma activo de Django; con `en` pone primero el mes
  (**Comprobado**). Hoy el proyecto no usa `LocaleMiddleware`, así que el navegador no lo cambia, pero
  confundir día y mes es crítico: la subclase fija el orden y un test lo prueba con `en` activo.
- **Alternativas**: descartadas en la decisión 32 (campo de fecha del navegador y Flatpickr). Restricciones
  `CHECK` en MySQL: no admiten la fecha de hoy.

## R7. Búsqueda sin acentos ni mayúsculas

- **Decisión**: se separa el texto en palabras y cada una debe aparecer en el nombre, los apellidos, el
  puesto o el correo (`icontains`). Máximo 100 caracteres.
- **Razón**: la intercalación `utf8mb4_0900_ai_ci` ya ignora mayúsculas y acentos en `LIKE`. Por palabras,
  "Ana López" también encuentra a "Ana María López Pérez", que una comparación del texto completo no
  encontraría. Con 2,000 filas no hace falta índice (igual que la 003, R9).
- **Alternativas**: índice `FULLTEXT`: solo encuentra palabras desde su inicio, y la spec pide cualquier
  parte del texto.

## R8. Listado: quién ve qué, orden y filtros

- **Decisión**:
  - `visible_employees(user)` en `selectors.py` es la única puerta de lectura: aplica
    `scope_filter(user, "employees.view", "employee")` y, sin `employees.manage`, solo los activos.
    `directory(user, q, branch, department)` parte de ahí y agrega búsqueda, filtros y `select_related`.
  - Orden explícito `first_name, last_name, pk`. `pk` evita que dos homónimos se repitan o falten entre
    páginas. `Meta.ordering` (apellidos primero) no cambia: es el de la consola.
  - `DirectoryFilterForm(request.GET)` valida los filtros y **descarta** los inválidos. El campo de estado
    no existe para quien no tiene `employees.manage`, así que manipular la dirección no sirve (FR-009).
  - `Paginator.get_page()` ya devuelve la última página si se pide una que no existe.
- **Razón**: con los roles nuevos, `authorize("employees.view", dado_de_baja)` responde que sí a todos: que
  los dados de baja no se vean depende de esa función, y por eso hay una sola. Queda anotado en
  `docs/PERMISOS.md` §7 para las specs que lean empleados.
- **Consultas**: a lo más 10 por petición, sin crecer con las tarjetas; `{% if_can %}` por tarjeta compara
  datos ya cargados.

## R9. HTMX: una vista, un parcial, y el navegador elige

- **Decisión**: el directorio responde la página completa o el parcial `_directorio.html` (contador,
  filtros y lista). Cada control elige qué parte toma. Buscar, filtrar o paginar:
  `hx-target="#employee-list"`, `hx-select="#employee-list"`, `hx-swap="outerHTML"` y
  `hx-select-oob="#directory-count"`. "Limpiar filtros": lo mismo con `#directory`, que lo contiene todo.
  **Comprobado**: la caja de búsqueda no pierde el foco al escribir. La búsqueda espera 300 ms y cancela
  la petición anterior (`hx-sync`), para que una respuesta lenta no pise a la última.
- **Cambio de página**: los enlaces de página usan `hx-swap="outerHTML show:#employee-list:top"`, que lleva la
  vista al inicio de la lista (decisión del usuario, 2026-12-25). Con `show:top` a secas, htmx va al primer
  elemento que cambia, que es el contador. Buscar, filtrar y "Mostrar" no mueven la pantalla.
- **Dirección e historial**: `hx-push-url` guarda el estado en la dirección. En la configuración de htmx,
  `historyCacheSize: 0` y `refreshOnHistoryMiss: true`: al volver atrás se pide la página otra vez.
  Con el valor por defecto, htmx guarda copias de las páginas en el `sessionStorage` del navegador, con
  datos personales, y mostraría listas viejas. **Comprobado**: así configurado, atrás recarga con la
  búsqueda y la página correctas, y en `sessionStorage` solo queda la última ruta.
- **Caché**: las vistas llevan `@never_cache`. La misma dirección tiene dos respuestas según `HX-Request`, y
  sin esto el navegador podría mostrar el parcial suelto al volver atrás.
- **Después de guardar**: la respuesta dispara `employees-changed` y la lista se vuelve a pedir con su
  propia dirección, que ya lleva búsqueda, filtros y página.
- **Alternativas**: `django-htmx`: dependencia que `ARQUITECTURA.md` §9.1 descarta. Un parcial por cada
  control: más vistas para el mismo HTML.

## R10. Ventanas: modal de Bootstrap y un script corto

- **Decisión**: `base.html` carga `htmx.min.js` y `bootstrap.bundle.min.js`, que ya están en el
  repositorio, y una ventana vacía. El botón pide el formulario con `hx-get`; al llegar, la ventana se
  abre. Un bloque de unas 25 líneas en `static/js/app.js` hace lo que ni htmx ni Bootstrap hacen solos:
  abrir al recibir contenido, cerrar con el evento `modal-close`, vaciar al cerrar, y poner y devolver el
  foco. El menú ⋮ usa el desplegable de Bootstrap, sin código propio.
- **Fondo**: `data-bs-backdrop="static"`. Un clic fuera no cierra ni pierde lo escrito; Escape, la X y
  "Cancelar" sí, como pide la spec.
- **Al guardar bien**: 200 con `HX-Reswap: none`, el mensaje como fragmento `hx-swap-oob` y
  `HX-Trigger-After-Swap: employees-changed, modal-close`, **en ese orden y con esa cabecera**.
  **Comprobado**: con `HX-Trigger: modal-close, employees-changed`, cerrar vacía la ventana antes de tiempo;
  el formulario ya no está en la página, la lista no se entera, el mensaje no sale y la ventana se vuelve a
  abrir vacía. El script abre la ventana solo si llegó contenido.
  Bootstrap ignora `hide()` mientras la ventana se abre: si `modal-close` llega en ese momento, el script cierra
  al terminar (T533). Y solo cierra si el formulario que guardó sigue en la ventana.
- **Con errores**: 200 con el mismo parcial del formulario.
- **Doble clic**: `hx-disabled-elt` desactiva el botón mientras se guarda; el servidor lo resuelve de todos
  modos (R2, R4).
- **Los parciales de las ventanas no tienen página propia**: pedidos sin `HX-Request`, redirigen al
  directorio. Es un matiz a `ARQUITECTURA.md` §9.1, que se anota ahí.
- **JavaScript propio** (constitución, art. III): lo justifican FR-011, FR-016 y FR-018, que piden ventanas
  que se cierran solas al guardar sin recargar la página.
- **Alternativas**: Alpine.js: una dependencia nueva para sustituir 25 líneas. Una ventana hecha solo con
  htmx y CSS: pierde Escape y el control del foco. `<dialog>`: también necesita un script para abrirse.

## R11. Sesión vencida y errores durante una petición HTMX

- **Sesión vencida**: hoy el `302` a la pantalla de acceso lo sigue el navegador por dentro, y el acceso
  aparecería **dentro** de la lista o la ventana. `apps/core/middleware.py` agrega una subclase de
  `LoginRequiredMiddleware` que, si la petición trae `HX-Request`, responde **204** (nunca 302) con
  `HX-Redirect` al acceso y `next` = la ruta de `HX-Current-URL` (la pantalla, no el parcial). `LoginView`
  ya valida `next`. **Comprobado**: con 302 el acceso sale dentro de la lista; con 204 se abre completo.
- **403, 404 y 500**: htmx no muestra nada por defecto. Se configura `responseHandling`, que reemplaza la
  lista completa de htmx: `204` sin intercambio, `[23]..` con `swap: true`, y `[45]..` con `swap: true`,
  `error: true`, `select: ".error-card"`, `swapOverride: "afterbegin"` e `ignoreTitle: true`. Toma la
  tarjeta de las páginas de error que ya existen y la pone arriba de lo que la persona estaba usando, sin
  borrar lo escrito. **Comprobado** con 403 y 500 en la
  ventana y con 403 en la lista, aunque el control tenga su propio `hx-select`; las tres páginas de error ya
  tienen `.error-card`.
- **Razón**: el servidor no cambia: el test de la 004 que exige la misma 403 con y sin HTMX sigue valiendo.
- **Alternativas**: que los `handler403/404/500` devuelvan un parcial: rompe ese test y duplica textos.

## R12. Formulario

- **Decisión**: `EmployeeForm`, para alta y edición, comparte base con `EmployeeAdminForm` (campos y
  sucursales asignables). Agrega: departamento y sucursal obligatorios, `DateListsWidget` y jefe directo
  limitado a activos más el actual, sin el propio empleado. El jefe se lee "Ana López (E-0001)", y si está
  dado de baja, "Ana López (E-0001) · Dado de baja". Título, descripción y botón los pone la vista.
- **Jefe directo como lista desplegable**: con 2,000 empleados son unos 150 KB por ventana, aceptable en la
  red local y sin código nuevo; se elige tecleando el nombre. Se mide en el quickstart.
- **Alternativas**: un buscador de jefes con HTMX: más vistas y más estados por un campo opcional. Se
  retoma si la medición pasa de 1 segundo.

## R13. Códigos de auditoría

- **Decisión**: `employees.deactivate` y `employees.reactivate`, con `{"changes": {"is_active": …}}`. La
  cuenta usa el `users.update` de la 004 con el mismo formato. Alta y edición siguen con
  `employees.create` y `employees.update`.
- **Razón**: una baja se encuentra por su acción, sin revisar el contenido de cada edición. No hay lista de
  acciones en el código: se documentan en `docs/PERMISOS.md` §10.

## R14. Pruebas y documentos que cambian

Estos tests cambian porque cambia la regla, no por un error:

| Test | Cambio |
|---|---|
| `authz/tests/test_initial_roles.py` | matriz: Empleado solo con `employees.view: all` |
| `authz/tests/test_decision_table.py` | filas 21 y 23 pasan a ALLOW con el rol inicial; las filas nuevas 27 a 30 conservan la cobertura de los alcances propio y departamento |
| `authz/tests/test_selectors.py`, `test_admin.py`, `test_sync_permissions.py`, equivalencia de `scope_filter` | valores del rol base; la equivalencia sigue recorriendo los tres alcances |
| `core/tests/test_layout_auth.py`, `test_views.py` | el menú ya no tiene solo "Home" |
| `accounts/tests/test_concurrency.py` | una persona sin `employees.manage` ya no puede llamar a `save_employee` |
| `employees/tests/test_services.py` | "la edición guarda todos los campos menos el vínculo" pasa a "menos el vínculo y el estado" |
| `tests/test_auth_settings.py` | espera la subclase propia en el lugar de `LoginRequiredMiddleware`, en la misma posición |

Un fixture que devuelve el rol base a los valores de la 004 mantiene al 100 % las ramas de `authorize()`
que los roles iniciales ya no recorren.

## R15. Datos de prueba, íconos y sombras

- **`seed_dev`**: agrega 36 empleados activos sin cuenta ni jefe directo (E-0101 a E-0136) y uno dado de baja (E-0137), de
  una lista fija y con la misma regla de no duplicar. Con los 4 actuales son 40 activos: cuatro páginas de
  12. Incluye nombres largos, acentos, un nacimiento un 29 de febrero, uno sin departamento y uno sin
  sucursal, para ver esos casos en pantalla.
- **Íconos**: Material Symbols, que ya está en el repositorio. Que cada símbolo exista en la fuente se
  comprueba en pantalla.
- **Sombras**: los bocetos las usan y no hay token. Si `ui-verifier` las mide en la tarjeta o la ventana, se
  agregan a `static/css/tokens.css` y `design/tokens.md`; nunca como valor fijo en `app.css`.
