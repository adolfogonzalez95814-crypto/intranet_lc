# Guía de permisos — Intranet

> Documento de referencia para todo el desarrollo. Si el código y esta guía no coinciden, **se corrige uno de los dos en el mismo commit**. Ningún módulo inventa su propio esquema de permisos.
>
> **Versión 2.3 (2026-12-24).** v2 (2026-11-29): adaptada a Django y a la separación cuenta/expediente. v2.1 (2026-11-30): sucursales, campos de contacto del expediente (el correo es el de acceso) y permiso `users.view` para el catálogo de cuentas. v2.2 (2026-12-17): «empleado» es el registro de la persona y «expediente» sus documentos (spec 007); specs renumeradas por orden de desarrollo. Spec 003 (2026-12-17): la cuenta tiene nombre de usuario y no tiene correo propio; TI la vincula a su empleado en la consola y se entra con el nombre de usuario o el correo del empleado vinculado. v2.3 (2026-12-24, spec 004): cada permiso, rol y regla entra en el código con la spec de su módulo (columna "Desde"); el rol `TI` da y quita el acceso a la consola; las cuentas no se borran; los cambios de roles y de estado de una cuenta van a `audit_log`.

---

## 0. Principios (no negociables)

1. **Denegar por defecto.** Si ninguna regla permite algo, está prohibido.
2. **El código pregunta por permisos, nunca por roles.** Prohibido `if user.role == "admin"`.
3. **El backend decide.** Las plantillas solo ocultan o muestran botones; no protegen nada.
4. **Determinista.** Para el mismo usuario, la misma acción y el mismo registro, la respuesta es siempre la misma. La decisión sigue un algoritmo fijo (sección 5), sin excepciones ocultas.
5. **Catálogo cerrado.** Solo existen los permisos definidos en el código (sección 3). Un permiso que no está en el catálogo no existe.
6. **Solo se suma.** Los roles únicamente otorgan permisos; no existen permisos "negativos" en la base de datos. Las prohibiciones son una lista cerrada en código (sección 6.1).
7. **Una sola puerta.** Toda verificación pasa por la función `authorize()`. No hay chequeos sueltos en vistas.
8. **Admin no es comodín.** `authorize()` nunca evalúa `is_superuser` ni `is_staff`. Esos campos solo controlan el acceso a la consola de TI (`/admin`); el rol `TI` es quien lo da y lo quita (sección 2).

---

## 1. Glosario

| Término | Significado |
|---|---|
| **Permiso** | Una acción concreta sobre un módulo: `tickets.assign`. |
| **Alcance (scope)** | Sobre qué registros aplica el permiso: `own`, `department` o `all`. |
| **Rol** | Paquete con nombre de permisos y sus alcances. Se configura en la BD desde la consola de TI. |
| **Regla de dominio** | Relación que da o quita acceso sin depender de roles (por ejemplo, el solicitante de un ticket siempre lo ve). Lista cerrada en código. |
| **Audiencia** | A quién va dirigido un contenido (curso o anuncio). Es visibilidad, no permiso. |
| **Recurso** | El registro concreto sobre el que se actúa (un ticket, un documento…). |
| **Cuenta** | Registro de `users`: credenciales de acceso (nombre de usuario único y contraseña, sin correo propio). La administra TI, que la vincula a su empleado en la consola. No se borra, solo se desactiva. |
| **Empleado** | Registro de `employees`: datos laborales y de contacto, departamento, sucursal y jefe. Lo mantiene RH. Si tiene cuenta vinculada, su correo también sirve para entrar; sin cuenta, no da acceso. (No confundir con el rol `Empleado`.) |
| **Expediente** | Documentos del empleado (spec 007); no existe sin un empleado. |
| **Consola de TI** | El `/admin` de Django. Solo para personal de TI: entra quien tiene el rol `TI`. |

---

## 2. Modelo de datos

