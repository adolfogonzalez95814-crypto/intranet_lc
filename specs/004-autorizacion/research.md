# Research: Autorización (004)

Decisiones técnicas de la 004. Formato: decisión, razón, alternativas descartadas. Lo marcado
**[probado]** se ejecutó con Django 5.2 en un proyecto desechable (SQLite); **[fuente]** se comprobó
en el código instalado de Django.

## R1. Cómo reconoce el código los roles de sistema

- **Decisión**: `Role.system_key`, texto único y nulo, no editable: `"base"` (Empleado), `"it"` (TI)
  o `NULL`. `is_system` pasa a ser una propiedad. Solo lo consultan la administración de roles
  (`services.py`, `admin.py`, `sync_permissions`, migraciones) y la etiqueta de la barra lateral.
  `authorize()` y `scope_filter()` no lo leen nunca.
- **Razón**: hay que saber cuál es el rol base y cuál abre la consola, y `docs/PERMISOS.md` §13
  prohíbe comparar nombres de rol. La clave es estable aunque cambie el nombre visible.
- **Alternativas**: buscar por `name="TI"` (lo prohíbe §13); dos booleanos `is_base` y
  `grants_console` (permiten combinaciones sin sentido y no garantizan que haya uno solo).

## R2. El rol TI como llave de la consola

- **Decisión**: `is_staff` e `is_superuser` se conservan como marcas **derivadas**. Las escribe solo
  `authz.services.set_user_roles(user, roles)`, en la misma transacción que las filas de `UserRole`.
  Los servicios que necesitan saber si alguien es de TI preguntan por el rol, no por las marcas.
- **Razón**: el admin de Django ya decide con esas marcas en cada petición, así que quitar el rol
  corta el acceso en el siguiente clic sin código extra. Un solo punto de escritura evita que rol y
  marcas se separen.
- **Alternativas**: `AdminSite.has_permission` propio más `has_perm` en el backend (dos piezas nuevas
  de seguridad para el mismo resultado); señales sobre `UserRole` (efecto oculto).

## R3. Asignar roles en la edición del usuario

- **Decisión**: un campo "Roles" con casillas en `UserChangeForm`, del mismo tipo que el campo
  "Empleado" de la 003, y no un inline de `UserRole`. Ofrece todos los roles menos Empleado, que el
  servicio agrega siempre; un texto de ayuda lo explica. `save_model` llama a
  `accounts.services.update_user(actor, user, employee, roles)`.
- **B2 y FR-034**: al editar la propia cuenta, `roles` e `is_active` van con `disabled=True`. Django
  ignora lo que se envíe en un campo deshabilitado. **[probado]**: un envío manipulado responde bien
  y no cambia ni los roles ni el estado. Además `update_user` lo rechaza por su cuenta con
  `PermissionDenied`, para que la regla no dependa del formulario.
- **Razón**: usuario, empleado, estado y roles se guardan en una sola llamada, con un solo evento de
  auditoría. Asignar un rol es marcar una casilla (SC-008).
- **Consecuencia en la spec**: con casillas no se puede asignar dos veces el mismo rol. El escenario
  2 de la historia 4 pasa de "la consola lo rechaza" a "queda asignado una sola vez".
- **Alternativas**: inline de `UserRole`, como decían los documentos (dos guardados y dos eventos por
  edición, y hay que ocultar la fila de Empleado a mano).

## R4. Permisos efectivos por petición

- **Decisión**: `authz.loader.load_access(user)` hace dos consultas y deja en el usuario `perms`,
  `role_label`, `employee_id` y `department_id`. La primera parte de los roles y trae de una vez
  nombres, permisos y alcances; la segunda, el empleado. `PermissionsMiddleware` la llama en
  `process_view`, justo después de `LoginRequiredMiddleware`, y se salta las vistas públicas.
- **Si nadie la llamó** (un servicio con un usuario leído de la BD), `authorize()` y `scope_filter()`
  la llaman una vez. Así no se niega por error ni falla.
- **Razón**: con `process_view`, `/salud/` y el acceso siguen sin consultar permisos, y una visita sin
  sesión no llega: el middleware anterior ya la redirigió **[fuente]**. Las direcciones inexistentes
  tampoco, y su página 404 no usa la barra lateral.
- **Alternativas**: calcular en `__call__`, como el ejemplo de `docs/PERMISOS.md` §9.3 (consulta
  también en vistas públicas); caché (prohibida por §9.7).

