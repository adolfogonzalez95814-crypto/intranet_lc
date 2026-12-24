# Quickstart: validar la 003

Guía de comprobación; los modelos están en [data-model.md](data-model.md) y las decisiones en
[research.md](research.md).

## Prerrequisitos

- Rama `003-organizacion`, `uv sync`, MySQL local con `docker compose -f compose.dev.yml up -d`.
- Para probar la migración con datos de la 002: una BD local con cuentas creadas por la 002 (por
  ejemplo, la que dejó `seed_dev` de la 002 más cuentas extra creadas en `/admin`).

## 1. Pruebas automáticas

```bash
uv run pytest -q -x --tb=short apps/accounts apps/org apps/employees apps/audit apps/core
uv run pytest -q --cov          # suite completa, cobertura ≥ 80 %
```

Esperado: verde, incluidos los tests de migración ida y vuelta y los de la 002 actualizados (SC-008).

## 2. Migración de cuentas (US6, SC-009)

```bash
uv run python manage.py showmigrations accounts        # antes: solo 0001 aplicada
uv run python manage.py migrate
uv run python manage.py shell -c "from apps.accounts.models import User; print(User.objects.count(), list(User.objects.values_list('username', 'legacy_email')))"
```

Esperado: mismo número de cuentas que antes; `ana.lopez@…` → `ana.lopez`, el segundo choque →
`ana.lopez2`; `ti@dev.local` → `ti`. Entrar en `/cuenta/login/` con `ti` y su contraseña de siempre.

Reversa (solo en copia local): `uv run python manage.py migrate employees zero && uv run python manage.py migrate accounts 0001`
→ las cuentas recuperan su correo; volver a `migrate` deja los mismos nombres de usuario.

**Despliegue en el NAS**: respaldo de MySQL antes de `migrate` (lo hace el usuario); después,
comprobar que la cuenta de TI entra con su nombre de usuario.

## 3. Datos de prueba (US8)

```bash
uv run python manage.py seed_dev    # dos veces: la segunda no duplica
```

Esperado: imprime `ti` / `Dev-Ti-1234` y `empleado` / `Dev-Empleado-1234`; ambos entran con su
usuario y con `ti@dev.local` / `empleado@dev.local`.

## 4. Consola (US1–US4, US7), con `ti`

1. Departamentos: crear "Finanzas"; crear " finanzas " → error de nombre repetido; marcar "Recibe
   tickets" en "Sistemas"; borrar "Sistemas" (tiene empleados) → la consola lo impide.
2. Sucursales: desactivar "Monterrey" → sigue en el listado como inactiva y no se ofrece al cambiar
   la sucursal de un empleado; el empleado que ya la tenía la conserva.
3. Empleados: alta de Ana (`E-0003`, `Ana.Lopez@lopezcastro.com`); otro con ese número o con
   `ana.lopez@lopezcastro.com ` → rechazado; Ana jefa de sí misma o en ciclo → rechazado; el estado
   se ve sin poder cambiarlo; no hay botón ni acción de borrar.
4. Usuarios: alta `alopez` con empleado Ana → aviso con la contraseña inicial; la lista de empleados
   ya no ofrece a Ana para otro usuario; `ALopez` repetido → rechazado; nombre con "@" → rechazado.
5. Auditoría (`/admin/audit/auditlog/`): un evento por cada guardado anterior con valores anterior y
   nuevo; guardar sin cambios no agrega nada.

## 5. Acceso (US4, US5)

Con la contraseña de `alopez`: entra con `alopez`, `ALopez`, `ana.lopez@lopezcastro.com` y
` Ana.Lopez@LopezCastro.com `. Cambiar el correo de Ana → el anterior da "Usuario o contraseña
incorrectos" y el nuevo entra. Quitar el empleado → solo entra `alopez`. Usuario inexistente,
correo de empleado sin usuario, clave mala y cuenta desactivada → el mismo mensaje.
`/admin/login/` acepta lo mismo.

## 6. Rendimiento (SC-006)

En una BD local con 2,000 empleados generados en el shell, abrir `/admin/employees/employee/`,
buscar por correo y número y filtrar por departamento, sucursal, jefe y estado: cada página < 1 s
(barra de red del navegador).

## 7. Verificación visual

`ui-verifier` solo sobre `/cuenta/login/` contra `design/mockups/002-autenticacion/login.html`
(diferencia intencional ya anotada en `design/mockups/README.md`); reemplazar la captura del acceso
en `specs/002-autenticacion/capturas/`.