```sql
-- Organización
departments (id, name, receives_tickets BOOL NOT NULL DEFAULT false)  -- true: aparece como destino de tickets
branches    (id, name, is_active BOOL)                                -- sucursal: solo filtra, no da permisos

-- Cuenta (TI)
users (id, username UNIQUE, password, first_name, last_name,   -- sin correo propio (spec 003)
       is_active BOOL, is_staff BOOL, is_superuser BOOL, ...)

-- Empleado (RH)
employees (id,
           user_id NULL UNIQUE      → users.id,   -- lo elige TI en la consola (spec 003)
           employee_number UNIQUE,
           first_name, last_name, position,
           email UNIQUE,            -- correo empresarial; sirve para entrar solo si hay cuenta vinculada
           phone, birth_date,
           department_id NULL       → departments.id,
           branch_id NULL           → branches.id,
           manager_id NULL          → employees.id,
           hire_date, is_active BOOL)

-- Permisos
permissions      (id, code UNIQUE, description)
roles            (id, name UNIQUE, description, system_key NULL UNIQUE)  -- 'base' (Empleado) o 'it' (TI): no se puede borrar
role_permissions (role_id, permission_id, scope ENUM('own','department','all'))
                 UNIQUE (role_id, permission_id)
user_roles       (user_id, role_id)
                 UNIQUE (user_id, role_id)

-- Auditoría
audit_log (id, user_id, action, entity, entity_id, result, data_json, created_at)
```

Reglas de datos:
- `department_id` y `manager_id` **no** están en `users`: salen del empleado vinculado. El usuario actual recibe `department_id` y `employee_id` por petición (sección 9.3). Una cuenta sin empleado vinculado no tiene departamento.
- Un permiso aparece **una sola vez** por rol (restricción única), así que no hay alcances duplicados ni contradictorios dentro de un rol.
- La tabla `permissions` la llenan **solo** la migración inicial de la 004 y `sync_permissions`, que sale del catálogo en código. No se edita a mano.
- Toda cuenta, activa o inactiva, tiene el rol base `Empleado`. La consola de TI lo asigna al crear la cuenta y no permite quitarlo.
- `Empleado` y `TI` son los roles de sistema: no se borran ni se renombran. El código los reconoce por `system_key`, nunca por su nombre, y solo para administrar roles y para escribir el rol en la barra lateral; `authorize()` y `scope_filter()` no lo leen. Los permisos de `TI` no se editan a mano. Un rol asignado a alguien no se puede borrar.
- El rol `TI` recibe de `sync_permissions` **cada permiso del catálogo con su alcance más amplio**.
- **Solo el personal de TI tiene `is_staff = True`.** El rol `TI` es el único control: asignarlo da acceso a toda la consola y quitarlo lo retira. `is_staff` e `is_superuser` no se editan a mano, y ningún otro rol abre la consola.
- `createsuperuser` crea la cuenta con los roles `Empleado` y `TI`; sin eso, en una instalación nueva nadie podría recibir `TI` (B2).
- Las cuentas **no se borran**, solo se desactivan, para que la auditoría conserve a su autor. Nadie desactiva la suya, así que siempre queda una persona de TI activa.
- **No existe** `user_permissions` (permisos sueltos por usuario). Una excepción se resuelve con un rol. No se usan `Group` ni `Permission` nativos de Django.
- **No existe** herencia de roles. Cada rol lista explícitamente lo que da.
- Un ticket solo puede dirigirse a un departamento con `receives_tickets = true`. El backend lo valida al crear y al reasignar; el formulario solo lista esos departamentos.
- Los roles son **genéricos** (Jefe, Soporte), nunca por departamento ("Jefe de Ventas"). El departamento lo aporta el empleado vinculado al usuario, y el alcance `department` hace el resto.

---

## 3. Catálogo de permisos

Convención: `<modulo>.<accion>`, en minúsculas y en inglés. La columna "Alcances válidos" es una restricción: asignar un alcance que no esté listado es un error de validación (`RolePermission.clean()`). La columna "Desde" dice con qué spec o módulo entra el permiso en el código; hasta entonces no existe para `authorize()` ni para `sync_permissions`.

