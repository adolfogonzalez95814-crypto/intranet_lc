# Quickstart: validar la 006

Guía de comprobación. Estados, mensajes y parámetros en [data-model.md](data-model.md); decisiones en
[research.md](research.md).

## Prerrequisitos

- Rama `006-catalogo-usuarios`, `uv sync` (sin dependencias nuevas), MySQL local con
  `docker compose -f compose.dev.yml up -d`.
- Para la migración: una BD con la 005 aplicada (`uv run python manage.py migrate authz 0004`).

## 1. Pruebas automáticas

```bash
uv run pytest -q -x --tb=short apps/authz apps/accounts apps/employees
uv run pytest -q -o addopts= --cov=apps/authz --cov-fail-under=100 apps/authz tests
uv run pytest -q --cov
```

Esperado: verde; `apps/authz` al 100 % y el resto ≥ 80 %. Las pruebas de concurrencia necesitan MySQL.

## 2. Migración del permiso (FR-028)

| Antes de `migrate` | Después |
|---|---|
| 005 aplicada, sin `users.manage` | existe y solo lo tiene TI, en Todos |
| ya creado por `sync_permissions` | igual, sin duplicar |
| roles ajustados a mano por TI | sin cambio |

`migrate authz 0004` lo quita. **Despliegue en el NAS** (cuando el usuario lo decida): respaldo de MySQL →
`migrate` → `collectstatic` → `sync_permissions` → entrar con TI y ver la pestaña.

## 3. Datos de prueba (FR-035)

```bash
uv run python manage.py migrate
uv run python manage.py seed_dev
uv run python manage.py seed_dev     # otra vez: no duplica
uv run python manage.py runserver
```

Esperado: 25 cuentas activas (3 páginas de 12) y 2 desactivadas.

## 4. Recorrido por historia

Cuentas `ti`, `rh`, `jefe` y `empleado` de `seed_dev`. Usa dos navegadores para ver los dos lados.

1. **Lista** (`ti`): pestaña "Usuarios en sistema" con su contador; búsqueda por apellido, con y sin acento;
   rol y sucursal combinados; "Desactivadas". Recargar y volver atrás conserva todo. "Empleado" en el filtro de
   rol trae solo a quienes no tienen otro. Con `rh`, `jefe` y `empleado` no hay pestaña y `/usuarios/` da 403.
2. **Alta** (`ti`): sin elegir empleado, error bajo el campo; con un usuario repetido en mayúsculas, su error.
   Corregido, la ventana muestra la contraseña: Escape y el clic fuera no la cierran; "Listo", sí. En el otro
   navegador, entrar con esa contraseña y ver nombre y rol en la barra lateral.
3. **Edición** (`ti`, con `empleado` abierto en el otro navegador): agregar RH y ver sus opciones en el
   siguiente clic. Cambiar el empleado de una cuenta: aparece una contraseña nueva, y la sesión y la contraseña
   anteriores dejan de servir. En la cuenta propia, roles y empleado se ven deshabilitados. Con la
   misma cuenta abierta en dos ventanas de TI, cambiar el empleado en una y un rol en la otra: la segunda no guarda
   y avisa.
4. **Contraseña** (`ti`): restablecer la de `empleado` con su sesión abierta: la pierde, la anterior no entra y
   la nueva sí. "Cancelar" no cambia nada. La tarjeta propia no ofrece la opción.
5. **Activar y desactivar** (`ti`): desactivar a `empleado` corta su sesión y lo deja en el directorio; al
   activarlo entra con su contraseña de siempre. La cuenta del empleado dado de baja no se puede activar y la
   ventana dice por qué.

## 5. Seguridad

- **B6**: en `/admin`, dar `users.manage` al rol RH. Con `rh` no aparece ninguna opción, y enviar el alta, la
  edición, el restablecimiento, la activación y la desactivación responde 403 con su `DENY`. Quitarlo al
  terminar.
- **Cuenta propia**: con `ti`, enviar a mano la desactivación, el restablecimiento y otros roles para su propia
  cuenta: 403, sin cambios y con registro.
- **Contraseña**: buscarla en la auditoría, en `/admin` → historial y en la salida del servidor: no aparece.
- **Sesión vencida con la ventana abierta**: se abre la pantalla de acceso completa.
- **Consola**: en `/admin`, alta, edición, restablecimiento y desactivación funcionan como antes, y "Ver el
  sitio" abre la pestaña. Cambiar solo el nombre de una cuenta deja ahora un `users.update`.

## 6. Rendimiento con 2,000 cuentas (SC-008)

En una BD descartable, generar 2,000 empleados con cuenta desde `manage.py shell` y medir en el navegador, con
48 tarjetas: abrir, buscar "lopez", filtrar por rol, pasar de página y abrir "+ Nuevo Usuario". Esperado: menos
de 1 segundo cada uno y a lo más 14 consultas por petición de la lista.

## 7. Verificación visual

`ui-verifier` al cerrar cada historia, contra el boceto y los "Criterios visuales" de la spec, a 1920×1080 y con
menos ancho (3, 2 y 1 columnas). Capturas en `specs/006-catalogo-usuarios/capturas/`. Al cerrar la extracción de
lo compartido, comprobar también que el directorio de empleados coincide con sus capturas de la 005.
