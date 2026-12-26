# Research: Usuarios en sistema (006)

Decisiones técnicas del plan. Lo heredado de la 005 no se repite: búsqueda sin acentos (R7), una vista con
un parcial (R9), ventanas (R10) y sesión vencida (R11) están en
[`specs/005-empleados/research.md`](../005-empleados/research.md).

## R1. El permiso nuevo llega con una migración

- **Decisión**: `users.manage` entra en `apps/authz/permissions.py` con alcance `ALL`, y la migración de
  datos `authz/0005_users_manage` crea el permiso y se lo da al rol con `system_key="it"`. Es idempotente:
  si `sync_permissions` ya lo hizo, no duplica. La reversa borra el permiso y sus asignaciones.
- **Razón**: FR-028 debe cumplirse con solo aplicar la spec. `sync_permissions` es un paso manual del
  despliegue (`docs/ARQUITECTURA.md` §10): si se olvida, TI no vería las opciones. Además,
  `test_permissions_match_the_catalog` exige que `migrate` deje la BD igual al catálogo.
- **Descartado**: confiar solo en `sync_permissions`; editar `0002_initial_roles`, que ya se aplicó.
- **Documentos**: `docs/PERMISOS.md` §2 dice que la tabla la llenan solo la migración de la 004 y
  `sync_permissions`; se agrega esta.

## R2. B6: una regla de bloqueo que no necesita un registro

- **Hecho comprobado**: `Rule.applies` exige `isinstance(record, model)`. Con `resource=None`, que es como
  preguntan `@require_perm` y `{% if_can %}`, ninguna regla actúa. Hoy, dar `users.manage` a RH en `/admin`
  abriría la pantalla.
- **Decisión**:
  - `Rule.resource_type` admite `None`: la regla vale para cualquier registro y también sin ninguno.
    `applies` compara el permiso y, si el tipo es `None`, llama a `matches(user, record)` directamente.
  - `scope_filter` aplica las reglas cuyo tipo es `None` a cualquier `resource_type`. Sin esto, el listado y
    la decisión podrían contestar distinto.
  - `BLOCK_RULES = [ONLY_IT_MANAGES_ACCOUNTS]`: `matches` devuelve `not user.is_it`; `query`, todo o nada.
  - `load_access` deja `user.is_it`, calculado con los roles que ya lee (`system_key == Role.IT`): cero
    consultas nuevas.
- **Razón**: una sola puerta. Con la regla ahí, la vista, el servicio, la plantilla y el listado niegan sin
  código propio. Preguntar por el rol solo se permite dentro de una regla de §6, y por su clave, como en B5.
- **Descartado**: comprobar el rol en cada vista o servicio (se olvida en la siguiente pantalla); impedir en
  `/admin` que se asigne el permiso a otro rol (no cubre una fila escrita por otra vía).
- **Seguridad en el guardado**: `user.is_it` es una foto del inicio de la petición. Los servicios vuelven a
  leer el rol con la fila bloqueada (`_lock_accounts_as_it_actor`), como hoy.

## R3. Recurso `user` para el listado

- **Decisión**: `RESOURCES["user"] = Resource(User, "pk", None)`. `department_field` admite `None`: ni
  `describe()` ni `scope_filter()` comparan departamento en ese recurso. `users.view` solo tiene alcance
  `ALL`, así que en la práctica el filtro es todo o nada.
- **Razón**: el art. IV exige `scope_filter()` en todo listado. Con `None`, un alcance menor escrito a mano
  en la BD niega de más en lugar de romper la página.
- **Descartado**: `employee__department_id` como campo de departamento: `describe()` lee atributos, no
  recorridos de consulta, y nadie lo necesita.

## R4. Servicios: la intranet envuelve a los de la consola

