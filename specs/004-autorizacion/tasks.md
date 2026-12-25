---

description: "Tareas de la spec 004: catálogo de permisos, roles, authorize() y rol TI como llave de la consola"
---

# Tasks: Autorización (roles y permisos)

**Input**: `specs/004-autorizacion/` (spec.md, plan.md, research.md, data-model.md, quickstart.md)

**Prerequisites**: plan.md (tabla de rutas en lugar de `contracts/`), spec.md, research.md, data-model.md

**Tests**: OBLIGATORIOS (constitución art. II). Cada tarea de código empieza con sus tests en rojo (por
la interfaz pública: cliente de pruebas, consola, comandos, `authorize()`, servicios), luego la
implementación, la suite completa en verde y **un commit por tarea** (`feat(authz): T401 …`). Ninguna
tarea deja la suite en rojo: si una regla cambia, sus tests anteriores cambian en la misma tarea
([research R13](research.md#r13-efecto-en-los-tests-existentes)).

**Riesgo alto**: los grupos (a) a (e) del plan ("Verificación y riesgo"). Cada tarea sensible va en su
propio commit y las revisiones independientes son tareas: T411, T414, T418 y T425. No se empieza la
fase siguiente con un hallazgo grave abierto.

**Orden obligatorio**: T413 (migración de cuentas) antes que T415 (la consola deja de mostrar las
marcas), y ambas en el mismo despliegue.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: se puede hacer en paralelo (archivos distintos, sin dependencias pendientes)
- **[Story]**: historia de la spec (US1…US8)

## Path Conventions

`apps/<modulo>/{models,selectors,services,forms,admin}.py`, `apps/<modulo>/tests/test_<tema>.py`
(`docs/ARQUITECTURA.md` §3–§4). Sin vistas nuevas en la intranet: lo que necesita una se prueba con las
vistas de prueba de `tests/urls_authz.py`.

---

## Phase 1: Setup (app y catálogo)

**Purpose**: la app `authz` y la fuente única de códigos y alcances.

- [X] T401 Tests RED en `apps/authz/tests/test_permissions.py` y app `apps/authz` (`__init__.py`, `apps.py` con `verbose_name` en español, `tests/__init__.py`) registrada en `INSTALLED_APPS` de `config/settings/base.py`; catálogo en `apps/authz/permissions.py`: `Perm(description, scopes)`, `PERMISSIONS` y `SCOPE_RANK` (own < department < all), con los seis códigos y alcances de [data-model.md § Catálogo](data-model.md#catálogo-appsauthzpermissionspy) y las descripciones de `docs/PERMISOS.md` §3; el test exige exactamente esos seis (FR-001, FR-002)

**Checkpoint**: catálogo importable, sin tablas todavía.

---

## Phase 2: Foundational (tablas)

**Purpose**: las cuatro tablas que usan todas las historias.

- [X] T402 Tests RED en `apps/authz/tests/test_models.py` y modelos en `apps/authz/models.py` con `apps/authz/migrations/0001_initial.py` (depende de `accounts.0005` y `employees.0001`), según [data-model.md](data-model.md): `Permission` (data-model.md `Permission.code`, data-model.md `Permission.description`), `Role` (data-model.md `Role.name`, data-model.md `Role.description`, data-model.md `Role.system_key`, propiedad `is_system`), `RolePermission` (data-model.md `RolePermission.role`, data-model.md `RolePermission.permission`, data-model.md `RolePermission.scope`, con el mensaje de alcances válidos en el campo) y `UserRole` (data-model.md `UserRole.user`, data-model.md `UserRole.role`); cubrir nombre repetido con otras mayúsculas o espacios, permiso repetido en un rol, alcance no válido y borrado de un rol en uso (FR-002)

**Checkpoint**: `makemigrations --check` limpio y `apps/accounts/tests/test_migrations.py` en verde (al retroceder `accounts` también se deshace `authz`).

---

## Phase 3: User Story 1 - El catálogo de permisos y los roles iniciales existen (P1) 🎯 MVP (junto con la US2)

**Goal**: los seis permisos y los cuatro roles quedan cargados, y TI recibe siempre todo el catálogo.

**Independent Test**: en una base recién preparada, `sync_permissions` deja los permisos y roles de FR-001 y FR-003; ejecutarlo otra vez no cambia nada.

- [X] T403 [US1] Tests RED en `apps/authz/tests/test_initial_roles.py` y migración `apps/authz/migrations/0002_initial_roles.py` (`RunPython` con reversa; permisos, roles, descripciones y matriz de FR-003 como literales, sin importar el catálogo, research R7); incluye el **test de catálogo** de `docs/PERMISOS.md` §12 (cada fila de `role_permissions` existe en el catálogo y usa un alcance válido) y que solo Empleado (`base`) y TI (`it`) son de sistema (FR-003, FR-016)
- [X] T404 [US1] Tests RED en `apps/authz/tests/test_sync_permissions.py` (con `call_command`: escenarios 1–5 de la US1 con un catálogo modificado por el test, el **test de rol TI** de §12, segunda ejecución sin cambios, texto de salida y ningún evento de auditoría); `authz.services.sync_catalog()` en `apps/authz/services.py` y comando `apps/authz/management/commands/sync_permissions.py`, que imprime cuántos permisos hay y cuáles se retiraron (FR-004, SC-010, research R12)

**Checkpoint**: catálogo y roles cargados; ninguna cuenta los tiene todavía.

---

## Phase 4: User Story 2 - Cada persona ve y hace solo lo que sus roles permiten (P1) 🎯 MVP (junto con la US1) ⚠️ riesgo ítem 2

**Goal**: una sola función decide, los listados coinciden con ella y todo se recalcula en cada petición.

**Independent Test**: tabla de decisión de FR-016 en verde y, con empleados de dos departamentos, el listado de cada persona contiene exactamente lo que puede ver uno por uno.

- [X] T405 [US2] Tests RED en `apps/authz/tests/test_services.py` y `authz.services.set_user_roles(user, roles)` en `apps/authz/services.py`: agrega siempre el rol base, reemplaza las asignaciones y deriva `is_staff` e `is_superuser` del rol `it` en una transacción (otro rol con todos los permisos del catálogo no las activa); si algo falla no queda nada a medias. Es la única escritura de `UserRole` fuera de las migraciones; la usan también US3, US4 y US8 (FR-017, FR-022, research R2)
- [X] T406 [US2] Tests RED con la tabla completa en `apps/authz/tests/test_decision_table.py` (filas 1, 2, 11, 12 y 18 a 26 de `docs/PERMISOS.md` §12, una prueba por fila; la 13 va en T415) y sus datos en `apps/authz/tests/conftest.py` (dos departamentos, jefes cruzados, empleados sin cuenta y sin departamento, un jefe directo sin ningún rol y una cuenta inactiva); después `apps/authz/resources.py` (`employee`), `apps/authz/rules.py` (objetos con `matches` y `query`; C4 en `GRANT_RULES`, `BLOCK_RULES` vacía), `apps/authz/loader.py` (`load_access`: `perms`, `employee_id`, `department_id`) y `authorize(user, perm, resource=None)` en `apps/authz/authorize.py` con los 11 pasos de §5 numerados. Cubrir además: roles en distinto orden, cuenta sin empleado, cuenta sin roles (solo C4 le concede), marcas de consola sin rol (se niega), código fuera del catálogo (se niega y deja error en el registro técnico) y usuario leído de la BD sin `load_access` previo (FR-006 a FR-010, SC-001, research R4 y R5)
- [X] T407 [US2] Tests RED en `apps/authz/tests/test_scope_filter.py` con el **test de equivalencia** (todas las combinaciones de persona, permiso y empleado de los datos de T406, también con una regla de bloqueo de ejemplo) y `scope_filter(user, perm, resource_type)` en `apps/authz/scope_filter.py`: devuelve un `Q` leído de los mismos recursos y reglas, en el orden de `docs/PERMISOS.md` §5: cuenta inactiva o código fuera del catálogo, nada; sin permiso, solo lo que den las reglas de concesión (el jefe directo sin rol sigue viendo a sus subordinados, §9.5) (FR-011, SC-002)
- [X] T408 [US2] Tests RED en `apps/authz/tests/test_middleware.py` y `apps/authz/tests/test_decorators.py` con vistas de prueba en `tests/urls_authz.py` (consulta, escritura, escritura con registro y parcial HTMX): 403 "Acceso denegado" con su texto y "Ir al inicio" sin datos del registro, misma 403 en el parcial y sin cambios en los datos, rol retirado, permiso de un rol cambiado, y empleado o departamento cambiado que se notan en el siguiente clic con la sesión abierta, y dos consultas más por petición como máximo, ninguna en vistas públicas. Implementar `require()` y `AccessDenied` en `apps/authz/authorize.py`, `@require_perm` en `apps/authz/decorators.py` (marca `required_permission`; falla al importar si el código no está en el catálogo) y `PermissionsMiddleware.process_view` en `apps/authz/middleware.py`, puesto en `config/settings/base.py` justo después de `LoginRequiredMiddleware` (FR-012, FR-013, SC-004, research R4 y R6)
- [X] T409 [P] [US2] Tests RED en `apps/authz/tests/test_templatetags.py` y etiqueta `{% if_can "permiso" [registro] %}…{% else %}…{% endif_can %}` en `apps/authz/templatetags/authz.py`, que llama a `authorize()`; probar con y sin registro, con y sin `else`, y que la acción oculta enviada directamente se deniega (FR-014, research R11)
- [X] T410 [P] [US2] Tests RED en `tests/test_routes_permissions.py`: recorre todas las rutas fuera de `/admin` y exige `required_permission`, un 405 ante POST o estar en la lista de tres excepciones (entrar, salir y cambiar la contraseña); probar también que falla con una escritura sin permiso, definida en `tests/urls_unprotected_write.py`. `home` y `health` pasan a `@require_safe` en `apps/core/views.py` (FR-015, SC-007, research R10)
- [X] T411 [US2] Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de los commits de T401 a T410 contra FR-001 a FR-016 de `specs/004-autorizacion/spec.md` y `docs/PERMISOS.md` §4 a §6 y §12; correcciones en su propio commit y resultado anotado bajo esta tarea
  - **Resultado (2026-12-24)**: sin hallazgos graves; ninguna vía concede lo que niegan los 11 pasos.
    33 mutaciones del código, 28 detectadas por los tests.
  - Corregido: `{% if_can %}` con una relación que falta (mostraba de más o daba error 500), permisos
    viejos en el mismo objeto tras `set_user_roles`, alcance desconocido en la BD, rutas propias que
    empiezan con `admin/` fuera de la prueba de rutas, y pruebas del paso 2, del bloqueo sobre la
    concesión y de roles de sistema renombrados.
  - Queda anotado, sin efecto hoy: una regla nueva cuyo `query` devuelva `Q()` vacío no bloquea en
    los listados, y una que cruce una relación a muchos duplica filas; las marcas de consola en
    memoria no se deshacen si falla la transacción de quien llama a `set_user_roles`; y
    `sync_permissions` no ajusta en los demás roles un alcance que un permiso deje de admitir.

**Checkpoint**: la decisión y el listado coinciden; `apps/authz` al 100 % de cobertura.

---

## Phase 5: User Story 3 - Todas las cuentas tienen el rol Empleado (P1) ⚠️ riesgo ítem 1

**Goal**: las cuentas nuevas nacen con el rol Empleado y las existentes lo reciben sin perder nada.

**Independent Test**: con cuentas activas, inactivas, de TI y solo de personal creadas antes de migrar, todas quedan con Empleado, solo las que administraban todo quedan con TI, y las activas entran igual que antes.

- [X] T412 [US3] Tests RED en `apps/accounts/tests/test_commands.py` (`createsuperuser`, también con `--noinput`, da Empleado y TI y entra a `/admin`), `apps/accounts/tests/test_services.py` y `apps/accounts/tests/test_admin.py` (alta de `lperez` con Empleado sin elegirlo; si el rol no se puede asignar, no se crea la cuenta; `users.create` incluye `roles`); `UserManager.create_superuser` en `apps/accounts/models.py` llama a `set_user_roles` en una transacción (importado dentro del método) y `create_user(actor, user, employee)` en `apps/accounts/services.py` asigna el rol base junto con la cuenta (FR-017, FR-019, FR-030, research R12)
- [X] T413 [US3] Tests RED en `apps/authz/tests/test_migrations.py` con `MigrationExecutor` y `transaction=True` (la fixture crea sus propios datos, R13) y migración `apps/authz/migrations/0003_assign_roles.py`: rol base para todas; TI solo para activas con las dos marcas; las demás con alguna marca la pierden (también una inactiva con las dos) y salen en `Sin acceso a la consola: …`; aviso de `createsuperuser` si hay cuentas y ninguna cumple, y sin aviso en una base vacía; mismos usuario, contraseña, empleado, estado y número de cuentas y de registros de auditoría; ida, vuelta e ida (FR-018, SC-003, research R7)
- [X] T414 [US3] Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de los commits de T412 y T413 contra FR-017 a FR-019 de `specs/004-autorizacion/spec.md`; correcciones en su propio commit y resultado anotado bajo esta tarea
  - **Resultado (2026-12-24)**: sin hallazgos graves. Un fallo a mitad de la migración no deja nada a
    medias y se puede volver a ejecutar. La revisión nativa de T405 a T413 quedó aprobada.
  - Corregido: una cuenta con el rol TI asignado antes de migrar lo conservaba sin cumplir las tres
    condiciones (solo posible en desarrollo); `create_superuser` ignoraba `is_staff=False` e
    `is_superuser=False`; el aviso de la migración salía pegado a la línea de `migrate`;
    `set_user_roles` fallaba con el usuario diferido de la petición; los bloques dentro de
    `{% if_can %}` no contaban para la herencia de plantillas.
  - Para la 005: `@require_perm("employees.view")` pregunta en general, sin registro, así que un jefe
    directo sin ese permiso en ningún rol recibe 403 aunque C4 le deje ver a sus subordinados. Hoy
    solo pasaría si TI le quita `employees.view` al rol Empleado.

**Checkpoint**: nadie se queda sin rol. "No se puede quitar Empleado" se prueba en la consola en T415, donde aparecen las casillas.

---

## Phase 6: User Story 4 - TI asigna roles a las personas (P2) ⚠️ riesgo ítem 3

**Goal**: los roles se dan con casillas en la edición del usuario y el rol TI es la única llave de `/admin`.

**Independent Test**: con `ti`, dar Jefe a otro usuario y ver el cambio; darle y quitarle TI y comprobar que entra y deja de entrar a la consola; en la cuenta propia los roles se ven y no cambian, tampoco con un envío manipulado.

- [X] T415 [US4] Tests RED en `apps/accounts/tests/test_services.py`, `apps/accounts/tests/test_admin.py` y `apps/accounts/tests/test_reset_password.py` (su cuenta con `user_permissions` pasa a ser una sin rol TI, que no entra a la consola): escenarios 1 a 5 y 7 a 9 de la US4, fila 13 de §12, Empleado no se puede quitar, varios cambios en un solo `users.update` con `roles` e `is_active` antes y después, guardar sin cambios no registra nada, si falla la auditoría no cambia nada, una cuenta reactivada recupera lo que daban sus roles y el historial de la consola conserva cada edición. Implementar las lecturas en `apps/authz/selectors.py` (roles asignables y si una cuenta tiene el rol TI, por `system_key`), `update_user(actor, user, employee, roles)` en `apps/accounts/services.py` (exige que quien actúa siga activo y con el rol TI; `PermissionDenied` si cambia sus propios roles o su estado), el campo "Roles" con casillas en `UserChangeForm` de `apps/accounts/forms.py` (todos menos Empleado, con texto de ayuda; `roles` e `is_active` deshabilitados en la cuenta propia) y en `apps/accounts/admin.py` el guardado y los `fieldsets` sin personal, superusuario, grupos ni permisos sueltos (FR-005, FR-017, FR-020 a FR-022, FR-030, FR-034, research R2 y R3)
- [X] T416 [US4] Tests RED en `apps/accounts/tests/test_concurrency.py` (MySQL, `transaction=True`, dos conexiones, roles creados por la fixture): dos personas de TI que se quitan el rol, o se desactivan, a la vez → se aplica un solo cambio, el otro se rechaza, sin interbloqueo y con una persona de TI activa; el test mantiene abierta la primera transacción hasta que la segunda queda esperando, para que falle siempre si no hay bloqueo. Implementar el bloqueo de ambas cuentas ordenadas por id y la comprobación con lectura bloqueante en `update_user` de `apps/accounts/services.py` (SC-005, research R9)
- [X] T417 [US4] Tests RED en `apps/accounts/tests/test_admin.py` y, en `apps/accounts/admin.py`: columna de roles en lugar de `is_ti` (sin una consulta por fila), filtro por rol, sin borrar cuentas ni una por una ni en lote (`has_delete_permission` siempre falso) y `Group` fuera de la consola (`/admin/auth/group/` responde 404); retirar el test de la 003 que borra una cuenta vinculada (escenarios 1, 6 y 10; FR-005, FR-020, FR-032, FR-034)
- [X] T418 [US4] Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de los commits de T415 a T417 contra FR-020 a FR-022, FR-030 y FR-034 de `specs/004-autorizacion/spec.md`, incluidos envíos manipulados; correcciones en su propio commit y resultado anotado bajo esta tarea
  - **Resultado (2026-12-24)**: un hallazgo grave, corregido y verificado de nuevo. Guardar una
    contraseña reescribía la cuenta entera con datos viejos y devolvía la consola a quien acababa de
    perder el rol TI (10 de 10 intentos; ahora, 0 de 10). Desde entonces `User.save()` no escribe el
    estado ni las marcas si no se nombran, y da error si alguien los cambió sin nombrarlos. Ningún
    envío manipulado cambió roles, estado ni marcas. Dos revisiones nativas aprobadas (T414 a T417 y
    las correcciones).
  - Decisiones del usuario: rechazar con aviso la edición de una cuenta cuyo acceso cambió mientras
    estaba abierta, y conservar la pantalla de contraseña de la consola, con registro en auditoría.
  - Corregido además: edición que pisaba una contraseña recién restablecida, interbloqueos entre
    cuentas, contraseñas y empleados, y edición vieja de un empleado que restauraba su cuenta.
  - Queda anotado: una persona de TI puede dejar su propia cuenta sin contraseña; si es la única, el
    acceso se recupera con `createsuperuser`.

**Checkpoint**: toda cuenta activa con acceso a la consola tiene el rol TI, y viceversa.

---

## Phase 7: User Story 5 - La barra lateral muestra el rol y los módulos de cada quien (P2)

**Goal**: rol real bajo el nombre y solo módulos que ya funcionan.

**Independent Test**: con `ti` y con `empleado`, cada barra muestra su rol y solo "Home"; con un módulo de prueba, su entrada aparece y desaparece en el siguiente clic al dar y quitar el permiso.

- [X] T419 [US5] Tests RED en `apps/authz/tests/test_loader.py` (etiqueta: solo Empleado, varios roles en orden alfabético con " · ", ninguno → "Sin rol", sin consultas de más), `apps/core/tests/test_layout_auth.py` y `apps/core/tests/test_views.py` (rol real, solo "Home" también para TI, `aria-current` solo en el inicio, módulo de prueba con y sin permiso desde `tests/urls_authz.py`); `role_label` en `apps/authz/loader.py` y `templates/partials/_sidebar.html` sin "Rol del usuario" ni "Empleados/Usuarios" (FR-025 a FR-027, FR-032, research R11)
- [X] T420 [US5] Verificación visual con `ui-verifier` contra la referencia de la spec (criterios visuales 1 a 7), con cuentas `ti`, `empleado` y una con varios roles (se asignan en la consola si T426 no está hecha); si el rol largo se corta o ensancha la barra, corregir en `static/css/app.css` solo con tokens. Capturas en `specs/004-autorizacion/capturas/`; en `design/mockups/README.md` (sección 001) cambiar la nota de "marcadores fijos" y anotar como intencional que "Ítem normal" no existe hasta la 005
  - **Resultado (2026-12-24)**: criterios 1 a 7 cumplidos; 44 comparaciones dentro de ±2 px, sin cambios en
    `app.css`. Un rol largo ocupa dos líneas centradas y la barra sigue en 256 px.

**Checkpoint**: criterios visuales 1 a 7 sin diferencias abiertas.

---

## Phase 8: User Story 6 - Los intentos denegados y los cambios de roles quedan trazables (P2)

**Goal**: cada escritura denegada y cada cambio de acceso dejan un registro con quién, cuándo y qué.

**Independent Test**: una escritura sin permiso no cambia nada y deja un registro denegado; cambiar el alcance de un permiso en un rol deja uno con el valor anterior y el nuevo.

Los escenarios 5, 7 y 8 (roles y estado de un usuario) se prueban en T415: el cambio y su registro van en la misma transacción.

- [X] T421 [P] [US6] Tests RED en `apps/authz/tests/test_deny_audit.py` con `tests/urls_authz.py`: escrituras negadas por falta de permiso y por alcance sobre un registro, a mitad de una operación (se deshace y el registro queda), exactamente un evento con el formato `DENY` de [data-model.md § Auditoría](data-model.md#auditoría) y sin los datos enviados; ningún evento en consultas, visitas sin sesión ni `/admin`; si falla la auditoría, error técnico y la misma 403. Implementar `log_denied` en `apps/authz/services.py`, que llama a `log_event()` (constitución, art. VIII), y `PermissionsMiddleware.process_exception` en `apps/authz/middleware.py`, que solo detecta la escritura denegada y la llama (FR-028, FR-029, SC-006, research R6)
- [X] T422 [US6] Tests RED en `apps/authz/tests/test_role_services.py` y `save_role(actor, role, permissions)` y `delete_role(actor, role)` en `apps/authz/services.py`: `roles.create`, `roles.update` y `roles.delete` con `values` o `changes` según [data-model.md § Auditoría](data-model.md#auditoría), un solo evento por guardado, nada si no cambia nada y todo o nada; rechazan cambiar o borrar TI, renombrar o borrar Empleado y borrar un rol en uso, sin depender del formulario (FR-023, FR-030, SC-006, research R8)

**Checkpoint**: escenarios 1 a 8 de la US6 cubiertos (el 6 por el servicio; por la consola, en T423).

---

## Phase 9: User Story 7 - TI ajusta los roles sin tocar código (P3)

**Goal**: crear y editar roles en la consola; el rol TI y el catálogo son de solo lectura.

**Independent Test**: crear "Auditor" con `employees.view` para todos, asignarlo y comprobar que ve a todos; un alcance no válido y borrar un rol en uso se rechazan.

- [X] T423 [US7] Tests RED en `apps/authz/tests/test_admin.py` (escenarios 1 a 6 de la US7 por la consola, nombre repetido con otras mayúsculas o espacios, sin acción de borrado en lote, un rol con todos los permisos no abre `/admin` y el historial de la consola conserva cada edición) y `RoleAdmin` con inline de `RolePermission` en `apps/authz/admin.py`: `save_related` reúne `{permiso: alcance}` y llama a `save_role`; el borrado llama a `delete_role`; TI de solo lectura; en Empleado solo se editan sus permisos (FR-002, FR-023, research R8)
- [X] T424 [US7] Tests RED en `apps/authz/tests/test_admin.py` y `PermissionAdmin` de solo consulta en `apps/authz/admin.py`: se listan los seis permisos con su descripción; agregar, editar y borrar se rechazan también por dirección directa (FR-024)
- [X] T425 [US7] Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de los commits de T419 y T421 a T424 contra FR-023 a FR-025 y FR-028 a FR-030 de `specs/004-autorizacion/spec.md`; correcciones en su propio commit y resultado anotado bajo esta tarea
  - **Resultado (2026-12-24)**: sin hallazgos graves; ningún envío manipulado da acceso ni cambia el
    rol TI, y ninguna edición simultánea se pierde.
  - Corregido: dos personas que tocaban el mismo rol a la vez recibían un error 500 y ahora ven un
    aviso; pruebas de los bloqueos de `save_role` y `delete_role`; una denegación al dar de alta un
    registro ya no guarda la clave "None".
  - Revisión nativa de T419 a T427 aprobada, con cinco hallazgos menores ya corregidos: el alta de una
    cuenta comprueba con bloqueo que quien actúa sigue siendo de TI, el control de formulario viejo de
    un rol compara lo último confirmado y un permiso reemplazado no se marca como repetido.
  - Queda anotado: `sync_permissions` puede fallar por interbloqueo si alguien crea un rol en ese
    momento, y se repite; `seed_dev` busca RH y Jefe por nombre.

**Checkpoint**: todo `apps/authz` con revisión independiente (constitución, art. IV).

---

## Phase 10: User Story 8 - Datos de prueba con roles (P3)

**Goal**: cuentas listas con roles distintos para esta spec y la 005.

**Independent Test**: `seed_dev` dos veces deja las cuatro cuentas con sus roles, sin duplicados.

- [X] T426 [P] [US8] Tests RED en `apps/accounts/tests/test_commands.py` y `apps/accounts/management/commands/seed_dev.py`: agrega `rh` (E-0003) y `jefe` (E-0004), los dos en el departamento de `empleado`, y da a cada cuenta los roles que le falten sin quitar ninguno; cubrir base vacía, base con los datos de la 003, segunda ejecución y negativa con el modo de desarrollo apagado (FR-031, SC-010, research R12)

**Checkpoint**: `ti`, `rh`, `jefe` y `empleado` listos para probar.

---

## Phase 11: Polish & cierre

- [X] T427 [P] Documentación: en `docs/PERMISOS.md` §9 y `docs/ARQUITECTURA.md` §11.3, sustituir los fragmentos de código por la ruta de los archivos reales; en `docs/PERMISOS.md` §11.2 y `docs/ARQUITECTURA.md` §6, indicar que los servicios niegan con `require()` y no con `authorize()` más `PermissionDenied`, para que la denegación quede registrada (research R6); confirmar que `docs/PERMISOS.md` §2, §3, §6, §7, §10 y §12 y `docs/ARQUITECTURA.md` §5 y §7 describen lo implementado (FR-033; el texto ya se corrigió con la spec); fila 004 en `CONTEXTO_PROYECTO.md` §4 y cuentas de `seed_dev` en `README.md`
- [X] T428 Definición de terminado: `uv run pytest -q --cov=apps/authz --cov-fail-under=100 apps/authz tests`, suite completa con cobertura ≥ 80 % y `makemigrations --check`; rendimiento SC-009 con 2,000 empleados y 2,000 cuentas con roles en una base local descartable (quickstart §7), con el resultado anotado en `specs/004-autorizacion/tasks.md` bajo esta tarea
  - **Resultado (2026-12-24)**: `apps/authz` al 100 %; suite completa con la configuración del proyecto,
    809 pruebas y 99.77 % (818 y 99.85 % tras las últimas correcciones, con cifrado rápido). Para el 100 % hay que anular las opciones por defecto, que miden todo el
    proyecto: `uv run pytest -q -o addopts= --cov=apps/authz --cov-fail-under=100 apps/authz tests`.
  - Con 2,000 empleados, 2,000 cuentas y 2,233 asignaciones (MySQL local, cliente de pruebas, tres
    cargas por cuenta): `/` entre 4 y 6 ms, 29 ms la primera; 4 consultas, dos más que en la 003.
    Lista de usuarios, 39 a 54 ms y 10 consultas.
- [X] T429 `specs/004-autorizacion/quickstart.md` de punta a punta con ego-browser sobre una copia local de la BD: §2 con una cuenta inactiva y una solo de personal creadas **antes** de migrar, consola (criterio visual 8), auditoría, barra lateral y tiempo de asignar un rol (SC-008); resultado anotado bajo esta tarea
  - **Resultado (2026-12-24)**: recorrido completo sin fallos, sobre una base creada con el código de
    la 003. La migración conservó cuentas, contraseñas, empleados, estado y auditoría; solo `ti`
    mantuvo la consola y avisó de las dos cuentas que la perdieron. Asignar un rol llevó 3 s de forma
    automatizada (SC-008); `/`, unos 100 ms en el navegador.
  - Corregido: la auditoría y la sección de cuentas de la consola tenían textos en inglés
    (`audit.0002`, sin cambios en las tablas). Quedan en inglés "Single Sign-On" y "LDAP", de Django.
- [X] T430 Cierre: casillas marcadas en `specs/004-autorizacion/tasks.md`, estado de `specs/004-autorizacion/spec.md`, `mem_session_summary`, `engram sync` y `.engram/` en el último commit; preparar el texto del PR con las capturas y el aviso de respaldar MySQL antes de `migrate` (el `git push` y el respaldo los hace el usuario)

---

## Dependencies & Execution Order

- **Setup y Foundational (T401 → T402)**: primero; bloquean todo.
- **US1 (T403 → T404)**: tras T402. Los roles de T403 los necesita todo lo demás.
- **US2 (T405 → T406 → T407; T406 → T408; T408 → T410; T406 → T409; T411 al final)**: depende de US1. La acción oculta de T409 usa las vistas de prueba de T408.
- **US3 (T412 → T413 → T414)**: depende de T405.
- **US4 (T415 → T416 → T417 → T418)**: depende de US3 completa (orden obligatorio) y de T408.
- **US5 (T419 → T420)**: depende de T408 y T409; T420 necesita cuentas con roles (T415 o T426).
- **US6 (T421; T422)**: T421 depende de T408; T422, de T403.
- **US7 (T423 → T424 → T425)**: depende de T422 y, para asignar "Auditor" en la consola, de T415. T425 espera también a T419 y T421.
- **US8 (T426)**: depende de T405 y T412.
- **Polish (T427–T430)**: al final, con todas las historias cerradas.

## Parallel Example

```text
Tras T408:  T409 (templatetags)  ∥  T410 (rutas y apps/core/views.py)
Tras T414:  T415 (apps/accounts, consola)  ∥  T421 (apps/authz/middleware.py)
Tras T418:  T422 (apps/authz/services.py)  ∥  T426 (seed_dev)
Al cierre:  T427 (docs)  ∥  T428 (cobertura y rendimiento)
```

## Implementation Strategy

1. **MVP**: Setup + Foundational + US1 + US2: el catálogo, los roles y la decisión, demostrados con pruebas. Es revisable, pero **no se despliega solo**: sin la US3 las cuentas quedarían sin rol.
2. **Mínimo desplegable**: lo anterior + US3 + US4 (cuentas migradas y rol TI como llave), en ese orden.
3. US5 (lo que ven todos) → US6 (trazabilidad) → US7 (roles a medida) → US8 (datos de prueba; puede adelantarse a T420).
4. **Un solo PR**, como en la 003, porque T413 y T415 no se despliegan por separado. Los commits se leen por grupos: (a) T401–T404 tablas y catálogo; (b) T405–T411 decisión; (c) T412–T414 cuentas; (d) T415–T418 consola; (e) T419–T420 barra lateral; (f) T421–T425 auditoría y roles; (g) T426–T430 datos y cierre.

## Cobertura de requisitos

| Requisitos | Tareas |
|---|---|
| FR-001 a FR-004 | T401, T402, T403, T404, T423 |
| FR-005 | T415, T417 |
| FR-006 a FR-010 | T406 (B2: T415) |
| FR-011 a FR-015 | T407, T408, T409, T410 |
| FR-016 | T403, T404, T406, T407, T410, T415 |
| FR-017 a FR-019 | T405, T412, T413, T415 |
| FR-020 a FR-022, FR-034 | T405, T415, T416, T417, T423 |
| FR-023, FR-024 | T422, T423, T424 |
| FR-025 a FR-027 | T419, T420 |
| FR-028, FR-029 | T421 |
| FR-030 | T412, T415, T422 |
| FR-031 | T426 |
| FR-032, FR-033 | T417, T419, T426, T427 |
| SC-001 a SC-004 | T406, T407, T413, T408 |
| SC-005 a SC-007 | T415, T416, T417, T421, T422, T410 |
| SC-008 a SC-010 | T429, T428, T404 y T426 |

## Notes

- [P] = archivos distintos, sin dependencias pendientes.
- Cada tarea de código: test en rojo → implementación → suite en verde → commit con su ID.
- En la intranet se niega con `require()` o `@require_perm`, nunca con `PermissionDenied` a secas (R6); la consola sí usa `PermissionDenied`, y por eso queda fuera del registro de denegaciones.
- Los tests con `transaction=True` (T413, T416) vacían la BD al terminar: crean sus propios roles y no cuentan con los de `0002` (R13).