| Código | Descripción | Alcances válidos | Desde |
|---|---|---|---|
| `employees.view` | Ver empleados | own, department, all | 004 |
| `employees.manage` | Crear, editar y dar de baja empleados; cambiar departamento, sucursal y jefe. No vincula cuentas: eso lo hace TI en la consola (spec 003) | all | 004 |
| `vacations.request` | Solicitar vacaciones | own | Vacaciones |
| `vacations.view` | Ver solicitudes de vacaciones | own, department, all | Vacaciones |
| `vacations.approve` | Aprobar o rechazar solicitudes | department, all | Vacaciones |
| `documents.view` | Ver documentos de empleados | own, department, all | 004 |
| `documents.manage` | Subir y borrar documentos de empleados | department, all | 004 |
| `tickets.create` | Levantar tickets | own | Tickets |
| `tickets.view` | Ver tickets | own, department, all | Tickets |
| `tickets.comment` | Escribir comentarios (no internos) en tickets | own, department, all | Tickets |
| `tickets.assign` | Asignar o reasignar tickets | department, all | Tickets |
| `tickets.update_status` | Cambiar el estado o cerrar tickets | department, all | Tickets |
| `tickets.comment_internal` | Ver y escribir comentarios internos | department, all | Tickets |
| `contents.view` | Ver cursos y anuncios (según su audiencia) | own | Contenidos |
| `contents.publish` | Publicar cursos y anuncios | all | Contenidos |
| `module.<nombre>.access` | Acceso a un módulo especializado (`module.rh.access`, …) | all | 004 (`module.rh.access`) |
| `users.view` | Ver el catálogo de cuentas de acceso en la intranet (solo lectura; crear y configurar se hace en `/admin`) | all | 004 |

Fuera del catálogo (se hacen en la consola de TI, protegidas por `is_staff`): crear, editar y desactivar cuentas, contraseñas, roles y permisos de rol, departamentos, sucursales, temas, y consultar la bitácora.

> **Pendiente (P5):** si el registro del empleado incluye datos sensibles (salario, NSS, CURP, cuenta bancaria, domicilio), se agrega `employees.view_sensitive` (all) solo para RH y TI.

Este catálogo vive en `apps/authz/permissions.py` y es la **única fuente de verdad**. `sync_permissions` llena la BD a partir de él.

---

## 4. Alcances: definición exacta

Orden fijo de amplitud: **`own` < `department` < `all`**.

Cada tipo de recurso declara **un** campo de dueño y **un** campo de departamento (`apps/authz/resources.py`). El alcance se evalúa contra esos campos y contra ningún otro.

| Recurso | Campo dueño (`own`) | Campo departamento (`department`) |
|---|---|---|
| Empleado | `employee.user_id` | `employee.department_id` |
| Solicitud de vacaciones | `request.user_id` | departamento del empleado solicitante |
| Documento | `document.owner_user_id` | departamento del empleado dueño |
| Ticket | `ticket.requester_id` | `ticket.department_id` (área que lo atiende) |

La 004 declara solo Empleado; cada uno de los demás recursos se declara con su módulo (Documento, en la 007).

Evaluación:
- `own` → `recurso.dueño == usuario.id`
- `department` → `recurso.departamento == usuario.department_id` **y** `usuario.department_id` no es NULL. **Incluye** también lo de `own`.
- `all` → siempre verdadero.

Casos borde (definidos para que no haya ambigüedad):
- Un usuario sin empleado vinculado, o con empleado sin departamento, nunca cumple `department`, solo `own` o `all`.
- No hay subdepartamentos: `department` compara igualdad exacta de `department_id`.
- Acciones de creación (`tickets.create`, `vacations.request`) solo usan `own`: siempre se crean a nombre del usuario actual, y el backend ignora cualquier `user_id` que mande el cliente.

---

## 5. Algoritmo de decisión

`authorize(user, permission, resource=None) → bool`

Se evalúa **en este orden exacto**. La primera regla que aplica termina la evaluación.

```
1. Si user no existe o user.is_active = False           → DENY
2. Si permission no está en el catálogo                  → DENY  (y error en logs: bug)
3. Si aplica una REGLA DE BLOQUEO (6.1)                  → DENY
4. Si aplica una REGLA DE CONCESIÓN (6.2)                → ALLOW
5. scope = alcance efectivo de user para permission
   (el más amplio entre todos sus roles; si ninguno lo tiene → no hay)
6. Si no hay scope                                       → DENY
7. Si no hay resource (acción general, p. ej. ver menú)  → ALLOW
8. Si scope = 'all'                                      → ALLOW
9. Si scope = 'department' y coincide el departamento    → ALLOW
10. Si scope ∈ {'own','department'} y user es el dueño   → ALLOW
11. En cualquier otro caso                               → DENY
```

