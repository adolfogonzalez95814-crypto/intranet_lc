# Quickstart: validar la 004

Guía de comprobación. Modelos y auditoría en [data-model.md](data-model.md); decisiones en
[research.md](research.md).

## Prerrequisitos

- Rama `004-autorizacion`, `uv sync` (sin dependencias nuevas), MySQL local con
  `docker compose -f compose.dev.yml up -d`.
- Para la migración: una BD local con datos de la 003 (`seed_dev` de la 003) y, además, una cuenta
  inactiva y una marcada como personal pero no como superusuario. Hay que crearlas **antes** de
  migrar: después la consola ya no muestra esas casillas.

## 1. Pruebas automáticas

```bash
uv run pytest -q -x --tb=short apps/authz
uv run pytest -q --cov=apps/authz --cov-fail-under=100 apps/authz tests   # constitución, art. X
uv run pytest -q --cov                                                    # suite completa, ≥ 80 %
```

Esperado: verde. `apps/authz/tests/test_decision_table.py` tiene una prueba por cada fila "004" de
`docs/PERMISOS.md` §12 (SC-001).

## 2. Migración de cuentas (US3, SC-003)

```bash
uv run python manage.py showmigrations authz        # antes: ninguna aplicada
uv run python manage.py migrate
uv run python manage.py sync_permissions
uv run python manage.py sync_permissions            # otra vez: nada cambia (SC-010)
```

Esperado: `migrate` imprime el nombre de la cuenta que era solo personal. Mismo número de cuentas que
antes; todas con el rol Empleado; `ti` además con TI. `ti` entra en `/admin` y la cuenta que era solo
personal ya no, pero sí entra en la intranet.

**Despliegue en el NAS**: respaldo de MySQL antes de `migrate` (lo hace el usuario) → `migrate` →
`collectstatic` → `sync_permissions` → comprobar que la cuenta de TI entra en `/admin`.

## 3. Datos de prueba (US8)

```bash
uv run python manage.py seed_dev    # dos veces: la segunda no duplica
```

Esperado: `ti` (TI), `rh` (RH), `jefe` (Jefe) y `empleado`, los cuatro con el rol Empleado y su
empleado vinculado.

## 4. Consola (US4, US7), con `ti`

1. Usuarios → `empleado`: marcar "Jefe" y guardar → el listado muestra "Empleado, Jefe"; filtrar por
   el rol RH → solo `rh`. Después, quitarle "Jefe": la sección 6 espera a `empleado` sin más roles.
2. En la edición no aparecen grupos, permisos de usuario, personal, superusuario ni borrar.
3. Usuarios → `ti` (la propia): los roles y "Activo" se ven deshabilitados. Quitar `disabled` con las
   herramientas del navegador y guardar → nada cambia.
4. `jefe`: marcar "TI", sin quitar "Jefe" → entra en `/admin`. Quitárselo con su consola abierta →
   su siguiente clic va al acceso de la consola, y la intranet le sigue funcionando.
5. Roles → crear "Auditor" con `employees.view` y "Todos"; `employees.manage` con "Departamento" →
   "solo admite: Todos."; repetir `employees.view` → rechazado.
6. Roles → "TI" se ve sin poder editarse. "Empleado" deja cambiar sus permisos, no su nombre. Ninguno
   de los dos se puede borrar. Asignar "Auditor" a `rh` y borrar el rol → la consola lo
   impide. Quitárselo a `rh` y borrarlo → se borra.
7. Permisos: se consultan, sin agregar, editar ni borrar.

## 5. Auditoría (US6)

En `/admin/audit/auditlog/`: un `users.update` por cada cambio de roles de la sección 4, con la
lista anterior y la nueva; `roles.create` y `roles.delete` del rol "Auditor"; desactivar y reactivar
`empleado` → dos `users.update` con `is_active`; guardar sin cambios → nada nuevo.

Las escrituras denegadas se comprueban con las pruebas automáticas: la primera acción real protegida
llega con la 005.

## 6. Barra lateral (US5)

| Cuenta | Bajo el nombre | Menú |
|---|---|---|
| `ti` | TI | Home |
| `rh` | RH | Home |
| `jefe` | Jefe | Home |
| `empleado` | Empleado | Home |

"Home" aparece activo en `/` y no en "Cambiar contraseña". Con la sesión de `empleado` abierta,
asignarle RH desde `ti` → en su siguiente clic dice "RH" (SC-004).

Al cerrar la historia, `ui-verifier` mide la barra contra el layout base y deja las capturas en
`specs/004-autorizacion/capturas/`.

## 7. Rendimiento (SC-009)

Con 2,000 empleados y 2,000 cuentas con roles en la BD local, abrir `/` tres veces con sesión →
menos de 1 segundo cada una, con dos consultas más que en la 003 (permisos y empleado).
