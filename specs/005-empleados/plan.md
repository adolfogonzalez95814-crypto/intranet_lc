# Implementation Plan: Directorio de empleados

**Branch**: `005-empleados` | **Date**: 2026-12-24 | **Spec**: [spec.md](spec.md)

**Input**: `specs/005-empleados/spec.md`

## Summary

Primera pantalla de módulo y primera con HTMX. `apps/employees` gana vistas, plantillas y lecturas sobre
los modelos de la 003, sin tablas nuevas. El directorio se filtra y pagina sin recargar; el alta, la
edición, la baja y la reactivación usan una ventana modal de Bootstrap. La baja desactiva al empleado y su
cuenta en una sola transacción. Una migración de datos cambia dos permisos del rol `Empleado` solo donde TI
no los haya ajustado. De paso queda montada la base HTMX que usarán las siguientes specs: configuración,
sesión vencida, errores y ventanas. Decisiones en [research.md](research.md); reglas, auditoría y
parámetros en [data-model.md](data-model.md).

**Riesgo alto**: abre datos a toda la empresa y deja a RH cortar accesos (ítem 2), cambia permisos ya
guardados (ítem 1) y toca servicios que la consola usa (ítem 3) con bloqueos entre cuentas (ítem 4). Ver
"Verificación y riesgo".

## Technical Context

**Language/Version**: Python 3.13 · Django 5.2 LTS (fijo)
**Primary Dependencies**: Django, HTMX, Bootstrap 5.3 (fijo). Nuevas: **ninguna**; `htmx.min.js` y `bootstrap.bundle.min.js` ya están en `static/js/` y se cargan por primera vez
**Storage**: MySQL 8.4 (fijo). Modelos nuevos: ninguno; reglas nuevas en `Employee.clean()` y una migración de datos en `authz` (→ [data-model.md](data-model.md)); `private_media/`: no
**Testing**: pytest-django; `apps/authz` al 100 %, resto ≥ 80 %; concurrencia contra MySQL con dos conexiones; `ui-verifier` al cerrar cada historia con pantalla
**Target Platform**: Docker Compose en NAS (~4 GB RAM) + MySQL en Windows Server (fijo)
**Project Type**: Monolito web Django con plantillas en servidor (fijo)
**Apps afectadas**: `apps/employees` (principal), `apps/accounts`, `apps/authz`, `apps/core`, `apps/org`; `templates/`, `static/`, `config/`
**Permisos**: `employees.view`, `employees.manage`, `documents.view`; ninguno nuevo
**Constraints**: a lo más 10 consultas por petición del directorio, sin crecer con las tarjetas; menos de 1 s con 2,000 empleados y 48 tarjetas (SC-007); unas 25 líneas de JavaScript propio ([R10](research.md))

**Rutas nuevas** (bajo `/empleados/`, espacio de nombres `employees`):

| URL | Método | Permiso | Respuesta |
|---|---|---|---|
| `/empleados/` | GET | `employees.view` | `directorio.html`; con HTMX, `_directorio.html` |
| `/empleados/nuevo/` | GET, POST | `employees.manage` | ventana `_formulario.html` |
| `/empleados/<id>/editar/` | GET, POST | `employees.manage` | ventana `_formulario.html` |
| `/empleados/<id>/baja/` | GET, POST | `employees.manage`, más B4 y B5 | ventana `_baja.html` |
| `/empleados/<id>/reactivar/` | GET, POST | `employees.manage` | ventana `_reactivar.html` |

En las cuatro ventanas: un GET sin HTMX redirige al directorio; un POST correcto cierra la ventana, muestra
el mensaje y actualiza la lista; con errores devuelve la misma ventana. Sin permiso, 403.

En la consola no hay rutas nuevas. `/admin/accounts/user/…` rechaza activar la cuenta de un empleado dado
de baja o vincularlo a otra cuenta, y `/admin/employees/employee/…` aplica los límites de fechas.

## Constitution Check