Propiedades garantizadas:
- **Sin dependencia del orden de los roles**: el alcance efectivo es un máximo, y el máximo no cambia si cambias el orden.
- **Sin conflictos**: no hay permisos negativos en la BD; los bloqueos son una lista fija en código y se evalúan antes que todo lo demás.
- **Sin estado oculto**: la decisión depende solo de `user`, de sus roles, de su empleado vinculado, del `permission` y del `resource`.
- **Sin comodín**: `authorize` nunca evalúa `is_superuser` ni `is_staff`. TI puede todo porque su rol tiene todos los permisos, no por una excepción en el código.

---

## 6. Reglas de dominio (lista cerrada)

Agregar o quitar una regla requiere modificar esta sección **y** sus tests en el mismo commit. La columna "Desde" dice con qué spec o módulo entra cada regla; el orden del algoritmo (sección 5) no cambia al agregarlas.

Definición de **jefe directo**: `solicitante.employee.manager.user_id == actor.id`.

### 6.1 Reglas de bloqueo (se evalúan primero)

| ID | Regla | Desde |
|---|---|---|
| B1 | Nadie aprueba ni rechaza **sus propias** vacaciones (`vacations.approve` cuando `request.user_id == user.id`). | Vacaciones |
| B2 | Nadie modifica **sus propios** roles. Se aplica en la consola de TI: al editar la propia cuenta, los roles se ven pero no se pueden cambiar, y el servicio rechaza el cambio aunque se envíe a mano. | 004 |
| B3 | Nadie cambia el estado de un ticket ya `closed` (solo se reabre creando uno nuevo o con un permiso futuro `tickets.reopen`). | Tickets |

### 6.2 Reglas de concesión

| ID | Regla | Desde |
|---|---|---|
| C1 | El **solicitante** de un ticket puede `tickets.view` y `tickets.comment` sobre ese ticket. | Tickets |
| C2 | El **asignado** de un ticket puede `tickets.view` y `tickets.update_status` sobre ese ticket. | Tickets |
| C3 | El **jefe directo** del solicitante puede `vacations.view` y `vacations.approve` sobre la solicitud. | Vacaciones |
| C4 | El **jefe directo** puede `employees.view` sobre el registro de sus subordinados directos. | 004 |

---

## 7. Roles iniciales

Matriz rol × permiso. Celda vacía = no lo tiene. La columna `TI` **la genera `sync_permissions`** (alcance más amplio de cada permiso); no se configura a mano.

| Permiso | Empleado | Jefe | RH | Soporte (área) | Comunicación | TI |
|---|---|---|---|---|---|---|
| employees.view | own | department | all | | | all |
| employees.manage | | | all | | | all |
| vacations.request | own | | | | | own |
| vacations.view | own | department | all | | | all |
| vacations.approve | | department | all | | | all |
| documents.view | own | | all | | | all |
| documents.manage | | | all | | | all |
| tickets.create | own | | | | | own |
| tickets.view | own | | | department | | all |
| tickets.comment | own | | | department | | all |
| tickets.assign | | | | department | | all |
| tickets.update_status | | | | department | | all |
| tickets.comment_internal | | | | department | | all |
| contents.view | own | | | | | own |
| contents.publish | | | | | all | all |
| module.rh.access | | | all | | | all |
| users.view | | | | | | all |

Notas:
- **Desde la 004** existen los roles `Empleado`, `Jefe`, `RH` y `TI`, con las filas `employees.*`, `documents.*`, `module.rh.access` y `users.view`. `Soporte (área)` y `Comunicación` se crean con los módulos de tickets y de contenidos, porque antes estarían vacíos. Las demás filas entran con su módulo.
- Los roles iniciales se cargan una sola vez; después `sync_permissions` no toca los ajustes de TI en ellos, salvo quitarles los permisos que salieron del catálogo.
- Los permisos se **suman**: un jefe de RH tiene `Empleado + Jefe + RH`.
- `Empleado` es el rol base (sección 2) y no se puede quitar.
- `TI` tiene todos los permisos, pero las reglas de bloqueo B1–B3 también le aplican.

---

## 8. Contenido: audiencias

La visibilidad de cursos y anuncios **no** usa alcances. Usa audiencias:

```sql
contents          (id, type, title, file, published_at, expires_at NULL, created_by)
content_audiences (content_id, department_id NULL, role_id NULL)
```