- **Decisión**: `create_user`, `update_user` y `reset_password` siguen siendo la única escritura. La consola
  solo cambia en un punto (FR-033): `update_user` guarda hoy `first_name` y `last_name` sin registrarlos, y pasa
  a incluirlos en `changes` cuando cambian (FR-029). El alta sigue igual: el registro de la primera edición ya
  trae el nombre anterior. La intranet usa cuatro funciones nuevas en `apps/accounts/services.py`:

  | Función | Hace, en una sola transacción | Devuelve |
  |---|---|---|
  | `create_account(actor, data, roles)` | `create_user(…, roles=roles)` | la contraseña |
  | `update_account(actor, account, data, roles, seen_state)` | `update_user(…)` y, si la cuenta dejó de ser de su empleado, `reset_password` | la contraseña nueva o `None` |
  | `reset_account_password(actor, account)` | `reset_password` | la contraseña |
  | `set_account_active(actor, account, active)` | `update_user` solo con el estado cambiado | `False` si ya estaba así |

  - Todas empiezan con `require(actor, "users.manage")`, que ya aplica B6.
  - `create_user` gana `roles=()` y lo pasa a `set_user_roles`: un solo `users.create` con todos los roles. La
    consola lo sigue llamando sin él.
  - Al editar, los valores se escriben sobre la cuenta **leída con bloqueo**, no sobre la que cargó el
    formulario. `update_user` guarda también `last_login`: con la copia vieja, un acceso ocurrido entre medias
    se borraría, y ahora ese dato se ve en la tarjeta.
  - "Dejó de ser de su empleado" se decide con el vínculo leído dentro de la transacción (FR-037). Se guarda
    todo o nada; quedan `users.update` y `users.reset_password`.
  - `seen_state` de la intranet resume usuario, empleado, nombre propio, roles y estado, y `update_account` lo
    compara con la cuenta ya bloqueada (FR-020). El de la consola (`access_state`) solo lleva roles y estado y no
    cambia. Sin esto, guardar una ventana vieja devolvería la cuenta al empleado anterior y, por FR-037, dejaría
    sin acceso al nuevo.
- **B2, B7 y el empleado propio**: las comprueban estas funciones con `actor.pk == account.pk`, después de
  `require()`, porque `users.manage` también sirve para editar la cuenta propia.
- **Negaciones auditadas**: el middleware solo registra `AccessDenied`, y los servicios de cuentas lanzan
  `PermissionDenied` (rol TI perdido a media operación, roles propios). Las cuatro funciones lo convierten en
  `AccessDenied("users.manage", account)`. Así se cumple FR-030 sin que la consola empiece a registrar cosas
  que hoy no registra.
- **Choque de nombre de usuario** (otro TI lo tomó después de validar): el `IntegrityError` se convierte en el
  error del campo, como en `save_employee` (005, R4).
- **Descartado**: poner FR-037 dentro de `update_user` (cambiaría la consola); llamar a `update_user` y a
  `reset_password` desde la vista (dos transacciones: si falla la segunda, la persona anterior conserva el
  acceso).

## R5. La contraseña solo existe en una respuesta

- **Decisión**: el POST que la genera responde `_contrasena.html` con la clave dentro de la ventana. No pasa
  por `messages` (que la guardaría en la sesión), ni por la dirección, ni por un registro. Las vistas llevan
  `@never_cache` y `@sensitive_variables("password")`; `historyCacheSize` ya es 0 y la ventana se vacía al
  cerrarse.
- **Sesiones**: cambiar el hash invalida las sesiones de la cuenta (Django compara el hash en cada petición).
  No hace falta recorrerlas; desactivar sí las borra, como en la 005.
- **Doble envío**: `hx-sync="this:drop"` y `hx-disabled-elt`, como en la 005. Es necesario aquí: un segundo
  envío del alta mostraría "ya existe" en lugar de la contraseña, y uno del restablecimiento dejaría a la
  vista una clave muerta.
- **Límite conocido**: si dos personas de TI restablecen la misma cuenta a la vez, vale la última. Las dos
  acciones quedan en la auditoría. No se agrega un control para eso.

## R6. Una ventana que solo se cierra con "Listo"

