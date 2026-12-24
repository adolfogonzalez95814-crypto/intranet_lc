# Implementation Plan: Autorización (roles y permisos)

**Branch**: `004-autorizacion` | **Date**: 2026-12-24 | **Spec**: [spec.md](spec.md)

**Input**: `specs/004-autorizacion/spec.md`

## Summary

App nueva `apps/authz` según `docs/PERMISOS.md` §9: catálogo en código, cuatro tablas (permisos,
roles, permisos de rol y roles de usuario), una sola función de decisión (`authorize()`) y su
equivalente para listados (`scope_filter()`), alimentadas por las mismas reglas. Un middleware
calcula los permisos en cada petición y registra las escrituras denegadas. El rol TI pasa a ser la
única llave de `/admin`: `is_staff` e `is_superuser` se derivan de él. La edición de usuarios gana
casillas de roles, y pierde grupos, permisos sueltos, marcas y borrado. Una migración carga los roles
y se los asigna a las cuentas que ya existen. Decisiones en [research.md](research.md); tablas y
auditoría en [data-model.md](data-model.md).

**Riesgo alto**: define la seguridad de toda la intranet (ítem 2), migra cuentas guardadas (ítem 1) y
cambia quién entra a la consola (ítem 3). Ver "Verificación y riesgo".

## Technical Context

**Language/Version**: Python 3.13 · Django 5.2 LTS (fijo)
**Primary Dependencies**: Django, HTMX, Bootstrap 5.3 (fijo). Nuevas: **ninguna**
**Storage**: MySQL 8.4 (fijo). Modelos nuevos: `authz.Permission`, `Role`, `RolePermission`, `UserRole` (→ [data-model.md](data-model.md)); `private_media/`: no
**Testing**: pytest-django; `apps/authz` al 100 % (constitución, art. X), resto ≥ 80 %; tests de migración ida y vuelta; `ui-verifier` sobre la barra lateral (historia 5)
**Target Platform**: Docker Compose en NAS (~4 GB RAM) + MySQL en Windows Server (fijo)
**Project Type**: Monolito web Django con plantillas en servidor (fijo)
**Apps afectadas**: `apps/authz` (nueva); `apps/accounts` (manager, services, forms, admin, `seed_dev`); `apps/core` (`require_safe` en sus vistas); `config/settings/base.py`; `templates/partials/_sidebar.html`
**Permisos**: crea los seis de FR-001; ninguna pantalla los usa todavía
**Constraints**: sin dependencias ni JavaScript nuevos; `authorize()` nunca lee `is_staff`, `is_superuser` ni el nombre de un rol; dos consultas más por petición como máximo (SC-009)

**Rutas nuevas**: ninguna en la intranet. En la consola:

| URL | Acceso | Qué cambia |
|---|---|---|
| `/admin/authz/role/…` | rol TI | nueva: roles con sus permisos |
| `/admin/authz/permission/…` | rol TI | nueva: catálogo, solo consulta |
| `/admin/accounts/user/…` | rol TI | roles con casillas, filtro por rol, sin borrar |
| `/admin/auth/group/…` | — | desaparece |

## Constitution Check

| Artículo | Resultado |
|---|---|
| I Spec primero | Cumple: spec 004 aprobada. El plan ajusta un escenario (historia 4, escenario 2; [R3](research.md)) en el mismo commit. |
| II TDD | Cumple: cada tarea pone su test en rojo antes. La tabla de decisión de §12 se escribe completa antes que `authorize()`. |
| III Stack y simplicidad | Cumple: sin dependencias ni JS. El menú sigue en la plantilla, sin registro de módulos ([R11](research.md)). |
| IV Permisos | Cumple: es la implementación de la puerta única. `authorize()` no lee marcas, grupos ni nombres de rol. Revisión independiente obligatoria (abajo). |
| V Capas | Cumple: escrituras en `services.py` (`authz` y `accounts`), lecturas en `selectors.py` y `loader.py`; el admin solo delega ([R8](research.md)). |
| VI Interfaz | Cumple: sin colores ni estilos nuevos; `data-ui` sin cambios; `{% if_can %}` solo oculta. |
| VII Seguridad | Cumple y mejora: hoy cualquiera con permiso para editar usuarios en la consola puede marcarse como superusuario; esas casillas desaparecen. |
| VIII Auditoría | Cumple: acciones nuevas en `docs/PERMISOS.md` §10 vía `log_event()` dentro de los `services`, también las denegaciones (`log_denied`); cambio y registro juntos o ninguno. |
| IX Convenciones | Cumple. |
| X Terminado | Planeado: ruff, cobertura al 100 % en `authz`, `ui-verifier` y capturas en `specs/004-autorizacion/capturas/`. |

Re-evaluación tras el diseño (fase 1): sin violaciones. Lo añadido se justifica en Complexity
Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/004-autorizacion/
├── spec.md  plan.md  research.md  data-model.md  quickstart.md  tasks.md (siguiente fase)
├── checklists/
└── capturas/            # al cerrar la historia 5
```

### Source Code (repository root)

```text
apps/authz/        permissions.py (catálogo)  resources.py  rules.py
                   loader.py (load_access)  authorize.py (authorize, require, AccessDenied)
                   scope_filter.py  decorators.py (@require_perm)  middleware.py
                   models.py  selectors.py  services.py  admin.py  apps.py
                   templatetags/authz.py ({% if_can %})
                   management/commands/sync_permissions.py
                   migrations/0001_initial  0002_initial_roles  0003_assign_roles
                   tests/