Un usuario ve un contenido si y solo si:
1. Tiene `contents.view`, **y**
2. `published_at <= ahora` y (`expires_at` es NULL o `expires_at > ahora`), **y**
3. Alguna fila de `content_audiences` cumple **cualquiera** de estas condiciones:
   - `department_id` y `role_id` son NULL (es para todos), o
   - `department_id = user.department_id` y `role_id` es NULL, o
   - `role_id` está entre los roles del usuario y `department_id` es NULL, o
   - `department_id = user.department_id` y `role_id` está entre sus roles.

Un contenido sin filas en `content_audiences` **no lo ve nadie** (denegar por defecto). Quien lo publica lo sigue viendo desde la administración gracias a `contents.publish`.

---

## 9. Implementación en código

> Referencia para la spec 004. Al cerrarla, cada bloque de código de esta sección se reemplaza por la ruta del archivo real; el algoritmo (§5) y las reglas (§6) se quedan.

### 9.1 Estructura

```
apps/authz/
  permissions.py      # catálogo (sección 3): códigos + alcances válidos, ordenados de menor a mayor
  resources.py        # campo dueño y campo departamento por recurso (sección 4)
  rules.py            # reglas de bloqueo y concesión (sección 6)
  authorize.py        # algoritmo (sección 5). ÚNICA función de decisión
  scope_filter.py     # traduce alcance → Q() del ORM (listados)
  loader.py           # calcula permisos efectivos del usuario
  middleware.py       # request.user.perms, department_id, employee_id
  decorators.py       # @require_perm para vistas
  templatetags/authz.py   # {% if_can %}
  models.py           # Permission, Role, RolePermission, UserRole
  admin.py            # RoleAdmin con inline RolePermission
  management/commands/sync_permissions.py   # llena permissions y el rol TI desde el catálogo
  tests/test_decision_table.py
```

### 9.2 Catálogo

```python
# apps/authz/permissions.py
from typing import Literal

Scope = Literal["own", "department", "all"]
SCOPE_RANK: dict[str, int] = {"own": 1, "department": 2, "all": 3}

PERMISSIONS: dict[str, tuple[Scope, ...]] = {
    "tickets.view": ("own", "department", "all"),
    "tickets.assign": ("department", "all"),
    # ...
}
```

### 9.3 Permisos efectivos (sin caché)

Se calculan **en cada petición** con una consulta. Un cambio de rol se refleja en el siguiente clic.

```python
# apps/authz/loader.py
def load_permissions(user) -> dict[str, str]:
    rows = RolePermission.objects.filter(role__user_roles__user=user).values_list(
        "permission__code", "scope"
    )
    result = {}
    for code, scope in rows:
        if code not in result or SCOPE_RANK[scope] > SCOPE_RANK[result[code]]:
            result[code] = scope
    return result


# apps/authz/middleware.py
class PermissionsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        u = request.user
        if u.is_authenticated:
            u.perms = load_permissions(u)
            emp = (
                Employee.objects.filter(user_id=u.id)
                .values("id", "department_id", "manager_id")
                .first()
            )
            u.employee_id = emp["id"] if emp else None
            u.department_id = emp["department_id"] if emp else None
        return self.get_response(request)
```

### 9.4 Decisión

```python
# apps/authz/authorize.py
def authorize(user, perm: str, resource=None) -> bool:
    if user is None or not user.is_active:  # 1
        return False
    if perm not in PERMISSIONS:  # 2
        logger.error("Permiso fuera del catálogo: %s", perm)
        return False
    if any(rule(user, perm, resource) for rule in BLOCK_RULES):  # 3
        return False
    if any(rule(user, perm, resource) for rule in GRANT_RULES):  # 4
        return True
    scope = user.perms.get(perm)  # 5
    if scope is None:  # 6
        return False
    if resource is None:  # 7
        return True
    if scope == "all":  # 8
        return True
    owner_id, department_id = describe(resource)  # sección 4
    if (
        scope == "department"
        and user.department_id is not None
        and department_id == user.department_id
    ):  # 9
        return True
    if owner_id == user.id:  # 10
        return True
    return False  # 11
```

### 9.5 Uso en vistas, servicios y listados

