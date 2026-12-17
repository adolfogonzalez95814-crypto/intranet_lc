# Implementation Plan: Organización (departamentos, sucursales y empleados)

**Branch**: `003-organizacion` | **Date**: 2026-12-17 | **Spec**: [spec.md](spec.md)

**Input**: `specs/003-organizacion/spec.md`

## Summary

Dos apps nuevas según `docs/ARQUITECTURA.md` §3: `apps/org` (`Department`, `Branch`) y
`apps/employees` (`Employee`, con `user` uno a uno opcional), administradas solo en `/admin` y con
cada alta y edición auditada por `log_event()` desde `services.py`, dentro de la misma transacción.
`accounts.User` pasa de `USERNAME_FIELD = "email"` a un `username` único en minúsculas, sin correo
propio, con una migración de tres pasos (agregar → rellenar → endurecer) que asigna a cada cuenta la
parte antes de la @ de su correo y guarda el correo viejo en `legacy_email` (solo lectura). Un
backend propio (`UsernameOrEmailBackend`) deja entrar con el nombre de usuario o con el correo del
empleado vinculado; el formulario de acceso pasa a "Usuario o correo" con el mensaje genérico
"Usuario o contraseña incorrectos". `seed_dev` crea organización y empleados de prueba. Decisiones
en [research.md](research.md); modelos en [data-model.md](data-model.md).

**Riesgo alto** (spec, supuestos): toca autenticación (`PERMISOS`/seguridad, ítem 2), migra datos
guardados de cuentas (ítem 1) y cambia el contrato de acceso de la 002 (ítem 3). Ver
"Verificación y riesgo" abajo.

## Technical Context

**Language/Version**: Python 3.13 · Django 5.2 LTS (fijo)
**Primary Dependencies**: las de la 002; **ninguna nueva** (los tests de migración usan `MigrationExecutor` de Django, no `django-test-migrations`)
**Storage**: MySQL 8.4. Modelos nuevos: `org.Department`, `org.Branch`, `employees.Employee`; cambia `accounts.User` (→ [data-model.md](data-model.md)); `private_media/`: no
**Testing**: pytest-django; cobertura ≥ 80 %; tests de migración ida y vuelta; `ui-verifier` solo sobre la pantalla de acceso (historia 5)
**Target Platform**: Docker Compose en NAS (~4 GB RAM) + MySQL en Windows Server (fijo)
**Project Type**: Monolito web Django con plantillas en servidor (fijo)
**Apps afectadas**: `apps/org` (nueva), `apps/employees` (nueva), `apps/accounts` (modelo, migraciones, backend, selectors, services, forms, admin, `seed_dev`), `apps/audit` (ayudantes de cambios; búsqueda del admin por `user__username`), `config/settings/base.py`, `templates/partials/_sidebar.html`, `templates/accounts/login.html` (solo si el widget no basta)
**Permisos**: ninguno del catálogo (§3); consola por `is_staff`, como en la 002
**Constraints**: sin dependencias nuevas; sin JavaScript propio; sin pantallas nuevas en la intranet; la migración de cuentas MUST ser reversible y no perder datos

| URL | Método | Acceso | Plantilla / respuesta |
|---|---|---|---|
| `/cuenta/login/` (`accounts:login`) | GET, POST | público (sin cambio) | `accounts/login.html`; campo "Usuario o correo" tipo texto |
| `/admin/login/` | GET, POST | público | nativa; acepta usuario o correo por el mismo backend (FR-024) |
| `/admin/org/department/…` | — | `is_staff` | consola nativa "Departamentos" |
| `/admin/org/branch/…` | — | `is_staff` | consola nativa "Sucursales" |
| `/admin/employees/employee/…` | — | `is_staff` | consola nativa "Empleados" (sin borrar) |
| `/admin/accounts/user/…` | — | `is_staff` | alta y edición con "Nombre de usuario" y "Empleado"; sin correo |

Sin `contracts/`: no hay API ni rutas propias nuevas; la tabla las sustituye.