## R5. Reglas que valen igual en la decisión y en los listados

- **Decisión**: cada regla de dominio es un objeto con dos caras: `matches(user, resource)` para
  `authorize()` y `query(user)` (un `Q`) para `scope_filter()`. `GRANT_RULES` tiene C4 y
  `BLOCK_RULES` queda vacía. Los recursos se declaran en `resources.py` con su modelo, su campo dueño
  y su campo departamento, y ambas funciones leen de ahí.
- **Razón**: la equivalencia (FR-011) se rompe si alguien agrega una regla en un solo lado. Con un
  objeto que exige las dos, eso no puede pasar.
- El paso de bloqueo se prueba con una regla de ejemplo puesta por el test (fila 26).
- **Alternativas**: dos listas paralelas de funciones (se desincronizan); un listado que aplica
  `authorize()` fila por fila (prohibido por §13).

## R6. Auditoría de las escrituras denegadas

- **Decisión**: `require(user, perm, resource=None)` llama a `authorize()` y, si niega, lanza
  `AccessDenied` (subclase de `PermissionDenied` con el permiso y el registro). La usan
  `@require_perm` y los servicios. `PermissionsMiddleware.process_exception` registra el `DENY` si el
  método no es GET, HEAD, OPTIONS ni TRACE, y deja que responda la 403 de siempre.
- **Razón**: la excepción ya salió del `transaction.atomic()` del servicio, así que la operación se
  deshizo y el registro se guarda aparte; el proyecto no usa `ATOMIC_REQUESTS` **[fuente]**. Hay un
  solo punto de registro, por tanto un evento por intento (SC-006). `/admin` no lanza
  `AccessDenied`, así que queda fuera sin excepciones escritas (FR-029).
- Si no se puede escribir la auditoría, se anota el error técnico y se responde 403 igual.
- **Regla para las specs siguientes**: en la intranet se niega con `require()` o `@require_perm`,
  nunca con `PermissionDenied` a secas.
- **Alternativas**: registrar dentro del servicio (se pierde con el rollback); registrar en el
  decorador y en cada servicio (duplicados y olvidos).

## R7. Migración de datos

- **Decisión**: dos `RunPython` después de crear las tablas.
  1. `0002_initial_roles`: permisos, roles y matriz de FR-003 escritos como literales. No importa el
     catálogo del código, que cambiará con el tiempo.
  2. `0003_assign_roles`: rol base a todas las cuentas (`bulk_create`), rol TI a las que cumplen las
     tres marcas y, a las demás con `is_staff` o `is_superuser`, se las quita e imprime
     `Sin acceso a la consola: ana, luis`. Si ninguna cuenta cumple y existe alguna, avisa de que hay
     que usar `createsuperuser`.
- **Reversa**: borra las asignaciones. Las marcas retiradas no se restauran, porque no se guardan en
  ningún sitio; para eso está el respaldo previo. La reversa es obligatoria: los tests de migración de
  `accounts` la recorren (R13).
- **Razón**: una migración corre una sola vez, que es justo "los roles iniciales se cargan una sola
  vez" (FR-004). Entre `migrate` y `sync_permissions` nadie se queda sin permisos.
- **Alternativas**: cargar los roles en `sync_permissions` (tendría que adivinar si es la primera
  vez, y volvería a crear un rol que TI borró).

## R8. Editar los permisos de un rol

- **Decisión**: `RoleAdmin` con inline de `RolePermission`. `save_model` no guarda; `save_related`
  llama a `formset.save(commit=False)`, reúne `{permiso: alcance}` y lo entrega a
  `authz.services.save_role(actor, role, permissions)`, que guarda el rol, sus permisos y un solo
  evento de auditoría.
- **[probado]**: alta, cambio de alcance y retiro de un permiso guardan bien, y el historial de la
  consola describe cada cambio. Un alcance no válido y un permiso repetido se rechazan junto al
  campo, sin guardar nada. El rol TI se ve, y guardarlo o borrarlo responde 403.
- **Borrar**: `has_delete_permission` es falso sin objeto (desaparece la acción en lote) y para los
  roles de sistema. Un rol en uso lo frena el `PROTECT` con la página nativa de Django, como los
  departamentos en la 003 **[probado]**.
- **Alternativas**: guardar desde el inline (salta los servicios y reparte la auditoría en varios
  eventos).

