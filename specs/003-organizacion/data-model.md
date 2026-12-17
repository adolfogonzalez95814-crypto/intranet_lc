# Data Model: Organización (003)

Campos según `docs/ARQUITECTURA.md` §11.2 y la spec; decisiones en [research.md](research.md).

## org.Department (`db_table = "departments"`)

| Campo | Tipo | Reglas |
|---|---|---|
| `name` | `CharField(100)` | obligatorio; sin espacios de los extremos; único sin mayúsculas (`UniqueConstraint(Lower("name"))` + `clean()`) |
| `receives_tickets` | `BooleanField(default=False)` | "Recibe tickets" |

`verbose_name` "departamento"/"departamentos"; orden por `name`. Sin estado ni jerarquía (FR-004).
Borrar: permitido solo sin empleados (`PROTECT` desde `Employee.department`).

## org.Branch (`db_table = "branches"`)

| Campo | Tipo | Reglas |
|---|---|---|
| `name` | `CharField(100)` | igual que `Department.name` |
| `is_active` | `BooleanField(default=True)` | "Activa"; editable por TI |

`verbose_name` "sucursal"/"sucursales"; orden por `name`. Borrar: solo sin empleados (`PROTECT`).

## employees.Employee (`db_table = "employees"`)

| Campo | Tipo | Reglas |
|---|---|---|
| `user` | `OneToOneField(accounts.User, null, blank, SET_NULL, related_name="employee")` | vínculo; solo se edita desde el usuario (FR-016) |
| `employee_number` | `CharField(20, unique)` | obligatorio; sin espacios de los extremos |
| `first_name` | `CharField(100)` | obligatorio |
| `last_name` | `CharField(100)` | obligatorio |
| `position` | `CharField(100)` | obligatorio |
| `email` | `NormalizedEmailField("correo empresarial", unique)` | `strip().lower()`; "Ese correo ya pertenece a otro empleado." |
| `phone` | `CharField(30)` | obligatorio |
| `birth_date` | `DateField` | obligatorio |
| `hire_date` | `DateField` | obligatorio |
| `department` | `ForeignKey(org.Department, null, blank, PROTECT)` | opcional |
| `branch` | `ForeignKey(org.Branch, null, blank, PROTECT)` | opcional; al cambiarla no puede ser inactiva |
| `manager` | `ForeignKey("self", null, blank, SET_NULL, related_name="subordinates")` | ≠ sí mismo; sin ciclos |
| `is_active` | `BooleanField(default=True)` | solo lectura en la consola (FR-013) |

Índices: `Index(["is_active"])`, `Index(["last_name", "first_name"])` (+ únicos y FK).
`verbose_name` "empleado"/"empleados"; orden por `last_name, first_name`; `__str__` =
"Apellidos, Nombre (número)". Sin borrado desde la consola (FR-011).

Estados: `is_active` nace `True`; en la 003 no hay transiciones (bajas y reactivaciones: 005).

## accounts.User (`db_table = "users"`, cambia)

| Campo | Antes (002) | Después (003) |
|---|---|---|
| `username` | no existía (`None`) | `CharField(150, unique)`, minúsculas, `^[a-z0-9._+-]+\Z` |
| `email` | `NormalizedEmailField(unique)`, identificador | se elimina (`email = None`) |
| `legacy_email` | — | `EmailField(blank, default="", editable=False)`: correo de la 002, solo historia, no da acceso |
| `USERNAME_FIELD` | `"email"` | `"username"` |
| `first_name`, `last_name`, `password`, `is_active`, `is_staff`, `is_superuser`, `date_joined`, `last_login` | sin cambio | sin cambio |

Derivados (no se guardan): `login_email` = `employee.email` si hay vínculo; departamento y jefe se
leen de `user.employee` (FR-020).

Migraciones: `0002_username_add` → `0003_username_backfill` → `0004_username_required`
(detalle en [research R2](research.md#r2-migración-de-las-cuentas-de-la-002)).
`employees.0001_initial` depende de `accounts.0004` y `org.0001`.

## Auditoría

Eventos en `audit.AuditLog` vía `log_event(actor, action, entity, entity_id, "ALLOW", data)`:

| Acción | Entidad | Cuándo | Campos en `data` |
|---|---|---|---|
| `departments.create` | `department` | alta | `values`: `name`, `receives_tickets` |
| `departments.update` | `department` | edición con cambios | `changes` de esos campos |
| `branches.create` | `branch` | alta | `values`: `name`, `is_active` |
| `branches.update` | `branch` | edición con cambios | `changes` de esos campos |
| `employees.create` | `employee` | alta | `values`: todos los campos salvo `user` |
| `employees.update` | `employee` | edición con cambios | `changes` de los campos cambiados (siempre incluye `department`, `branch`, `manager`, `email` si cambian) |
| `users.create` | `user` | alta en la consola | `values`: `username`, `employee` |
| `users.update` | `user` | cambia `username` o `employee` | `changes` de `username` y/o `employee` (`null` = sin empleado) |

Formato: `{"values": {campo: valor}}` o `{"changes": {campo: {"old": valor, "new": valor}}}`;
FK como `{"id": pk, "label": "Sistemas"}` o `null`; fechas en ISO 8601. La migración de cuentas no
registra eventos (FR-033).