- **Decisión**: `_contrasena.html` lleva `data-keep-open`. En `app.js`, el evento `hide.bs.modal` se cancela
  si ese atributo está dentro de la ventana; "Listo" lo quita y cierra. Son unas 8 líneas y sirven para
  cualquier ventana futura. Sin X y sin `data-bs-dismiss`.
- **Razón**: el clic fuera ya no cierra ninguna ventana (`data-bs-backdrop="static"` en `base.html`); falta
  Escape. La ventana es una sola para toda la intranet y Bootstrap lee `keyboard` al crearla: no se puede
  cambiar por contenido sin tocar sus datos internos.
- **La lista se actualiza por detrás**: la respuesta lanza `users-changed`, no `modal-close`.
- **Se cerró la ventana con el alta en camino**: al llegar la respuesta, la ventana se vuelve a abrir con la
  contraseña (así funciona ya `app.js`). Se prueba en el navegador.

## R7. "Nombre" y "Apellidos" solo con "Sin empleado", sin JavaScript

- **Decisión**: CSS con `:has()`: los dos campos se ocultan mientras la opción elegida en "Empleado" no sea
  `ninguno`. El servidor ignora esos valores si hay empleado (FR-016), así que la regla no depende del
  navegador.
- **Navegadores**: Chrome y Edge 105, Safari 15.4, Firefox 121. En uno anterior los campos se ven siempre: no
  estorban.
- **Descartado**: pedir el formulario al servidor en cada cambio (una petición y perder el foco); JavaScript
  propio.
- **Campo "Empleado"**: la primera opción es "Seleccione un empleado…", sin valor, y se rechaza; "Sin
  empleado" vale `ninguno`. Así nadie crea una cuenta sin vincular por olvido (FR-015).

## R8. Cuenta propia: se ve, no se envía

- **Decisión**: las casillas de roles y, si ya tiene, el empleado se dibujan deshabilitados, y el navegador no
  los envía. Si llegan en la petición y difieren de los guardados, van al servicio, que lanza `AccessDenied`:
  403, sin cambios y con registro (FR-018, FR-037).
- **Descartado**: `disabled=True` de Django, que descarta en silencio lo enviado: no quedaría registro.

## R9. Lectura de la lista

- **Decisión**: `accounts.selectors.account_directory(user, …)`:
  - parte de `scope_filter(user, "users.view", "user")`;
  - `select_related` de empleado, departamento y sucursal; los roles, en una sola consulta aparte;
  - búsqueda por palabras: cada una debe aparecer en el usuario, en el nombre, los apellidos o el correo del
    empleado o, si no tiene empleado, en el nombre de la cuenta;
  - filtro de rol con `Exists`; con el rol base, solo las cuentas que no tienen otro;
  - orden por `username`, que ya tiene índice único.
- **Etiqueta de roles**: la función de `loader.py` (`_role_label`) pasa a ser pública y la usan la barra
  lateral y la tarjeta: la regla de la 004 queda escrita una vez.
- **Índices**: ninguno nuevo. Con 2,000 cuentas basta el de `username`; se mide al cierre (SC-008).

## R10. El nombre de la persona

- **Decisión**: `load_access` ya consulta al empleado en cada petición; se le piden además nombre y apellidos.
  `User.display_name` devuelve el nombre del empleado; sin empleado, el de la cuenta; sin nombre, el usuario.
  La barra lateral y las tarjetas lo usan. Siguen siendo dos consultas.
- **Prueba que cambia**: `test_sidebar_shows_the_username_not_the_employee_email` espera el usuario; ahora debe
  esperar "Ana López". Es el cambio que pide FR-032.
- **Descartado**: copiar el nombre del empleado a la cuenta al guardar: habría que repetirlo en cada edición de
  RH y volvería a haber dos verdades.

## R11. Qué se comparte con la pantalla de empleados

