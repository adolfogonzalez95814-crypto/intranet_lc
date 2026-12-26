# Implementation Plan: Usuarios en sistema

**Branch**: `006-catalogo-usuarios` | **Date**: 2026-12-25 | **Spec**: [spec.md](spec.md)

**Input**: `specs/006-catalogo-usuarios/spec.md`

## Summary

Segunda pestaña de "Empleados/Usuarios": TI ve las cuentas y las administra con las ventanas de la 005. No
hay tablas nuevas. `apps/accounts` gana una lista, cinco ventanas y cuatro servicios que envuelven a los de la
consola, que solo cambia en que también registra el nombre. `apps/authz` gana el permiso `users.manage` y la
primera regla de bloqueo real (B6), que lo limita al rol TI. La barra lateral pasa a mostrar el nombre del
empleado. Decisiones en
[research.md](research.md); estados, auditoría y parámetros en [data-model.md](data-model.md).

**Riesgo alto**: quien use estas ventanas puede dar acceso total (ítem 2); se cambia la función que decide
todos los permisos y piezas que ya usan otras pantallas (ítem 3); hay bloqueos entre cuentas (ítem 4). Ver
"Verificación y riesgo".

## Technical Context

**Language/Version**: Python 3.13 · Django 5.2 LTS (fijo)
**Primary Dependencies**: Django, HTMX, Bootstrap 5.3 (fijo). Nuevas: **ninguna**
**Storage**: MySQL 8.4 (fijo). Modelos nuevos o cambiados: ninguno; una migración de datos en `authz` (→ [data-model.md](data-model.md)); `private_media/`: no
**Testing**: pytest-django; `apps/authz` al 100 %, resto ≥ 80 %; concurrencia contra MySQL con dos conexiones; `ui-verifier` al cerrar cada historia
**Target Platform**: Docker Compose en NAS (~4 GB RAM) + MySQL en Windows Server (fijo)
**Project Type**: Monolito web Django con plantillas en servidor (fijo)
**Apps afectadas**: `apps/accounts` (principal), `apps/authz`, `apps/employees`, `apps/core`; `templates/`, `static/`, `config/`
**Permisos**: `users.view` (ya existe) y `users.manage` (nuevo: checklist de `docs/PERMISOS.md` §11.2)
**Constraints**: a lo más 14 consultas por petición de la lista, sin crecer con las tarjetas; menos de 1 s con 2,000 cuentas y 48 tarjetas (SC-008); ninguna contraseña fuera de la respuesta que la muestra; unas 8 líneas de JavaScript propio ([R6](research.md))

**Rutas nuevas** (bajo `/usuarios/`, espacio de nombres `users`):

| URL | Método | Permiso | Respuesta |
|---|---|---|---|
| `/usuarios/` | GET | `users.view` | `usuarios.html`; con HTMX, `_usuarios.html` |
| `/usuarios/nuevo/` | GET, POST | `users.manage` | ventana `_formulario.html`; al guardar, `_contrasena.html` |
| `/usuarios/<id>/editar/` | GET, POST | `users.manage`, más B2 | ventana `_formulario.html`; si cambió de empleado, `_contrasena.html` |
| `/usuarios/<id>/contrasena/` | GET, POST | `users.manage`, más B7 | ventana `_restablecer.html`; al confirmar, `_contrasena.html` |
| `/usuarios/<id>/desactivar/` | GET, POST | `users.manage`, más B7 | ventana `_desactivar.html` |
| `/usuarios/<id>/activar/` | GET, POST | `users.manage` | ventana `_activar.html` |

Como en la 005: un GET sin HTMX a una ventana redirige a la lista; con errores se devuelve la misma ventana;
sin permiso, 403. B6 va dentro de `users.manage`, en todas. `/empleados/` no cambia de dirección ni de
permiso: solo gana la barra de pestañas. En `/admin` no hay rutas nuevas; "Ver el sitio" pasa a `/usuarios/`.

## Constitution Check