apps/accounts/     models.py (create_superuser con roles)  services.py (roles, estado, FR-034)
                   forms.py (casillas de roles, sin marcas)  admin.py
                   management/commands/seed_dev.py  tests/
apps/core/         views.py (require_safe)  tests/
config/settings/   base.py (INSTALLED_APPS y MIDDLEWARE)
templates/         partials/_sidebar.html
tests/             test_routes_permissions.py  urls_authz.py (vistas de prueba)
docs/              PERMISOS.md §2, §6, §9, §10   ARQUITECTURA.md §7, §11.3
```

**Structure Decision**: la de `docs/PERMISOS.md` §9.1, más `services.py` y `selectors.py` (capas, art.
V). `authz` importa `employees`; `accounts` importa `authz.services`, y su `models.py` lo hace dentro
del método para no crear un ciclo al cargar.

## Decisiones de diseño clave

- **Catálogo** (`permissions.py`): `PERMISSIONS: dict[str, Perm]`, con `Perm(description, scopes)` y
  los alcances de menor a mayor; `SCOPE_RANK` da el orden. Un código fuera del catálogo se niega y
  deja un error en el registro técnico.
- **`authorize(user, perm, resource=None)`**: los 11 pasos de §5, en ese orden y cada uno con su
  número en el código. Con recurso, evalúa primero `BLOCK_RULES` y luego `GRANT_RULES`
  ([R5](research.md)).
- **`scope_filter(user, perm, "employee")`**: devuelve un `Q` con el alcance, más las concesiones y
  menos los bloqueos. Sin permiso, solo las concesiones, porque §5 las evalúa antes que el alcance;
  con la cuenta inactiva o un código fuera del catálogo, un `Q` que no trae nada. La prueba de
  equivalencia recorre todas las combinaciones de persona, permiso y empleado de un conjunto con dos
  departamentos, jefes cruzados (uno sin rol), una cuenta inactiva y empleados sin cuenta y sin
  departamento.
- **Carga por petición** ([R4](research.md)): `perms`, `role_label`, `employee_id` y `department_id`
  en `request.user`, con dos consultas.
- **Denegar** ([R6](research.md)): `require()` y `@require_perm` lanzan `AccessDenied`; si era una
  escritura, el middleware la registra con `authz.services.log_denied`, y responde la 403 actual.
- **Roles de sistema** ([R1](research.md)): `system_key` en lugar de comparar nombres.
- **Llave de la consola** ([R2](research.md)): `set_user_roles(user, roles)` agrega siempre el rol
  base, reemplaza las asignaciones y deriva `is_staff` e `is_superuser`. Es la única escritura de
  `UserRole` fuera de las migraciones.
- **Cuentas** ([R3](research.md), [R9](research.md)): `create_user` asigna el rol base en la misma
  transacción. `update_user(actor, user, employee, roles)` bloquea ambas cuentas en orden, comprueba
  que quien actúa sigue siendo de TI, aplica B2 y FR-034 y registra un solo `users.update` con todo lo
  que cambió. `UserAdmin.has_delete_permission` devuelve falso siempre.
- **Roles en la consola** ([R8](research.md)): `save_role` y `delete_role` guardan y auditan. TI es de
  solo lectura; Empleado deja editar solo sus permisos. Permisos: solo consulta.
- **Etiqueta del rol** (FR-025): nombres sin el rol base, en orden alfabético y unidos con " · "; solo
  el base → su nombre; ninguno → "Sin rol".
- **Migración** ([R7](research.md)) y **tests que cambian** ([R13](research.md)).

## Verificación y riesgo

- **Risk: ítems 1, 2 y 3.** Cada parte sensible va en su propio commit, para poder revisarla sola:
  (a) tablas, catálogo y `sync_permissions`; (b) `authorize`, `scope_filter`, reglas y middleware;
  (c) rol base, `createsuperuser` y migración de cuentas; (d) roles en la consola y rol TI como llave;
  (e) edición de roles.
- **Revisión independiente** (constitución, art. IV) de (b), (c), (d) y (e) contra FR-006 a FR-023,
  FR-028 a FR-030 y FR-034, con las lentes risk y reliability.
- **Orden obligatorio**: (c) antes que (d), en el mismo despliegue. Si la consola dejara de mostrar
  las marcas antes de migrar, nadie tendría el rol TI.
- **Migración**: se prueba ida y vuelta con cuentas activas, inactivas, de TI y solo de personal, y se
  ensaya en una copia local. En el NAS exige respaldo previo de MySQL (lo hace el usuario; ver
  [quickstart](quickstart.md)).
- **Concurrencia** ([R9](research.md)): se prueba contra MySQL con dos conexiones, no con SQLite.

## Complexity Tracking

| Añadido | Por qué hace falta | Alternativa más simple descartada |
|---|---|---|
| `Role.system_key` | Hay que saber cuál es el rol base y cuál abre la consola | Comparar `name`: lo prohíbe `docs/PERMISOS.md` §13 |
| Reglas con dos caras (`matches` y `query`) | El listado y la decisión deben dar lo mismo (FR-011) | Dos listas de funciones: se desincronizan sin que nadie lo note |
| Registro del `DENY` desde el middleware (`services.log_denied`) | Debe sobrevivir al rollback de la operación (FR-028) | `log_event` dentro del servicio: se pierde con la transacción |
| Bloqueo ordenado de dos cuentas al guardar roles | Dos personas de TI podrían quitarse el rol a la vez y dejar la consola sin nadie | Contar cuántas quedan: no evita la carrera |
