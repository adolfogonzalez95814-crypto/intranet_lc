---

description: "Tareas de la spec 003: organización, nombre de usuario y acceso con usuario o correo"
---

# Tasks: Organización (departamentos, sucursales y empleados)

**Input**: `specs/003-organizacion/` (spec.md, plan.md, research.md, data-model.md, quickstart.md)

**Prerequisites**: plan.md (tabla de rutas en lugar de `contracts/`), spec.md, research.md, data-model.md

**Tests**: OBLIGATORIOS (constitución art. II). Cada tarea empieza con sus tests en rojo (por la
interfaz pública: cliente de pruebas, admin, `authenticate`, comandos), luego la implementación, la
suite completa en verde y **un commit por tarea** (`feat(org): T304 …`). Ninguna tarea deja la suite
en rojo: si una regla cambia, sus tests de la 002 cambian en la misma tarea.

**Riesgo alto**: T303, T309 y T311 son los ítems 1–3 del plan ("Verificación y riesgo"): cada una en
su propio commit, con verificación independiente y revisión nativa (T315).

**Orden**: la migración de cuentas (US6) va antes de US1–US3 porque `employees.0001` depende de
`accounts.0004` ([data-model.md](data-model.md)) y porque así todos los tests nuevos crean cuentas
por nombre de usuario.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: se puede hacer en paralelo (archivos distintos, sin dependencias pendientes)
- **[Story]**: historia de la spec (US1…US8)

## Path Conventions

`apps/<modulo>/{models,selectors,services,admin}.py`, `apps/<modulo>/tests/test_<tema>.py`
(`docs/ARQUITECTURA.md` §3–§4). Sin vistas ni plantillas nuevas en la intranet.

---

## Phase 1: Foundational (apps y auditoría de cambios)

**Purpose**: piezas que usan todas las historias.