```python
# apps/tickets/views.py — verificación general
@require_perm("tickets.assign")
def assign_ticket(request, pk):
    form = AssignForm(request.POST)
    ...
    services.assign_ticket(actor=request.user, ticket_id=pk, **form.cleaned_data)


# apps/tickets/services.py — verificación específica
def assign_ticket(actor, ticket_id, assignee):
    ticket = Ticket.objects.get(pk=ticket_id)
    if not authorize(actor, "tickets.assign", ticket):
        raise PermissionDenied
    with transaction.atomic():
        ...
        log_event(actor, "tickets.assign", ticket)


# apps/tickets/selectors.py — listado: el alcance se convierte en WHERE
def list_tickets(user):
    return Ticket.objects.filter(scope_filter(user, "tickets.view", "ticket")).select_related(
        "requester", "department"
    )
```

- Las vistas **nunca** usan `Model.objects` directamente: lecturas en `selectors`, escrituras en `services`.
- Nunca se traen todos los registros para filtrarlos en memoria.

`scope_filter` **debe** dar el mismo resultado que `authorize` aplicado registro por registro, incluidas las reglas de concesión (por ejemplo, C1: el solicitante ve sus tickets aunque no tenga alcance). Un test lo verifica (sección 12).

### 9.6 Plantillas

- No hay endpoint `GET /me/permissions`: las plantillas usan `request.user.perms`, que ya calcula el middleware.
- `{% if_can "perm" %}` solo oculta o muestra menús y botones; la protección real está en el backend.
- El menú de módulos especializados se arma a partir de los `module.*.access` presentes.

### 9.7 Caché

- **No hay caché de permisos.** Se calculan por petición (sección 9.3), así que no hay nada que invalidar.
- La sesión vive en MySQL y solo guarda el identificador del usuario, nunca sus permisos.

---

## 10. Auditoría

Se registra en `audit_log` (vía `log_event()` dentro de los `services`):
- Aprobaciones y rechazos de vacaciones.
- Altas, bajas y descargas de documentos.
- Cambios de estado y asignaciones de tickets.
- Altas y bajas de empleados, y cambios de departamento o de jefe.
- Altas y ediciones de departamentos y sucursales hechas en la consola de TI (spec 003): `departments.create`, `departments.update`, `branches.create` y `branches.update`.
- Altas y ediciones de empleados hechas en la consola de TI, con sus cambios de departamento, sucursal, jefe y correo (spec 003): `employees.create` y `employees.update`. Se guardan los valores anterior y nuevo; el cambio y su registro se guardan juntos o ninguno.
- Altas de cuentas con su nombre de usuario, cambios de nombre de usuario y el vínculo, cambio o retiro del empleado de una cuenta, hechos por TI en la consola (spec 003): `users.create` y `users.update`. Mismas reglas: valores anterior y nuevo, y el cambio y su registro juntos o ninguno.
- Cambios que dan o quitan acceso, hechos por TI en la consola (spec 004): roles de un usuario y desactivación o reactivación de su cuenta (`users.update`), y alta, edición, borrado y permisos de un rol (`roles.create`, `roles.update` y `roles.delete`). Mismas reglas: valores anterior y nuevo, y el cambio y su registro juntos o ninguno. El registro del alta de una cuenta incluye sus roles iniciales.
- Restablecimiento de contraseñas (`users.reset_password`): con la acción "Restablecer contraseña" o escribiéndola TI en la pantalla de la consola (spec 004). Nunca se guarda la contraseña.
- Toda respuesta `DENY` en endpoints de escritura de la intranet (para detectar errores o abusos), aunque la operación no se guarde. La acción es el código del permiso que faltó y el resultado, `DENY`. No se registran las consultas denegadas ni las visitas sin sesión.

Las migraciones y `sync_permissions` no registran eventos: no los ejecuta una persona de la intranet.

Los cambios hechos en la consola de TI (cuentas, roles, permisos de rol, asignaciones de roles, departamentos, sucursales, empleados) quedan en `django_admin_log`. Departamentos, sucursales y empleados, los roles y sus permisos, y en las cuentas el nombre de usuario, el vínculo con el empleado, los roles y el estado, además, se registran en `audit_log` como se indica arriba (specs 003 y 004).

---

## 11. Checklists