## Constitution Check

| Artículo | Resultado |
|---|---|
| I Spec primero | Cumple: spec 003 aclarada (P22, P12) y corregida en este commit (mensaje genérico, criterio visual 2 y FR-035). |
| II TDD | Cumple: cada tarea de `tasks.md` pone su test en rojo antes; la migración se prueba con datos de la 002 ida y vuelta antes de escribirla. |
| III Stack fijo / JS | Cumple: sin dependencias ni JS propio. |
| IV Permisos | N/A en lógica de negocio: no hay vistas de negocio nuevas; `is_staff` solo da la consola (PERMISOS §2). El backend de autenticación no lee `is_staff`/`is_superuser`; los permisos de admin siguen por `ModelBackend` heredado. No toca `apps/authz` (no existe aún). |
| V Capas | Cumple: lecturas en `selectors.py` (`accounts`, `employees`, `org`), escrituras y `log_event()` en `services.py`; el admin y el backend solo delegan. Las reglas de validación (ciclo de jefes, sucursal inactiva, unicidad) viven en `clean()` del modelo para que las use también la 005. |
| VI Interfaz | Cumple: solo cambia texto y tipo del campo de acceso; `data-ui` `email-label`/`email-input` se conservan (`design/mockups/README.md` ya anota la diferencia intencional). |
| VII Seguridad | Cumple: mismo mensaje y mismo costo de hash para usuario inexistente, correo sin cuenta, clave mala y cuenta inactiva (sin enumeración); la contraseña inicial sigue fuera de auditoría y logs. |
| VIII Auditoría | Cumple: acciones nuevas en PERMISOS §10 (`departments.*`, `branches.*`, `employees.*`, `users.create`, `users.update`) vía `log_event()` en servicios, en la misma transacción; guardar sin cambios no registra. |
| IX Convenciones | Cumple. |
| X Terminado | Planeado: ruff, cobertura, `ui-verifier` sobre el acceso y captura reemplazada en `specs/002-autenticacion/capturas/`. |

Re-evaluación tras el diseño (Fase 1): sin violaciones. Complejidad añadida y justificada: un
backend de autenticación propio (Django no permite dos identificadores) y la migración en tres
pasos (MySQL no hace transaccional el DDL).

## Project Structure

### Documentation (this feature)

```text
specs/003-organizacion/
├── spec.md  plan.md  research.md  data-model.md  quickstart.md  tasks.md (siguiente fase)
└── checklists/
```

### Source Code (repository root)

```text
apps/org/          __init__ apps models selectors services admin migrations/0001_initial tests/
apps/employees/    __init__ apps models selectors services admin migrations/0001_initial tests/
apps/accounts/     models.py (username, legacy_email, sin email; manager por username)
                   migrations/0002_username_add  0003_username_backfill  0004_username_required
                   backends.py (nuevo)  selectors.py (nuevo)  services.py (+create_user, update_user)
                   forms.py (LoginForm; UserAddForm se muda desde admin.py; UserChangeForm con "Empleado")  admin.py
                   management/commands/seed_dev.py  tests/
apps/audit/        services.py (+audit_values, audit_changes: formato de data-model § Auditoría)  admin.py (búsqueda)
config/settings/   base.py (INSTALLED_APPS + org, employees; AUTHENTICATION_BACKENDS)
templates/         partials/_sidebar.html (default:user.username)
docs/              PERMISOS.md §10 (códigos)  ARQUITECTURA.md §7/§11 (estado real)
CONTEXTO_PROYECTO.md (decisión 17 sustituida, 003 cerrada)  README.md (seed_dev con usuarios)
```

**Structure Decision**: `org` y `employees` separadas como dice `docs/ARQUITECTURA.md` §3;
`employees` depende de `org` y de `accounts`; `accounts` solo importa `employees.selectors` dentro
de funciones (backend y admin) para no crear importación circular en la carga de modelos.

## Decisiones de diseño clave