## R9. Dos personas de TI que se quitan el rol a la vez

- **Decisión**: `update_user` empieza con `select_for_update()` sobre las filas de quien actúa y de
  la cuenta editada, **ordenadas por id**, y después comprueba con lectura bloqueante que quien actúa
  sigue activo y con el rol TI. Si no, `PermissionDenied`.
- **Razón**: ambas transacciones piden las mismas dos filas en el mismo orden, así que una espera a
  la otra sin interbloqueo. La segunda ve el cambio ya confirmado y se rechaza. Siempre queda alguien
  de TI (SC-005). MySQL usa READ COMMITTED por defecto en Django **[fuente]**, y la lectura bloqueante
  lo garantiza aunque eso cambie.
- **Prueba**: SQLite no sirve para esto; se prueba en MySQL con dos conexiones, y el rechazo por
  separado con un actor que ya perdió el rol.
- **Alternativas**: contar cuántas personas de TI quedan (no evita la carrera sin un bloqueo igual).

## R10. Ninguna escritura sin permiso

- **Decisión**: `@require_perm("código")` marca la vista con `required_permission` y falla al
  importar si el código no está en el catálogo. Un test recorre todas las rutas fuera de `/admin` y
  exige que cada una (a) tenga esa marca, (b) responda 405 a un POST o (c) esté en la lista de tres
  excepciones: entrar, salir y cambiar la contraseña.
- `home` y `health` pasan a `@require_safe`: hoy aceptan POST sin motivo.
- Las vistas de clase usan `method_decorator(..., name="dispatch")`; Django copia la marca
  **[fuente]**.
- **Alternativas**: buscar decoradores en el texto del código (frágil).

## R11. Barra lateral

- **Decisión**: el menú sigue escrito en `_sidebar.html`. En la 004 contiene solo "Home". Cada spec
  agrega la entrada de su módulo dentro de `{% if_can "permiso" %}`. "Home" lleva `aria-current` solo
  si la ruta actual es `core:home`. El rol es `{{ request.user.role_label }}`.
- `{% if_can "permiso" [registro] %}…{% else %}…{% endif_can %}` llama a `authorize()`.
- **Razón**: un registro de módulos en Python sería una capa para una lista de un elemento (art.
  III).
- El caso "módulo con permiso" se prueba con una vista de prueba que muestra una entrada protegida.

## R12. Comandos y cuentas creadas fuera de la consola

- **Decisión**: `UserManager.create_superuser` asigna los roles base y TI con `set_user_roles`, en
  una transacción. El comando `createsuperuser` pasa por ese método, también con `--noinput`
  **[fuente]**. `create_user` del manager no asigna roles: solo lo usan los tests y `seed_dev`.
- `sync_permissions` llama a `authz.services.sync_catalog()` e imprime cuántos permisos hay y cuáles
  se retiraron.
- `seed_dev` agrega `rh` (E-0003) y `jefe` (E-0004), los dos en Recursos Humanos como `empleado`, y a
  cada cuenta los roles que le falten, sin quitar ninguno.

## R13. Efecto en los tests existentes

- **Suben solos**: los que usan `create_superuser` (13 usos en 12 archivos) reciben el rol TI por
  R12.
- **Cambian**: `core/tests/test_views.py` y `test_layout_auth.py` (rol y módulos fijos);
  `accounts/tests/test_reset_password.py` (usa `user_permissions`; pasa a probar que una cuenta sin
  rol TI no entra a la consola); `test_admin.py` (casillas de personal y superusuario, borrar);
  `test_commands.py` (`createsuperuser` y `seed_dev` con roles); `test_services.py` (`update_user`
  con roles y el actor con rol TI); `tests/test_routes_private.py` solo si asume que `/` acepta POST.
- **Migraciones**: `accounts/tests/test_migrations.py` es hoy el único con `transaction=True`. Al
  retroceder `accounts` se deshace también `authz`, así que sus dos `RunPython` **deben** tener
  reversa; si no, esos tests fallan. Su cierre vuelve a las migraciones más recientes de todas las
  apps.
- **Tests con `transaction=True`**: al terminar, Django vacía la BD y con ella los roles de `0002`.
  pytest-django los ejecuta al final, así que no afectan a los normales, pero entre ellos no se puede
  contar con los roles: los de concurrencia (R9) y los de migración de `authz` crean los suyos con una
  fixture.