| Artículo | Resultado |
|---|---|
| I Spec primero | Cumple: spec 006 aprobada y aclarada. El plan no la cambia. |
| II TDD | Cumple: cada tarea pone su test en rojo antes. Las pruebas de reglas que cambian ([R13](research.md)) se ajustan primero y deben fallar por la regla nueva. |
| III Stack y simplicidad | Cumple: sin dependencias. JavaScript propio de unas 8 líneas, justificado por FR-021 (Complexity Tracking). |
| IV Permisos | Cumple: `@require_perm` en todas las vistas, `require()` en los servicios y `scope_filter()` en la lista. B6 vive en `authorize()`; B2 y B7 solo pueden negar después. El rol se reconoce por su clave y solo dentro de una regla. Revisión independiente obligatoria (abajo). |
| V Capas | Cumple: vistas sin `Model.objects`; lecturas en `selectors.py`, escrituras en `services.py`. |
| VI Interfaz | Cumple: solo `var(--…)`; HTMX según `ARQUITECTURA.md` §9.1; `{% if_can %}` solo oculta. |
| VII Seguridad | Cumple: la contraseña no se guarda legible, ni en la sesión, los avisos, la caché o los registros ([R5](research.md)). `is_staff` lo sigue derivando el rol TI. |
| VIII Auditoría | Cumple: las mismas acciones de la consola vía `log_event()` en los servicios; cambio y registros juntos o ninguno; toda negación queda registrada ([R4](research.md)). |
| IX Convenciones | Cumple. |
| X Terminado | Planeado: ruff, cobertura, `ui-verifier` por historia y capturas en `specs/006-catalogo-usuarios/capturas/`. |

Re-evaluación tras el diseño (fase 1): sin violaciones. Lo añadido se justifica en Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/006-catalogo-usuarios/
├── spec.md  plan.md  research.md  data-model.md  quickstart.md  tasks.md (siguiente fase)
├── checklists/
└── capturas/            # al cerrar cada historia con pantalla
```

### Source Code (repository root)

```text
apps/authz/        permissions.py  rules.py (B6, reglas sin tipo)  resources.py (user)
                   scope_filter.py  loader.py (is_it, nombre, etiqueta de roles pública)
                   migrations/0005_users_manage.py  tests/
apps/accounts/     models.py (display_name)  selectors.py (account_directory)
                   services.py (create_account, update_account, reset_account_password,
                   set_account_active; create_user acepta roles)
                   forms.py (AccountForm, AccountFilterForm)  views.py  urls_users.py (nuevos)
                   admin.py (solo site_url)
                   templates/users/  usuarios.html  _usuarios.html  _filtros.html  _lista.html
                                     _tarjeta.html  _formulario.html  _contrasena.html
                                     _restablecer.html  _desactivar.html  _activar.html
                   management/commands/seed_dev.py  tests/
apps/employees/    views.py  forms.py  templates/employees/ (usan lo compartido y las pestañas)
apps/core/         listing.py  windows.py (nuevos, extraídos de employees)  tests/
config/            urls.py
templates/         partials/_pestanas.html (nuevo)
                   partials/_paginacion.html  _campo.html  _encabezado.html (extraídos)
                   partials/_sidebar.html
