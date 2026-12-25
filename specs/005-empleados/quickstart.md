# Quickstart: validar la 005

Guía de comprobación. Reglas, auditoría y parámetros en [data-model.md](data-model.md); decisiones en
[research.md](research.md).

## Prerrequisitos

- Rama `005-empleados`, `uv sync` (sin dependencias nuevas), MySQL local con
  `docker compose -f compose.dev.yml up -d`.
- Para la migración: una BD con la 004 aplicada (`uv run python manage.py migrate authz 0003`).

## 1. Pruebas automáticas

```bash
uv run pytest -q -x --tb=short apps/employees apps/accounts
uv run pytest -q -o addopts= --cov=apps/authz --cov-fail-under=100 apps/authz tests
uv run pytest -q --cov
```

Esperado: verde; `apps/authz` al 100 % y el resto ≥ 80 %. Las pruebas de concurrencia necesitan MySQL.

## 2. Migración del rol `Empleado` (FR-028 a FR-030, SC-009)

| Antes de `migrate` | Después |
|---|---|
| rol sin tocar | `employees.view` en Todos; sin `documents.view` |
| TI puso `employees.view` en Departamento | sigue en Departamento; `documents.view` se retira |
| TI puso `documents.view` en Todos | sigue igual; `employees.view` pasa a Todos |
| TI quitó los dos permisos | siguen sin estar |

En los cuatro casos, `RH`, `Jefe`, `TI` y los roles creados por TI quedan igual. `migrate authz 0003`
devuelve los valores de la 004 en el rol `Empleado`; no recupera los ajustes de TI (research R1). Si se usa,
TI revisa después los permisos de ese rol en la consola: `documents.view` vuelve aunque TI lo hubiera quitado.

**Despliegue en el NAS** (cuando el usuario lo decida): respaldo de MySQL (lo hace el usuario) → `migrate` →
`collectstatic` → entrar con una cuenta sin rol RH ni TI y ver el directorio.

## 3. Datos de prueba (FR-035)

```bash
uv run python manage.py migrate
uv run python manage.py seed_dev
uv run python manage.py seed_dev     # otra vez: no duplica
uv run python manage.py runserver
```

Esperado: 40 empleados activos (4 páginas de 12) y uno dado de baja.

## 4. Recorrido por historia

Cuentas `ti`, `rh`, `jefe` y `empleado` de `seed_dev`.

1. **Directorio** (`empleado`, `jefe`): 12 tarjetas por nombre; "lopez", "LÓPEZ" y " López " dan lo mismo;
   sucursal y departamento se combinan. Pasar a la página 2, recargar y volver atrás conserva todo. No hay
   "+ Nuevo Empleado", ⋮, "Ver expediente" ni "Estado", ni aunque se agregue `?estado=bajas` a la dirección.
   `?pagina=999` muestra la última página y `?mostrar=500` muestra 12.
2. **Alta** (`rh`): con 31 de Febrero, error y lo elegido a la vista; con 17 años en la fecha de ingreso,
   el mensaje de los 18 años; con un número repetido, su mensaje. Corregido, "Empleado registrado." y el
   contador sube. Escape y "Cancelar" cierran sin guardar.
3. **Edición** (`rh`, con un filtro puesto y en la página 2): al guardar, la tarjeta cambia y siguen el
   filtro y la página. En `/admin`, la auditoría tiene un registro con los valores anterior y nuevo.
4. **Baja** (`rh`, con `empleado` abierto en otro navegador): la ventana avisa de la cuenta. Al confirmar,
   el siguiente clic del otro navegador llega a la pantalla de acceso. `rh` no puede darse de baja a sí
   misma ni a `ti`, y la ventana dice por qué. `ti` es jefe directo de tres personas: otra cuenta de TI
   (se crea en `/admin`) ve el aviso con ese número.
5. **Reactivación** (`rh`): "Dados de baja" → "Reactivar". `empleado` vuelve al directorio, pero no entra
   hasta que `ti` active la cuenta en `/admin`. Con el empleado todavía dado de baja, `/admin` rechaza
   activarla con el mensaje de la spec.

## 5. Sesión y permisos con la ventana abierta

- Cerrar la sesión en otra pestaña y guardar: se abre la pantalla de acceso completa y, al entrar, el
  directorio con los mismos filtros.
- Quitar el rol RH a la cuenta desde `/admin` y guardar: la ventana muestra "Acceso denegado", no cambia
  nada y la auditoría registra el `DENY`.
- Enviar la baja directamente con la cuenta `empleado`: 403, sin cambios y con registro.

## 6. Rendimiento con 2,000 empleados (SC-007)

En una BD descartable, generar 2,000 empleados con `bulk_create` desde `manage.py shell` y medir en el
navegador, con 48 tarjetas: abrir, buscar "lopez", filtrar, pasar de página y abrir "+ Nuevo Empleado", que
lista a todos los posibles jefes. Esperado: menos de 1 segundo cada uno y a lo más 10 consultas por
petición del directorio.

## 7. Verificación visual

`ui-verifier` al cerrar cada historia, contra los bocetos y los "Criterios visuales" de la spec, a
1920×1080 y con menos ancho (3, 2 y 1 columnas). Capturas en `specs/005-empleados/capturas/`. Comprobar que
cada ícono se ve como símbolo y no como texto.

Las listas de fecha se prueban solo en Chromium: Mac y iPhone quedan fuera por ahora (decisión del usuario,
2026-12-24).