- **User** ([research R1–R3](research.md)): `username` `CharField(150, unique)` normalizado
  (`strip().lower()`) en `save()` y en el manager; validador `^[a-z0-9._+-]+\Z` (ASCII: sin "@",
  sin espacios, sin acentos que la intercalación `ai_ci` de MySQL igualaría). `email = None`;
  `legacy_email` (`EmailField`, en blanco, no editable) guarda el correo de la 002 solo como
  historia y para que TI identifique a quién vincular. `USERNAME_FIELD = "username"`,
  `REQUIRED_FIELDS = []`, `EMAIL_FIELD` sin uso. `clean()` se redefine porque el de `AbstractUser`
  normaliza `email`. `NormalizedEmailField` se conserva en `accounts.models` (la migración 0001 lo
  importa) y lo reutiliza `Employee.email`.
- **Migración de cuentas** ([R2](research.md)): 0002 agrega `username` nulo, `legacy_email` y quita
  `unique` a `email`; 0003 (`RunPython`, atómica) recorre las cuentas por `date_joined, id`, asigna
  la parte antes de la @ en minúsculas, quita caracteres no permitidos, recorta para el sufijo, y
  agrega `2`, `3`… si ya está tomada; copia `email` a `legacy_email`; inversa: copia de vuelta y
  vacía `username`. 0004 hace `username` obligatorio y único y quita `email`. Así la reversa
  (`migrate accounts 0001`) restaura los correos y su unicidad. No escribe auditoría (FR-033).
- **Acceso** ([R4](research.md)): `AUTHENTICATION_BACKENDS = ["apps.accounts.backends.UsernameOrEmailBackend"]`
  (subclase de `ModelBackend`, conserva `has_perm` del admin). Normaliza el identificador; si
  contiene "@" busca por `employee__email`, si no por `username` (selector
  `accounts.selectors.user_for_login`); sin cuenta corre el hasher igual que `ModelBackend` (mismo
  tiempo); exige `user_can_authenticate` (activa). El admin usa el mismo backend.
- **LoginForm**: `username = CharField(label="Usuario o correo", max_length=254)` con `TextInput`,
  `autocomplete="username"`, mismos `data-ui` y clases; `GENERIC_LOGIN_ERROR = "Usuario o
  contraseña incorrectos"`. El ícono y el subtítulo de la 002 no cambian (criterio visual 1).
- **Org** ([R5](research.md)): `name` se guarda sin espacios de los extremos; unicidad sin
  mayúsculas con `UniqueConstraint(Lower("name"))` y además `clean()` del modelo, para que el admin
  muestre el error junto al campo (criterio 5). `Employee.department`/`branch` con `PROTECT`: el
  admin muestra su página nativa "no se puede eliminar…" (criterio 6). `BranchAdmin` con filtro de
  estado; ningún estado en departamentos (FR-004).
- **Employee** ([R6](research.md)): `clean()` rechaza jefe propio y ciclos (recorre la cadena de
  jefes con un selector) y una sucursal inactiva cuando la sucursal cambia; el correo se normaliza
  y es único (mensaje "Ese correo ya pertenece a otro empleado."). Admin: `is_active` de solo
  lectura, `has_delete_permission → False` (sin acción en lote), `autocomplete_fields = ["manager"]`,
  sucursales ofrecidas = activas + la actual, `list_select_related`, búsqueda por nombre, apellidos,
  número y correo (sucursales desde `org.selectors.assignable_branches`), filtros por departamento,
  sucursal, estado y un `SimpleListFilter` "Jefe directo"
  que solo lista empleados con subordinados (no 2,000 opciones).
- **Usuario ↔ empleado** ([R7](research.md)): el vínculo vive en `Employee.user` (`OneToOne`,
  `SET_NULL`, `related_name="employee"`). Los formularios de usuario del admin agregan un campo no
  de modelo "Empleado" (`ModelChoiceField`, opcional) con el selector
  `employees.selectors.linkable_employees(user)` (sin usuario + el actual). `UserAdmin.save_model`
  delega en `accounts.services.create_user(actor, …)` (genera la clave, vincula, audita, devuelve la
  clave para el aviso de una sola vez) y `update_user(actor, user, employee)`. `list_display`:
  usuario, nombre, empleado, correo de acceso, TI, activo; búsqueda por usuario, nombres, correo del
  empleado y `legacy_email`.
