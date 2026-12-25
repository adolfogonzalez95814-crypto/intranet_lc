# Data Model: Autorización (004)

Modelo de `docs/PERMISOS.md` §2; decisiones en [research.md](research.md). Todo vive en
`apps/authz`. La cuenta (`accounts.User`) y el empleado no cambian de tabla.

## authz.Permission (`db_table = "permissions"`)

| Campo | Tipo | Reglas |
|---|---|---|
| `code` | `CharField(64, unique)` | código del catálogo (`employees.view`) |
| `description` | `CharField(255)` | la del catálogo |

`verbose_name` "permiso"/"permisos"; orden por `code`. Solo la escriben la migración inicial y
`sync_permissions` (FR-004, FR-024). Los alcances válidos **no** se guardan: salen del catálogo.

## authz.Role (`db_table = "roles"`)

| Campo | Tipo | Reglas |
|---|---|---|
| `name` | `CharField(100)` | obligatorio; sin espacios de los extremos; único sin mayúsculas (`UniqueConstraint(Lower("name"))` + `clean()`), como `Department.name` |
| `description` | `CharField(255, blank)` | |
| `system_key` | `CharField(16, null, blank, unique, editable=False)` | `"base"` (Empleado), `"it"` (TI) o `NULL` (los demás) |

`system_key` identifica a los dos roles de sistema sin comparar su nombre, como pide
`docs/PERMISOS.md` §2. `is_system` es una propiedad (`system_key is not None`), no una columna
([research R1](research.md#r1-cómo-reconoce-el-código-los-roles-de-sistema)).

Orden por `name`. Borrar: solo roles que no son de sistema y sin usuarios (`PROTECT` desde
`UserRole.role`).

## authz.RolePermission (`db_table = "role_permissions"`)

| Campo | Tipo | Reglas |
|---|---|---|
| `role` | `FK(Role, CASCADE, related_name="role_permissions")` | |
| `permission` | `FK(Permission, CASCADE, related_name="role_permissions")` | al salir un permiso del catálogo, desaparece de todos los roles |
| `scope` | `CharField(16, choices)` | `own` "Propio", `department` "Departamento", `all` "Todos" |

`UniqueConstraint(role, permission)`. `clean()`: el alcance debe estar entre los válidos del permiso
en el catálogo; si no, "El permiso employees.manage solo admite: Todos." junto al campo (FR-002).

## authz.UserRole (`db_table = "user_roles"`)

| Campo | Tipo | Reglas |
|---|---|---|
| `user` | `FK(accounts.User, CASCADE, related_name="user_roles")` | |
| `role` | `FK(Role, PROTECT, related_name="user_roles")` | |

`UniqueConstraint(user, role)`. Única vía de escritura: `authz.services.set_user_roles`.

## accounts.User (no cambia de tabla)

- `is_staff` e `is_superuser` pasan a ser **derivados**: valen `True` los dos si la cuenta tiene el
  rol con `system_key = "it"` y `False` los dos si no. Solo los escribe `set_user_roles` (R2).
- `User.save()` no escribe `is_active`, `is_staff` ni `is_superuser` de una cuenta que ya existe,
  salvo que se pidan con `update_fields`: los formularios de contraseña de Django guardan la cuenta
  entera, con datos leídos antes, y devolverían un acceso recién retirado (T418). Si alguien cambió
  uno de esos campos y no lo nombra, da error en lugar de callarlo.
- `groups` y `user_permissions` siguen existiendo por herencia de Django, pero no se muestran ni se
  usan (FR-005).
- Atributos de la petición, no guardados (R4): `perms` (`{código: alcance}`), `role_label`,
  `employee_id` y `department_id`.

## Catálogo (`apps/authz/permissions.py`)

| Código | Alcances válidos |
|---|---|
| `employees.view` | own, department, all |
| `employees.manage` | all |
| `documents.view` | own, department, all |
| `documents.manage` | department, all |
| `module.rh.access` | all |
| `users.view` | all |

Descripciones: las de `docs/PERMISOS.md` §3. Roles y alcances iniciales: la matriz de FR-003.

## Recursos y reglas

| Recurso | Modelo | Dueño | Departamento |
|---|---|---|---|
| `employee` | `employees.Employee` | `user_id` | `department_id` |

| Regla | Tipo | Aplica a | Condición |
|---|---|---|---|
| C4 | concesión | `employees.view` sobre `employee` | `resource.manager_id == user.employee_id` (y no nulo) |
| B2 | bloqueo en la consola | roles de un usuario | `actor == user` y los roles cambian |

`BLOCK_RULES` queda vacía: B1 y B3 entran con vacaciones y tickets (FR-010).

## Transiciones

| Operación | Efecto |
|---|---|
| Alta en la consola | cuenta + rol base, juntos o ninguno |
| Asignar TI | `is_staff = is_superuser = True` en la misma transacción |
| Quitar TI | ambas a `False`; el siguiente clic en `/admin` va a su acceso |
| Desactivar | conserva sus roles; `authorize()` niega todo (paso 1) |
| Reactivar | sus roles vuelven a valer |
| Borrar una cuenta | no existe (FR-034) |

## Migraciones

1. `authz.0001_initial`: las cuatro tablas. Depende de `accounts.0005` y `employees.0001`.
2. `authz.0002_initial_roles` (`RunPython`): los 6 permisos, los 4 roles y la matriz de FR-003, con
   los valores escritos en la propia migración.
3. `authz.0003_assign_roles` (`RunPython`): rol base a todas las cuentas; rol TI a las que cumplen
   `is_active`, `is_staff` e `is_superuser`; quita las marcas a las demás que tengan alguna e
   imprime sus nombres de usuario. No registra auditoría (FR-018).

Detalle y reversa en [research R7](research.md#r7-migración-de-datos).

## Auditoría

Vía `log_event()`, con el formato de la 003 (`values` en altas y borrados, `changes` en ediciones).

| Acción | Entidad | Cuándo | `data` |
|---|---|---|---|
| `users.create` | `user` | alta en la consola | `values`: `username`, `employee`, **`roles`** |
| `users.update` | `user` | cambia el nombre de usuario, el empleado, **los roles** o **el estado** | `changes` de `username`, `employee`, `roles`, `is_active` |
| `users.reset_password` | `user` | TI escribe la contraseña de una cuenta en la consola, o la deja sin contraseña | `mode`: `manual` o `disabled` (la acción "Restablecer contraseña" sigue sin `data`) |
| `roles.create` | `role` | alta de un rol | `values`: `name`, `description`, `permissions` |
| `roles.update` | `role` | cambia el nombre, la descripción o los permisos | `changes` de esos campos |
| `roles.delete` | `role` | borrado de un rol | `values` que tenía |
| *código del permiso que faltó* | tipo de recurso, o `endpoint` | escritura denegada en la intranet; `result = "DENY"` | `permission`, `method`, `path` |

- `roles` es la lista ordenada de nombres: `["Empleado", "Jefe"]`.
- `permissions` es `{"employees.view": "department"}`; un cambio de alcance guarda el mapa anterior y
  el nuevo.
- En un `DENY`, `entity_id` es la clave del registro si lo hay; si no, `entity = "endpoint"` y
  `entity_id` es el nombre de la ruta. Nunca se guardan los datos enviados.