- **Decisión**: se mueve a sitios comunes solo lo que las dos usan igual, en un commit sin cambio visible:

  | De | A |
  |---|---|
  | `employees/_paginacion.html`, `_campo.html`, `_encabezado.html` | `templates/partials/` |
  | tamaños de página y `ListedChoiceField` de `employees/forms.py` | `apps/core/listing.py` |
  | `_saved` de `employees/views.py` | `apps/core/windows.py`, con el evento como parámetro |

  La barra de pestañas es un parcial nuevo, `templates/partials/_pestanas.html`. Tarjeta, filtros, lista y
  formularios son propios de `apps/accounts`; usan las clases CSS que ya existen, sin renombrarlas.
- **Descartado**: una tarjeta o una lista genéricas con parámetros: tendrían más condiciones que contenido.

## R12. Rutas, menú y consola

- **Decisión**: `/usuarios/`, espacio de nombres `users`, en `apps/accounts/urls_users.py`; `/cuenta/` sigue
  siendo de la propia persona. El menú marca "Empleados/Usuarios" con los dos espacios de nombres.
- El contador de la otra pestaña cuesta una consulta y solo se calcula si la persona puede verla. Las vistas
  importan selectores de la otra app; los servicios no: sin ciclos.
- `admin.site.site_url` apunta a `users:directory` (FR-034).

## R13. Pruebas que cambian

| Prueba | Cambio |
|---|---|
| `authz/tests/test_permissions.py`, `test_initial_roles.py`, `test_sync_permissions.py`, `test_admin.py` | siete permisos; TI con `users.manage` |
| `authz/tests/test_scope_filter.py` | la equivalencia se repite con el recurso `user` y con la regla sin tipo |
| `authz/tests/test_decision_table.py` | filas 31 a 36 de `docs/PERMISOS.md` §12 |
| `accounts/tests/test_services.py`, `test_admin.py` | cambiar solo el nombre deja un registro (R4) |
| `core/tests/test_layout_auth.py` | nombre del empleado en la barra lateral (R10) |
| `core/tests/test_views.py`, `employees/tests/test_directory.py` | pestañas; sin `users.view`, igual que en la 005 |

## R14. Datos de prueba e íconos

- **Decisión**: `seed_dev` crea cuentas para 20 de los empleados de prueba que ya existen, una técnica sin
  empleado y dos desactivadas (una, la del empleado dado de baja). Con las cuatro actuales son 25 activas: dos
  páginas llenas y una más. Algunas con último acceso y una con los roles Jefe y RH.
- **Íconos**: `schedule`, `lock_reset`, `manage_accounts` y `admin_panel_settings` no se han usado todavía.
  Falta confirmar que la fuente local los trae.

## Comprobado en el navegador

Probado con ego-browser (Chrome 158, htmx 2.0.8, Bootstrap 5.3.8) en una página temporal fuera del
repositorio, con los CSS, JS y fuentes reales y un servidor local que imita las respuestas.

- **`:has()` (R7), confirmado**: eligiendo con las flechas del teclado y con `selectOption`, el bloque tiene
  `display: none` con "" y con "12", y `display: block` con `ninguno`.
- **Ventana que no se cierra (R6), confirmado**: con `app.js` real y el manejador de `hide.bs.modal` en la
  página, `data-keep-open` resiste Escape y el clic en el fondo (que hoy ya no cierra, por
  `data-bs-backdrop="static"`); "Listo" cierra y el foco vuelve al botón que abrió. Una ventana sin el
  atributo se sigue cerrando con Escape y devuelve el foco.
- **Alta en camino (R6), confirmado con una salvedad**: si se cierra con Escape antes de la respuesta, la
  ventana se vuelve a abrir con la contraseña y ya no se cierra con Escape. Pero al pulsar "Listo" en esa
  ventana reabierta el foco queda en `body`, no en el botón: `app.js` olvida quién abrió al cerrar.
- **Íconos (R14), confirmado**: `schedule`, `lock_reset`, `manage_accounts`, `admin_panel_settings`,
  `person_off`, `person_check`, `person_add` y `key` miden 20 px de ancho con letra de 20 px (un solo
  dibujo); un nombre inexistente mide 300 px.