- **Auditoría** ([R8](research.md)): un evento por guardado con cambios; `data` = `{"values": {...}}`
  en altas y `{"changes": {campo: {"old": …, "new": …}}}` en ediciones; las FK como
  `{"id": pk, "label": str(obj)}` o `null`, fechas ISO. El valor anterior se lee de la BD con
  `select_for_update()` dentro de `transaction.atomic()` del servicio (además del atómico del
  admin). Códigos y campos auditados en [data-model.md](data-model.md#auditoría).
- **Índices** ([R9](research.md)): únicos en `employee_number`, `email`, `user`; índices de FK
  (`department`, `branch`, `manager`) automáticos en MySQL; `Index(is_active)` y
  `Index(last_name, first_name)` (orden del listado). Búsqueda por texto con `icontains`: con 2,000
  filas basta; SC-006 se mide en el quickstart.
- **Barra lateral**: `{{ user.get_full_name|default:user.username }}`.
- **seed_dev**: "Sistemas" (recibe tickets) y "Recursos Humanos"; "Matriz" y "Monterrey";
  empleados `E-0001` TI (`ti@dev.local`, Sistemas, Matriz) y `E-0002` (`empleado@dev.local`,
  Recursos Humanos, Monterrey, jefe `E-0001`); usuarios `ti` (staff + superuser) y `empleado`
  vinculados; todo con `get_or_create` por clave natural; una BD de la 002 migrada ya trae `ti` y
  `empleado` (la migración los nombra así) y el comando solo los vincula.
- **Tests de la 002 que cambian** (SC-008): `test_login.py` (etiqueta, normalización, ids del
  mensaje genérico, "correo mal formado" se borra), `test_models.py` (forma del modelo, unicidad
  pasa a `username`), `test_admin.py` (alta y listado por usuario), `test_commands.py`
  (`createsuperuser` pide usuario), `test_layout_auth.py` (respaldo de la barra = usuario).
- **Docs al cerrar**: PERMISOS §10 con los códigos; ARQUITECTURA §7, §11.1 y §11.2 al estado real;
  decisión 17 de `CONTEXTO_PROYECTO.md` marcada como sustituida; fila 003 cerrada.

## Verificación y riesgo

- **Risk: ítems 1, 2 y 3** (migración de cuentas guardadas; autenticación; contrato de acceso de la
  002). Cada uno va en su propio commit para revisión nativa aparte: (a) modelo y migración de
  `User`; (b) backend + formulario de acceso; (c) admin de usuarios con vínculo y auditoría.
- Verificación independiente (`gentle-ai-verify`) de esos tres commits contra FR-014 a FR-026 y
  SC-005, SC-008, SC-009, más revisión nativa con lentes risk y reliability.
- La migración se prueba ida (0001 → 0004) y vuelta (0004 → 0001) con cuentas de la 002 (activas,
  inactivas, TI, choques de nombre) y se ensaya en una copia local antes de desplegar; el despliegue
  exige respaldo previo de MySQL (lo hace el usuario; ver [quickstart](quickstart.md)).

## Complexity Tracking

| Añadido | Por qué hace falta | Alternativa más simple descartada |
|---|---|---|
| Backend de autenticación propio | `ModelBackend` solo busca por `USERNAME_FIELD`; FR-022 pide usuario o correo del empleado | Guardar el correo en `User` y sincronizarlo: duplica el dato y P22 lo descartó |
| Migración en tres archivos | MySQL no hace transaccional el DDL; separar el relleno permite reintentar y revertir sin perder correos | Una sola migración: si falla a medias deja la tabla en un estado intermedio |
