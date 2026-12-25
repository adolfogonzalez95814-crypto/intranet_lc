# Data Model: Directorio de empleados (005)

**No hay tablas ni columnas nuevas.** Cambian las reglas de `Employee`, dos permisos del rol base (una
migración de datos) y las acciones de auditoría. Decisiones en [research.md](research.md).

## employees.Employee (ya existe)

| Campo | Cambio en la 005 |
|---|---|
| `birth_date` | `clean()`: no más de 100 años antes de hoy |
| `hire_date` | `clean()`: no más de un año después de hoy, y con 18 años cumplidos ese día |
| `department`, `branch` | siguen opcionales en la tabla y en la consola; obligatorios en el formulario de la intranet |
| `is_active` | empieza a usarse; solo lo escriben la baja y la reactivación |
| los demás | sin cambio: número y correo únicos, sucursal activa, jefe sin ciclos |

Mensajes nuevos, bajo su campo:

| Campo | Mensaje |
|---|---|
| `hire_date` | "La persona debe tener al menos 18 años en su fecha de ingreso." (spec) |
| `hire_date` | "La fecha de ingreso puede ser como máximo dentro de un año." |
| `birth_date` | "La fecha de nacimiento no puede ser de hace más de 100 años." |

Los límites exactos se aceptan: 100 años justos, 18 cumplidos el mismo día y un año justo.

### Estados

| Estado del empleado | Lo ve | Acciones de RH y TI | Su cuenta |
|---|---|---|---|
| Activo (`is_active = True`) | quien tenga `employees.view` a su alcance | Editar, Dar de baja | la administra TI |
| Dado de baja (`is_active = False`) | solo quien tenga además `employees.manage` | Editar, Reactivar | inactiva; TI no puede activarla |

| Transición | Quién | Efecto en la cuenta | Se niega si |
|---|---|---|---|
| Activo → Dado de baja | `employees.manage` | se desactiva si estaba activa | es uno mismo (B4); la cuenta tiene el rol TI y quien actúa no (B5) |
| Dado de baja → Activo | `employees.manage` | ninguno: la activa TI | — |

Repetir una transición ya hecha no escribe ni audita: se informa. La baja conserva los datos, el vínculo
con la cuenta, los roles, los subordinados y la unicidad de número y correo (FR-021, FR-022).

## accounts.User (ya existe)

Sin cambios de tabla. Reglas nuevas en sus servicios ([R5](research.md)):

- No pasa de inactiva a activa si su empleado está dado de baja: "El empleado de esta cuenta está dado de
  baja; reactívalo primero en el directorio."
- No se vincula a un empleado dado de baja.

## authz: rol base (migración `0004_directory_for_everyone`)

| Dato del rol con `system_key = "base"` | Si vale | Queda | Con otro valor o ausente |
|---|---|---|---|
| alcance de `employees.view` | `own` | `all` | no se toca |
| `documents.view` | `own` | se borra | no se toca |
| `description` | la de la 004 | "Rol base de todas las cuentas: ve el directorio de empleados" | no se toca |

La reversa devuelve los valores de la 004 (`employees.view` de `all` a `own`; `documents.view` en `own` si
falta), sin distinguir los ajustes de TI. No toca otros roles ni registra auditoría (`docs/PERMISOS.md` §10).

## Auditoría (`audit_log`)

| Acción | Entidad | Datos | Cuándo |
|---|---|---|---|
| `employees.create` | `employee` | `values` con los datos iniciales | alta (ya existe) |
| `employees.update` | `employee` | `changes` con anterior y nuevo | edición con algún cambio (ya existe) |
| `employees.deactivate` | `employee` | `changes.is_active`: `true` → `false` | baja (nueva) |
| `employees.reactivate` | `employee` | `changes.is_active`: `false` → `true` | reactivación (nueva) |
| `users.update` | `user` | `changes.is_active`: `true` → `false` | baja, solo si la cuenta estaba activa |
| `employees.manage` | `employee` o `endpoint` | `DENY` con permiso, método y ruta | escritura negada (004), también por B4 y B5 |

El cambio y sus registros van en una sola transacción. Quien actúa es la persona de RH o TI.

## Dirección del directorio

`GET /empleados/` guarda en la dirección lo que se está viendo. Un valor inválido se ignora.

| Parámetro | Valores | Inicial |
|---|---|---|
| `q` | texto, hasta 100 caracteres | vacío |
| `sucursal`, `departamento` | id existente | todos |
| `estado` | `activos`, `bajas` (solo con `employees.manage`) | `activos` |
| `mostrar` | 6, 12, 24, 48 | 12 |
| `pagina` | número; si no existe, la última | 1 |