| Artículo | Resultado |
|---|---|
| I Spec primero | Cumple: spec 005 aprobada. El plan no la cambia. |
| II TDD | Cumple: cada tarea pone su test en rojo antes. Los tests de reglas que cambian ([R14](research.md)) se ajustan primero y deben fallar por la regla nueva. |
| III Stack y simplicidad | Cumple: sin dependencias. JavaScript propio de unas 25 líneas, justificado por FR-011, FR-016 y FR-018 (Complexity Tracking). |
| IV Permisos | Cumple: `@require_perm` en todas las vistas, `require()` en los servicios y `scope_filter()` en el listado. `authorize()` decide; B4 y B5 solo pueden negar después, como la B2. Roles y reglas pasan por esta spec y actualizan `docs/PERMISOS.md`. Revisión independiente obligatoria (abajo). |
| V Capas | Cumple: vistas sin `Model.objects`; lecturas en `selectors.py`, escrituras en `services.py`. |
| VI Interfaz | Cumple: solo `var(--…)`; HTMX según `ARQUITECTURA.md` §9.1, con el matiz de las ventanas ([R10](research.md)) anotado ahí en el mismo commit; `{% if_can %}` solo oculta. |
| VII Seguridad | Cumple: RH solo puede desactivar la cuenta de quien da de baja. Los datos personales no quedan en el historial de htmx ni en la caché del navegador ([R9](research.md)). |
| VIII Auditoría | Cumple: acciones nuevas en `docs/PERMISOS.md` §10 vía `log_event()` dentro de los servicios; cambio y registros juntos o ninguno. |
| IX Convenciones | Cumple. |
| X Terminado | Planeado: ruff, cobertura, `ui-verifier` por historia y capturas en `specs/005-empleados/capturas/`. |

Re-evaluación tras el diseño (fase 1): sin violaciones. Lo añadido se justifica en Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/005-empleados/
├── spec.md  plan.md  research.md  data-model.md  quickstart.md  tasks.md (siguiente fase)
├── checklists/
└── capturas/            # al cerrar cada historia con pantalla
```

### Source Code (repository root)

```text
apps/employees/    models.py (límites de fechas)  selectors.py (visible_employees, directory,
                   linkable_employees sin bajas)  services.py (save_employee, deactivate_employee,
                   reactivate_employee, deactivation_block)
                   forms.py (EmployeeForm, DirectoryFilterForm)  views.py  urls.py (nuevos)
                   templates/employees/  directorio.html  _directorio.html  _lista.html
                                         _tarjeta.html  _formulario.html  _baja.html  _reactivar.html
                   tests/
apps/accounts/     services.py (lock_accounts, deactivate_account, FR-025)
                   management/commands/seed_dev.py  tests/
apps/authz/        migrations/0004_directory_for_everyone.py  tests/
apps/core/         dates.py  widgets.py  middleware.py (nuevos)
                   templates/core/widgets/  tests/
apps/org/          selectors.py (sucursales y departamentos para los filtros)
config/            urls.py  settings/base.py (middleware de sesión)
templates/         base.html (scripts, ventana)  partials/_head.html (configuración de htmx)
                   partials/_messages.html (nuevo)  partials/_sidebar.html