Quién hace qué:
- **TI, en la consola (`/admin`):** crear departamentos y sucursales, crear cuentas con su nombre de usuario y vincularlas a su empleado (solo se ofrecen empleados sin cuenta), asignar roles.
- **RH, en la intranet:** crear empleados; asignar departamento, sucursal y jefe. RH no vincula cuentas: un empleado sin cuenta no puede entrar hasta que TI le crea la cuenta y la vincula (P22, spec 003).

### 11.1 Agregar un departamento

Primero se decide en cuál de estos tres casos cae. Los casos se acumulan: el C incluye los pasos de A (y de B si también atiende tickets).

**A. Departamento normal** (solo usa lo que ya existe). *No requiere código ni cambios en esta guía.*
- [ ] TI crea el registro en `departments` con `receives_tickets = false`.
- [ ] RH asigna el departamento y el jefe en el registro de empleado de cada integrante.
- [ ] TI asigna el rol `Jefe` al responsable o responsables del área. `Empleado` ya está asignado a todos.
- [ ] (Opcional) Crear audiencias de contenido para el nuevo departamento.

**B. Además atiende tickets.** *No requiere código.*
- [ ] TI pone `receives_tickets = true`.
- [ ] TI asigna el rol `Soporte (área)` a quienes atienden. Su alcance `department` limita lo que ven a los tickets de esa área.
- [ ] Verificar que el área aparece en el formulario de tickets y que un usuario de Soporte de otra área **no** ve sus tickets.

**C. Necesita un módulo especializado.** *Requiere código; se siguen los pasos de 11.2.*
- [ ] Crear el permiso `module.<nombre>.access` y los permisos de las acciones del módulo.
- [ ] Crear un rol para el módulo (por ejemplo `Compras`) y asignarlo a quienes lo usan.

Prohibido en todos los casos: crear roles por departamento que dupliquen uno genérico ("Jefe de Compras", "Soporte de Compras").

Dar de baja un departamento: no se borra. Primero RH reasigna sus empleados y se reasignan sus tickets abiertos; TI pone `receives_tickets = false` y lo marca como inactivo (si se necesita, se agrega la columna `is_active` a `departments`). El historial (tickets cerrados, auditoría) conserva la referencia.

### 11.2 Agregar un permiso o un módulo nuevo

- [ ] Agregar el código y sus alcances válidos en `apps/authz/permissions.py`.
- [ ] Actualizar la tabla de la sección 3 de esta guía.
- [ ] Si es un recurso nuevo, declarar su campo dueño y su campo departamento (`resources.py` y sección 4).
- [ ] Ejecutar `sync_permissions` (el rol TI lo recibe automáticamente), asignarlo a los demás roles que correspondan y actualizar la matriz de la sección 7.
- [ ] Proteger las vistas con `@require_perm` y, si hay un registro concreto, con `authorize` en el `service`.
- [ ] Hacer que los listados (`selectors`) usen `scope_filter`.
- [ ] Agregar los casos a la tabla de tests (sección 12).
- [ ] Para un módulo de departamento: crear `module.<nombre>.access` y asignarlo al rol del área.

---

## 12. Tests obligatorios

Tabla de decisión (`apps/authz/tests/test_decision_table.py`). Cada fila es un test automatizado; el resultado esperado no cambia nunca sin un cambio de esta guía. La columna "Desde" dice con qué spec o módulo entra la fila.