- [X] T301 Tests RED y apps vacías `apps/org` y `apps/employees` (`__init__.py`, `apps.py` con `verbose_name` "Organización" y "Empleados", `tests/__init__.py`) registradas en `INSTALLED_APPS` de `config/settings/base.py` (criterio visual 3)
- [X] T302 [P] Tests RED y ayudantes de auditoría en `apps/audit/services.py`: `audit_values(instance, fields)` y `audit_changes(before, after)` con el formato de [data-model.md § Auditoría](data-model.md#auditoría) (FK como `{"id", "label"}` o `null`, fechas ISO, sin cambios → `{}`), tests en `apps/audit/tests/test_audit.py`; agregar los códigos `departments.*`, `branches.*`, `employees.*`, `users.create`, `users.update` a `docs/PERMISOS.md` §10 antes de usarlos (constitución VIII; FR-029, FR-030, FR-034)

**Checkpoint**: apps registradas, formato de cambios listo y códigos en la fuente única.

---

## Phase 2: User Story 6 - Las cuentas existentes conservan el acceso (P2) ⚠️ riesgo ítem 1

**Goal**: `User` con nombre de usuario; cuentas de la 002 migradas sin pérdida.

**Independent Test**: con `ana.lopez@lopezcastro.com` y `Ana.Lopez@otro.com` antes de migrar, después son `ana.lopez` y `ana.lopez2`, entran con su contraseña y el número de cuentas no cambia.

- [X] T303 [US6] Tests RED de migración en `apps/accounts/tests/test_migrations.py` con `MigrationExecutor` (ida 0001 → 0004 con cuentas activas, inactivas, de TI, choques de la parte local, caracteres no permitidos y parte vacía; vuelta 0004 → 0001 que restaura correo y unicidad; mismo número de cuentas y de registros de auditoría; ningún evento nuevo), más un test complementario de la función de nombres importando la migración; luego `accounts.User` en `apps/accounts/models.py` según [data-model.md](data-model.md) (`User.username`, `User.legacy_email`, sin `email`, `USERNAME_FIELD = "username"`, `clean()` y `UserManager` por `username`, research R1–R3), migraciones `apps/accounts/migrations/0002_username_add.py`, `0003_username_backfill.py`, `0004_username_required.py` (research R2), y el ajuste mínimo de todo lo que leía `email` para que la suite siga verde: `LoginForm.username` a texto en `apps/accounts/forms.py` (etiqueta y mensaje en T309), `apps/accounts/admin.py` (`ordering`, `fieldsets`, `add_form` y aviso de clave por `username`; el vínculo llega en T311), `apps/accounts/management/commands/seed_dev.py` (cuentas `ti` y `empleado` por nombre de usuario; la organización llega en T313), `apps/audit/admin.py` (búsqueda `user__username`), `templates/partials/_sidebar.html` (`default:user.username`), y los tests de la 002 que crean o buscan cuentas por correo (`apps/accounts/tests/test_models.py`, `test_admin.py`, `test_commands.py` con `createsuperuser` que pide usuario y contraseña, `test_login.py`, `test_reset_password.py`, `test_password_change.py`, `apps/core/tests/`, `apps/audit/tests/`) (escenarios 1–3 de US6; FR-014, FR-019 `createsuperuser`, FR-025, FR-026, FR-033; SC-009)

**Checkpoint**: todas las cuentas tienen nombre de usuario y entran con él; commit propio.

---

## Phase 3: User Story 1 - TI administra los departamentos (P1) 🎯 MVP

**Goal**: alta, renombre, consulta y marca "Recibe tickets" en `/admin`, auditadas.

**Independent Test**: crear "Recursos Humanos" con "Recibe tickets" y "Finanzas" sin marcar; verlos en el listado; " finanzas " se rechaza por repetido.

- [X] T304 [US1] Tests RED y modelo `org.Department` en `apps/org/models.py` ([data-model.md](data-model.md) `Department.name`, `Department.receives_tickets`; `UniqueConstraint(Lower("name"))` + `clean()` con el error en el campo, research R5), migración `apps/org/migrations/0001_initial.py`, `org.services.save_department(actor, department)` (`departments.create` / `departments.update` con `audit_values`/`audit_changes`, `select_for_update` + `transaction.atomic()`, sin cambios no registra, si `log_event` falla no se guarda) y `DepartmentAdmin` en `apps/org/admin.py` (listado nombre + "Recibe tickets", búsqueda por nombre, `save_model` delega al servicio, títulos en español); tests en `apps/org/tests/test_models.py`, `test_services.py` y `test_admin.py` (escenarios 1–3 y 5 de US1; US7-1 para departamentos; FR-001, FR-002, FR-004, FR-029, FR-032)

**Checkpoint**: departamentos administrables y auditados (el bloqueo de borrado con empleados se prueba en T308).

---

## Phase 4: User Story 2 - TI administra las sucursales (P1)

**Goal**: alta, renombre, activar/desactivar sucursales, auditadas.

**Independent Test**: crear "Matriz" y "Monterrey", desactivar "Monterrey" y verla inactiva en el listado.

- [X] T305 [US2] Tests RED y `org.Branch` en `apps/org/models.py` ([data-model.md](data-model.md) `Branch.name`, `Branch.is_active`), migración `apps/org/migrations/0002_branch.py`, `org.services.save_branch` (`branches.create` / `branches.update`, mismas reglas que T304), `org.selectors.assignable_branches(current)` (activas + la actual) y `BranchAdmin` (listado nombre + estado, búsqueda, filtro por estado); tests en `apps/org/tests/` (escenarios 1–3 de US2; US7-1 para sucursales; FR-005, FR-006, FR-029)

**Checkpoint**: organización completa (US1 + US2).

---

## Phase 5: User Story 3 - TI registra y edita empleados (P2)

**Goal**: empleados con datos, departamento, sucursal y jefe, en `/admin`, sin borrar y auditados.

**Independent Test**: registrar a Ana (Sistemas, Matriz) y a Luis con Ana de jefa; buscar por correo y número; filtrar por departamento y jefe; número o correo repetido se rechaza.

- [X] T306 [US3] Tests RED y modelo `employees.Employee` en `apps/employees/models.py` con todos los campos de [data-model.md](data-model.md) (`Employee.user`, `Employee.employee_number`, `Employee.first_name`, `Employee.last_name`, `Employee.position`, `Employee.email`, `Employee.phone`, `Employee.birth_date`, `Employee.hire_date`, `Employee.department`, `Employee.branch`, `Employee.manager`, `Employee.is_active`), índices de data-model, `clean()` con las reglas y mensajes de research R6 (número repetido, jefe propio, ciclo vía `employees.selectors.manager_chain_ids`, sucursal inactiva al cambiarla, correo normalizado y repetido), migración `apps/employees/migrations/0001_initial.py` (depende de `accounts.0004` y `org.0002`); tests en `apps/employees/tests/test_models.py` (escenarios 1–6 de US3; FR-008–FR-010; SC-002, SC-003)
- [X] T307 [US3] Tests RED y `employees.services.save_employee(actor, employee)` en `apps/employees/services.py` (`employees.create` / `employees.update`; cambios de `department`, `branch`, `manager`, `email` siempre con anterior y nuevo; atómico; sin cambios no registra); tests en `apps/employees/tests/test_services.py` (US7-2; FR-030, FR-032)
- [X] T308 [US3] Tests RED y `EmployeeAdmin` en `apps/employees/admin.py` (listado y búsqueda de FR-012, filtros por departamento, sucursal, estado y `SimpleListFilter` "Jefe directo" solo con quienes tienen subordinados, `autocomplete_fields=["manager"]`, sucursales desde `org.selectors.assignable_branches`, `is_active` solo lectura, `has_delete_permission → False`, `list_select_related` con número de consultas acotado, `save_model` delega a T307); tests en `apps/employees/tests/test_admin.py` (escenarios 7–8 de US3; US1-4 y US2-4/5 con `PROTECT`; FR-003, FR-007, FR-011–FR-013)

**Checkpoint**: empleados administrables; borrar departamentos o sucursales con empleados se impide.

---

## Phase 6: User Story 5 - La persona entra con su usuario o su correo (P2) ⚠️ riesgo ítem 2

**Goal**: acceso con nombre de usuario o correo del empleado vinculado; mismo mensaje en todo fallo.

**Independent Test**: etiqueta "Usuario o correo"; entra con usuario y con el correo del empleado vinculado; usuario inexistente, correo sin usuario, clave mala y cuenta desactivada dan el mismo mensaje.

- [X] T309 [US5] Tests RED en `apps/accounts/tests/test_login.py` y `test_backends.py` (escenarios 1–4 de US5; US4-1, US4-2, US4-4, US4-5 con el vínculo hecho por ORM en el test; correo anterior y usuario anterior rechazados; `/admin/login/` acepta lo mismo; sin cuenta se ejecuta el hasher; "correo mal formado" se elimina, FR-035) y `accounts.selectors.user_for_login` en `apps/accounts/selectors.py`, `apps/accounts/backends.py::UsernameOrEmailBackend`, `AUTHENTICATION_BACKENDS` en `config/settings/base.py`, `LoginForm` en `apps/accounts/forms.py` con etiqueta "Usuario o correo", `TextInput`, mismos `data-ui` y `GENERIC_LOGIN_ERROR = "Usuario o contraseña incorrectos"` (research R4); barra lateral con nombre de usuario probada en `apps/core/tests/test_layout_auth.py` (FR-015, FR-021–FR-024; SC-005, SC-008)
- [X] T310 [US5] `ui-verifier` sobre `/cuenta/login/` contra `design/mockups/002-autenticacion/login.html` (criterios visuales 1–2; diferencia ya anotada en `design/mockups/README.md`) y reemplazo de la captura del acceso en `specs/002-autenticacion/capturas/`

**Checkpoint**: acceso nuevo funcionando; commit propio de T309.

---

## Phase 7: User Story 4 - TI crea el usuario y lo vincula a su empleado (P2) ⚠️ riesgo ítem 3

**Goal**: alta y edición de usuarios con nombre de usuario y empleado, auditadas.

**Independent Test**: crear `alopez` eligiendo a Ana; entra con `alopez` y su correo; cambiar el correo de Ana invalida el anterior; quitarle el empleado deja solo `alopez`.

- [X] T311 [US4] Tests RED en `apps/accounts/tests/test_admin.py` y `test_services.py` (escenarios 3, 6, 7, 8 y 9 de US4; US4-2 por la consola; US6-4: cuenta migrada vinculada entra con el correo del empleado; usuario vinculado que se borra → el empleado queda sin usuario y vuelve a ofrecerse; US7-4 y US7-5; nombre con "@", espacios o acentos rechazado; nombre repetido con "Ya existe un usuario con ese nombre de usuario." junto al campo; alta con nombre de usuario obligatorio y empleado, nombre y apellidos opcionales, sin correo ni contraseña; clave inicial mostrada una vez y ausente de la auditoría; guardar sin cambios no registra; si `log_event` falla no cambia ni el usuario ni el vínculo) y `employees.selectors.linkable_employees(user)` en `apps/employees/selectors.py`, `accounts.services.create_user(actor, …)` / `update_user(actor, user, employee)` en `apps/accounts/services.py` (`users.create` / `users.update`, research R7–R8), `UserAddForm` mudado de `admin.py` a `apps/accounts/forms.py` junto con `UserChangeForm`, ambos con "Nombre de usuario" y "Empleado", y `UserAdmin` en `apps/accounts/admin.py` (listado usuario, nombre, empleado, correo de acceso, TI, activo; búsqueda por usuario, nombres, correo del empleado y `legacy_email`; `legacy_email` solo lectura) (FR-014, FR-016–FR-020, FR-031; criterio visual 7)

**Checkpoint**: vínculo completo por la consola; commit propio.

---

## Phase 8: User Story 7 - Cambios trazables (P2)

**Goal**: un registro por operación con valores anterior y nuevo, en todas las entidades.

**Independent Test**: crear un departamento, cambiar departamento y jefe de un empleado, vincular un usuario: un registro por operación con quién, cuándo, registro y cambios.

- [X] T312 [US7] Test transversal en `apps/audit/tests/test_organization_audit.py` que recorre por la consola las operaciones de SC-004 (alta y edición de departamento, sucursal, empleado y usuario) y comprueba exactamente un evento por operación con los códigos de `docs/PERMISOS.md` §10, ninguno al guardar sin cambios, y que la auditoría sigue de solo lectura (US7-3, US7-6; SC-004)

---

## Phase 9: User Story 8 - Datos de prueba (P3)

**Goal**: `seed_dev` con organización y usuarios vinculados.

**Independent Test**: dos ejecuciones sobre base vacía sin duplicados; `empleado` tiene jefe; ambos entran con usuario y correo.

- [X] T313 [US8] Tests RED en `apps/accounts/tests/test_commands.py` y ampliación de `apps/accounts/management/commands/seed_dev.py` (departamentos "Sistemas" con tickets y "Recursos Humanos"; sucursales "Matriz" y "Monterrey"; empleados `E-0001` `ti@dev.local` y `E-0002` `empleado@dev.local` con jefe `E-0001`; usuarios `ti` y `empleado` vinculados; `get_or_create` por clave natural; vincula cuentas migradas sin duplicar; se niega con `DEBUG` falso) (escenarios 1–3 de US8; FR-028; SC-007)

---

## Phase 10: Polish & cierre

- [X] T314 Rendimiento SC-006 en una BD local con 2,000 empleados generados en el shell: búsqueda y filtros de `/admin/employees/employee/` (quickstart §6); resultado anotado en `specs/003-organizacion/tasks.md` bajo esta tarea
  - **Resultado (2026-12-23):** SC-006 cumplido. MySQL 8.4 local, base descartable con 2,000 empleados, 20 departamentos, 10 sucursales y 100 jefes; página completa medida en ego lite, mediana de 5 cargas (máximo): listado 107 ms (220), correo 100 ms (109), número 50 ms (66), departamento 95 ms (117), sucursal 103 ms (117), jefe 59 ms (80), estado 98 ms (109). Alta de usuario con los 2,000 empleados en la lista (research R7): 214 ms (272).
- [X] T315 Verificación independiente (`gentle-ai-verify`) de los commits de T303, T309 y T311 contra `specs/003-organizacion/spec.md` (FR-014–FR-026, SC-005, SC-008, SC-009) y revisión nativa con lentes risk y reliability; correcciones dentro de su límite
  - **Resultado (2026-12-23):** T303, T309 y T311 verificadas de forma independiente y con revisión nativa aprobada. Correcciones: la regla de similitud de contraseñas vuelve a comparar el correo (se perdió al quitar `User.email`; ahora `login_email` y `legacy_email`, además del nombre de usuario), aviso en la consola si otra persona vinculó antes al empleado, el campo de acceso admite correos de hasta 254 caracteres y tests del orden de alta y de la ida y vuelta de la migración. Sin cambiar, por ser menores: textos propios de Django en `/admin/login/` (etiqueta, error y límite de 150 caracteres) y acentos ignorados al entrar por la intercalación de MySQL.
- [X] T316 [P] Documentación: `docs/ARQUITECTURA.md` §7, §11.1 y §11.2 al estado real; `CONTEXTO_PROYECTO.md` (decisión 17 sustituida, fila 003 cerrada); `README.md` (`seed_dev` con usuarios)
- [X] T317 Suite completa con cobertura ≥ 80 % (`uv run pytest -q --cov`); `specs/003-organizacion/quickstart.md` de punta a punta, incluida la migración ida y vuelta en una copia local y el tiempo de alta de un departamento o sucursal (SC-001); confirmar que no hay importación (FR-027: solo captura manual); marcar tareas en `specs/003-organizacion/tasks.md`; cierre (`mem_session_summary`, `engram sync`, `.engram/` en el último commit)
  - **Resultado (2026-12-23):** quickstart completo en ego lite sobre una copia de la BD de desarrollo (ya borrada): migración de ida, vuelta e ida con las 5 cuentas intactas, `seed_dev` dos veces sin duplicar, consola, auditoría y acceso como se espera. SC-001: guardar un departamento tarda menos de 1 s y el formulario pide un solo dato obligatorio. Sin importación masiva (FR-027).

---

## Dependencies & Execution Order

- **Foundational (T301–T302)**: primero; bloquea todo.
- **US6 (T303)**: tras T301; antes de cualquier modelo que apunte a `User` y de todo test nuevo que cree cuentas.
- **US1 (T304)** → **US2 (T305)** → **US3 (T306 → T307 → T308)**: `Employee` necesita `Department`, `Branch` y el `User` migrado; T308 prueba el `PROTECT` de US1 y US2.
- **US5 (T309)**: depende de T303 y T306 (correo del empleado). T310 tras T309.
- **US4 (T311)**: depende de T303, T306 y T309.
- **US7 (T312)**: depende de T304, T305, T307 y T311.
- **US8 (T313)**: depende de T311.
- **Polish (T314–T317)**: al final; T315 puede empezar por cada commit de riesgo apenas exista.

## Parallel Example

```text
Tras T301:  T302 (apps/audit, PERMISOS §10)  ∥  T303 (apps/accounts, migración)
Tras T309:  T310 (ui-verifier)  ∥  T311 (admin de usuarios)
Al cierre:  T314 (rendimiento)  ∥  T316 (docs)
```

## Implementation Strategy

1. Foundational + US6 (cuentas migradas, commit propio) → **MVP**: US1 + US2 (organización auditada en la consola).
2. US3 (empleados) → US5 (acceso, commit propio) → US4 (vínculo, commit propio) → US7 → US8.
3. La spec se entrega completa en un PR: la migración (US6), el acceso nuevo (US5) y el vínculo (US4) no se despliegan por separado.
4. **Un solo PR** para toda la 003 (decisión del usuario, 2026-12-17). Para revisarlo, los commits se leen por grupos: (a) T301–T302; (b) T303 migración; (c) T304–T305 organización; (d) T306–T308 empleados; (e) T309–T310 acceso; (f) T311 vínculo; (g) T312–T317 auditoría, datos y cierre.

## Notes

- [P] = archivos distintos, sin dependencias pendientes.
- Cada tarea: test en rojo → implementación → suite en verde → commit con su ID.
- Los tests de la 002 que cambian lo hacen en la misma tarea que cambia la regla (T303, T309), nunca saltándolos.