static/            css/app.css  js/app.js
docs/              PERMISOS.md §2, §4, §9   ARQUITECTURA.md §9.1, §11
```

**Structure Decision**: la de `docs/ARQUITECTURA.md` §3 y §4. Las cuentas son de `apps/accounts`, que
estrena `views.py`: entrar, salir y cambiar la contraseña usan las vistas de Django desde `urls.py` (`/cuenta/`)
y siguen igual.

## Decisiones de diseño clave

- **B6 en la puerta única** ([R2](research.md)): hoy una regla de bloqueo solo actúa sobre un registro; sin
  ese cambio, dar `users.manage` a otro rol abriría la pantalla. Con él, la vista, el servicio, la plantilla y
  el listado niegan sin código propio.
- **La migración da el permiso** ([R1](research.md)): no depende de recordar `sync_permissions`.
- **La consola solo cambia en un registro** ([R4](research.md)): al modificar el nombre de una
  cuenta. Por lo demás, los servicios de la intranet envuelven a los suyos. FR-037 y las negaciones auditadas van
  en la envoltura.
- **Cambio de empleado** ([R4](research.md)): el vínculo, la contraseña nueva y sus dos registros van en una
  transacción. Si algo falla, la cuenta queda como estaba.
- **La contraseña existe en una sola respuesta** ([R5](research.md), [R6](research.md)): no usa los avisos de
  la intranet, que la guardarían en la sesión. La ventana solo se cierra con "Listo".
- **Cuenta propia** ([R8](research.md)): lo que no se puede cambiar se ve deshabilitado; si llega cambiado, 403
  y registro.
- **Nombre del empleado** ([R10](research.md)): sale de la consulta que ya se hace en cada petición.
- **Extracción previa** ([R11](research.md)): paginación, campo, encabezado y cierre de ventana se comparten en
  un commit sin cambio visible, antes de la primera historia.

## Verificación y riesgo

- **Risk: ítems 2, 3 y 4.** Cada parte sensible va en su propio commit, para poder revisarla sola:
  (a) permiso, regla B6, recurso `user`, migración, tabla de decisión y `docs/PERMISOS.md`, en dos commits:
  primero las reglas sin registro y después el permiso con B6, para que nunca exista sin ella; (b) `load_access`
  y el nombre en la barra lateral, que afectan a todas las páginas; (c) extracción de lo compartido, que toca
  la pantalla de la 005; (d) servicios de la intranet, un commit por servicio, y en otro el
  nombre en la auditoría de `update_user`, que también usa la consola; (e) la ventana que no se cierra,
  en `app.js`.
- **Revisión independiente** (constitución, art. IV) de (a), (b) y (d), y al final de (e) y de las vistas que
  muestran una contraseña o niegan, contra FR-012, FR-018, FR-020 a FR-032 y FR-037, con las lentes risk y reliability.
  En (b) y (c), comprobar además que las pantallas actuales y la consola no cambian, salvo el nombre.
- **Orden**: (a), (b) y (c) antes de la historia 1; (d) y (e) antes de la 2. Las historias 3, 4 y 5 no dependen
  entre sí.
- **Prueba de B6 de punta a punta**: con `users.manage` dado a RH desde `/admin`, RH no ve las opciones, los
  cinco POST responden 403 y dejan su `DENY`.
- **Prueba de fugas**: tras un alta, un restablecimiento y un cambio de empleado, la contraseña no aparece en
  `audit_log`, `django_admin_log`, la sesión, los avisos, los registros ni en una segunda petición.
- **Migración**: ida y vuelta, con el permiso ya creado por `sync_permissions` y sin él; los demás roles quedan
  igual. En el NAS exige respaldo previo de MySQL (lo hace el usuario).
- **Concurrencia**, contra MySQL con dos conexiones: dos personas de TI que se quitan el rol o se desactivan
  mutuamente; dos altas con el mismo usuario o el mismo empleado; cambio de empleado y baja de ese empleado;
  edición en la intranet y en `/admin` a la vez.

## Complexity Tracking

| Añadido | Por qué hace falta | Alternativa más simple descartada |
|---|---|---|
| `Rule.resource_type` puede ser `None` | B6 debe negar también sin registro (FR-026) | Comprobar el rol en cada vista: se olvida en la siguiente pantalla y rompe la puerta única |
| Unas 8 líneas en `app.js` | La ventana con la contraseña no debe cerrarse por accidente (FR-021) | Una página aparte: se pierde la lista. Avisar y ya: un clic fuera pierde la contraseña |
| Cuatro servicios que envuelven a los de la consola | FR-037 y la auditoría de negaciones valen solo en la intranet (FR-033) | Cambiar `update_user`: alteraría `/admin` |
| Migración además de `sync_permissions` | FR-028 no puede depender de un paso manual | Solo el comando: si se olvida, TI no ve las opciones |