| # | Usuario | Acción | Recurso | Esperado | Regla | Desde |
|---|---|---|---|---|---|---|
| 1 | Inactivo con rol TI | employees.view | cualquiera | DENY | paso 1 | 004 |
| 2 | Empleado | `tickets.delete` (no existe) | — | DENY | paso 2 | 004 |
| 3 | Jefe del depto. A | vacations.approve | sus propias vacaciones | DENY | B1 | Vacaciones |
| 4 | Jefe del depto. A | vacations.approve | vacaciones de un empleado del depto. A | ALLOW | C3 / scope | Vacaciones |
| 5 | Jefe del depto. A | vacations.approve | vacaciones de un empleado del depto. B | DENY | paso 11 | Vacaciones |
| 6 | Empleado | tickets.view | ticket que él levantó | ALLOW | C1 | Tickets |
| 7 | Empleado | tickets.view | ticket de otro | DENY | paso 11 | Tickets |
| 8 | Soporte TI | tickets.view | ticket con department_id = TI | ALLOW | paso 9 | Tickets |
| 9 | Soporte TI | tickets.view | ticket con department_id = RH | DENY | paso 11 | Tickets |
| 10 | Soporte TI | tickets.update_status | ticket cerrado de TI | DENY | B3 | Tickets |
| 11 | Usuario sin departamento con scope department | employees.view | registro de otro, también sin departamento | DENY | casos borde §4 | 004 |
| 12 | Empleado + Jefe | employees.view | empleado del depto. | ALLOW | máximo de alcances | 004 |
| 13 | TI (en la consola) | modificar sus propios roles | su propio usuario | Rechazado | B2 (test del admin) | 004 |
| 14 | Empleado | contents.view | anuncio sin audiencias | DENY | §8 | Contenidos |
| 15 | Empleado | tickets.create | ticket dirigido a un depto. con `receives_tickets = false` | Rechazo de validación (400) | §2 | Tickets |
| 16 | Soporte de Compras (depto. recién creado) | tickets.view | ticket con department_id = Compras | ALLOW | paso 9 | Tickets |
| 17 | Soporte de TI | tickets.view | ticket con department_id = Compras | DENY | paso 11 | Tickets |
| 18 | RH (sin rol TI) | users.view | — (catálogo de cuentas) | DENY | paso 6 | 004 |
| 19 | TI | users.view | — (catálogo de cuentas) | ALLOW | paso 7 | 004 |
| 20 | Jefe del depto. A | employees.view | empleado del depto. A | ALLOW | paso 9 | 004 |
| 21 | Jefe del depto. A | employees.view | empleado del depto. B que no le reporta | DENY | paso 11 | 004 |
| 22 | Empleado | employees.view | su propio registro | ALLOW | paso 10 | 004 |
| 23 | Empleado | employees.view | registro de otro que no le reporta | DENY | paso 11 | 004 |
| 24 | Empleado, jefe directo de esa persona | employees.view | subordinado de otro depto. | ALLOW | C4 | 004 |
| 25 | RH | employees.view | empleado de cualquier depto. | ALLOW | paso 8 | 004 |
| 26 | TI, con una regla de bloqueo de ejemplo | employees.view | registro bloqueado | DENY | paso 3 | 004 |

Además:
- **Test de equivalencia**: para un conjunto de datos de prueba, `scope_filter(user, perm)` devuelve exactamente los registros donde `authorize(user, perm, r)` es verdadero.
- **Test de catálogo**: cada permiso en `role_permissions` existe en el catálogo y usa un alcance válido.
- **Test de rutas**: toda vista de escritura tiene `@require_perm` (recorriendo las URLs registradas), salvo entrar, salir y cambiar la propia contraseña, que actúan solo sobre la cuenta de quien las usa.
- **Test de rol TI**: después de `sync_permissions`, el rol TI tiene cada permiso del catálogo con su alcance más amplio.

---

## 13. Prohibido (anti-patrones)

- Comparar nombres de rol en el código (`if role == "RH"`).
- Usar `is_superuser` o `is_staff` en lógica de negocio o dentro de `authorize`.
- Usar `Group` o `Permission` nativos de Django.
- Usar `Model.objects` directamente en las vistas.
- Verificar permisos solo en las plantillas.
- Traer todos los registros y filtrarlos en memoria.
- Crear permisos sueltos por usuario.
- Agregar reglas de dominio que no estén en la sección 6.
- Usar strings de permisos que no estén en el catálogo.
- Dar `all` "por si acaso".
- Dar `is_staff = True` a alguien que no sea de TI, o marcarlo a mano: lo da el rol `TI`.
- Usar colores o fuentes fijos fuera de `tokens.css` y `themes/`.

---

## 14. Extensiones previstas (no implementar hasta que se necesiten)

| Necesidad | Cambio mínimo |
|---|---|
| Roles temporales | `user_roles.expires_at`; el paso 5 ignora los roles vencidos. |
| Delegación (jefe de vacaciones) | Tabla `delegations (from_user, to_user, starts_at, ends_at)` y una nueva regla de concesión C5. |
| Alcance sobre varios departamentos | `user_roles.department_id NULL`; `department` compara contra esa lista. |
| Subdepartamentos | `departments.parent_id` y alcance nuevo `department_tree`. |

Cada extensión se documenta aquí **antes** de implementarse.