static/            css/app.css  js/app.js  css/tokens.css (solo si hacen falta sombras)
tests/             test_auth_settings.py
docs/              PERMISOS.md §6.1, §7, §10, §12   ARQUITECTURA.md §9.1, §9.5
```

**Structure Decision**: la de `docs/ARQUITECTURA.md` §3 y §4. `employees.services` llama a
`accounts.services`, que solo importa `employees.models`: no hay ciclo.

## Decisiones de diseño clave

- **Permisos del rol base** ([R1](research.md)): la migración compara el valor actual con el de la 004,
  permiso por permiso, y respeta cualquier otro.
- **Lectura** ([R8](research.md)): `visible_employees(user)` es la única puerta. Los dados de baja se
  excluyen ahí, porque con el alcance *todos* `authorize()` ya no los distingue.
- **Baja** ([R2](research.md), [R3](research.md)): un servicio bloquea cuentas por id y después al
  empleado, comprueba permiso, B4 y B5, y guarda los dos cambios con sus registros. La ventana y el
  servicio preguntan a la misma función por qué no se puede.
- **`save_employee`** ([R4](research.md)): exige `employees.manage`, deja de escribir el estado y convierte
  un choque de unicidad en un error del campo.
- **Cuentas** ([R5](research.md)): FR-025 se comprueba en el servicio, con las filas bloqueadas.
- **Fechas** ([R6](research.md)): límites en el modelo y `DateListsWidget` en `apps/core`, para todas las
  specs.
- **HTMX** ([R9](research.md), [R10](research.md), [R11](research.md)): un parcial por pantalla y
  `hx-select` para elegir la parte; eventos `employees-changed` y `modal-close` después del intercambio;
  204 con `HX-Redirect` si venció la sesión; los errores muestran la tarjeta de las páginas que ya existen.
  Probado en el navegador con el htmx del repositorio.
- **Mensajes**: el bloque de `base.html` pasa a `_messages.html`, siempre presente para que HTMX lo
  actualice y el lector de pantalla lo anuncie; queda a la vista al desplazarse. Textos: "Empleado
  registrado." y "Empleado dado de baja." (spec), "Cambios guardados." y "Empleado reactivado.".
- **"Ver expediente"**: botón deshabilitado dentro de `{% if_can "documents.view" empleado %}`, con la
  indicación "Disponible próximamente" en el contenedor, porque un botón deshabilitado no la muestra.
- **`docs/PERMISOS.md` §12**: las filas 21 y 23 pasan a ALLOW (paso 8) y la 20 y la 22 cambian de paso. Se
  agregan: 27, alcance *departamento* sobre otro departamento, DENY; 28, alcance *propio* sobre otra
  persona, DENY; 29, alcance *propio* sobre su registro, ALLOW (paso 10); 30, Empleado con
  `documents.view` sobre su registro, DENY (paso 6).

## Verificación y riesgo

- **Risk: ítems 1, 2, 3 y 4.** Cada parte sensible va en su propio commit, para poder revisarla sola:
  (a) migración del rol base, matriz, tabla de decisión y `docs/PERMISOS.md`; (b) `save_employee` y límites
  de fechas, que también usa la consola; (c) baja con desactivación de cuenta, B4 y B5; (d) FR-025 en
  `accounts`; (e) middleware de sesión y configuración de htmx, que afectan a toda la intranet.
- **Revisión independiente** (constitución, art. IV) de (a), (c) y (d) contra FR-009, FR-010, FR-018 a
  FR-025 y FR-027 a FR-033, con las lentes risk y reliability. En (b) y (e), comprobar además que la
  consola y las pantallas actuales no cambian.
- **Orden**: (a) y (e) primero, porque la historia 1 depende de ellos; (b) antes de la historia 2; (c) antes
  de (d), y los dos en el mismo despliegue.
- **Migración**: se prueba ida y vuelta con el rol sin tocar, con cada permiso ajustado por separado y con
  permisos ya quitados. En el NAS exige respaldo previo de MySQL (lo hace el usuario).
- **Concurrencia**, contra MySQL con dos conexiones: dos personas de TI que se dan de baja mutuamente; baja
  y edición del mismo empleado; baja y activación de su cuenta en `/admin`; doble envío del alta y de la
  baja.
- **Sin probar**: las tres listas de fecha solo se probaron en Chromium. Por decisión del usuario
  (2026-12-24), Mac y iPhone no se prueban por ahora y no condicionan el cierre de la spec.

## Complexity Tracking

| Añadido | Por qué hace falta | Alternativa más simple descartada |
|---|---|---|
| Unas 25 líneas en `app.js` | La ventana se abre al llegar su contenido y se cierra sola al guardar (FR-011, FR-016, FR-018) | Solo htmx y CSS: sin Escape ni control del foco. Alpine.js: dependencia nueva |
| Subclase de `LoginRequiredMiddleware` | Con la sesión vencida, el acceso aparecería dentro de la lista o la ventana | Detectarlo en el navegador: más JavaScript, y habría que repetirlo por pantalla |
| `DateListsWidget` | `SelectDateWidget` deja en blanco un año guardado fuera de la lista (comprobado) | Ampliar la lista de años: ofrecería fechas imposibles |
| `deactivate_account` aparte de `update_user` | RH debe poder desactivar una cuenta, y nada más | Aflojar el control de TI en `update_user`: abriría roles, vínculo y activación |
| `EDITED_FIELDS` sin el estado | Una edición simultánea desharía una baja | Dejarlo: una persona dada de baja volvería al directorio sin que nadie lo decidiera |
