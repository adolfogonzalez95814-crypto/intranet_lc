# Bocetos — cómo usarlos

Exportados de Stitch (HTML con Tailwind + captura PNG). Son **referencia visual**: la implementación usa Django + Bootstrap 5.3 + los tokens de `design/tokens.md`. Nunca se copia el HTML ni las clases de Tailwind.

Cada boceto se enlaza desde la `spec.md` de su spec. **Las diferencias de esta lista mandan sobre el boceto.**

Toda spec con interfaz (con o sin boceto) incluye en `spec.md` una sección **"Criterios visuales"** (5–10 puntos verificables: posición, jerarquía, colores por token, estados). Cómo se verifican: `docs/ARQUITECTURA.md` §9.4. Si una diferencia con el boceto es intencional, se anota aquí.

## 001-fundacion / layout base (sin boceto propio)

- La referencia es la **barra superior y la barra lateral** de `005-expedientes-rh/empleados.png`, con las medidas de `design/tokens.md`. El contenido central queda vacío.
- Nombre de usuario, rol y módulos son marcadores fijos hasta las specs 002 y 004.

## 002-autenticacion / `login`

- El campo dice **"Correo electrónico"** (no "Usuario o correo"): se entra solo con el correo corporativo.
- El botón de mostrar/ocultar contraseña es la única pieza de JavaScript propio (unas líneas en `app.js`).
- Sin "recordarme" ni "olvidé mi contraseña": el aviso "¿Problemas para acceder? Comuníquese con el Departamento de Sistemas" se mantiene.

## 005-expedientes-rh / `empleados`

- La pestaña **"Cuentas de Usuarios de Sistema"** **no** se construye en la 005: se agrega en la spec 008 y solo se muestra con el permiso `users.view` (TI). Hasta entonces, y para quien no tenga ese permiso, la pantalla es solo "Directorio de Empleados".
- La barra lateral y la barra superior **no** son de esta spec: son el `base.html` de la 001.
- Filtros: búsqueda (nombre, puesto o correo), **sucursal** y departamento; "Limpiar filtros". Paginación de 12 por página. Todo con HTMX (la lista se actualiza sin recargar).
- Tarjeta: nombre, puesto, fecha de nacimiento y edad (quién la ve depende de P5), correo, teléfono, departamento, sucursal, número de empleado, "Ver expediente" y menú ⋮ (editar, dar de baja), según permisos.
- "+ Nuevo Empleado" solo aparece con `employees.manage` (`{% if_can %}`).
- **"Ver expediente" no tiene pantalla definida todavía.** En la spec 005 el botón puede quedar deshabilitado o ir a una vista mínima de datos; la pantalla real se define y se diseña en la spec 006 (documentos). No inventarla.

## 005-expedientes-rh / `empleados-modal`

- Patrón HTMX: el botón carga el parcial `_formulario.html` dentro de un modal de Bootstrap; si hay errores, Django devuelve el mismo parcial con los mensajes, sin cerrar el modal.
- **Campos del boceto:** nombre, apellido, correo empresarial, teléfono empresarial, departamento, sucursal.
- **Campos que faltan en el boceto y sí van:** número de empleado, puesto, fecha de nacimiento, fecha de ingreso y jefe directo.
- El **correo empresarial es el mismo con el que el empleado entrará a la intranet** (debe ser único).

## 008-catalogo-usuarios / `usuarios`

- **Solo lectura**, visible solo con `users.view` (TI). Es la pestaña "Cuentas de Usuarios de Sistema" de la pantalla de empleados.
- **"+ Nuevo Usuario"** es un enlace a `/admin` (alta de cuenta), no un modal.
- **Menú ⋮ de cada tarjeta → "Configurar"**: enlace a la página de esa cuenta en `/admin` (roles, desactivar, restablecer contraseña).
- Tarjeta: **correo** (no "nombre de usuario"), roles, empleado asociado, departamento, sucursal, estado (activa/inactiva), ID.
- Filtros: búsqueda (correo o nombre del empleado) y rol. Paginación de 12.
- En `/admin`, el enlace "Ver sitio" regresa a este catálogo.

## Pantallas sin boceto

No inventan estilo: usan `design/tokens.md`, el layout base y el patrón de una pantalla ya aprobada, que su `spec.md` indica como referencia visual (con la ruta de su captura en `specs/NNN-*/capturas/`):

| Tipo de pantalla | Patrón a reutilizar |
|---|---|
| Listado con filtros y paginación | Directorio de empleados (005) |
| Alta o edición | Modal de empleado (005), con errores en línea |
| Catálogo de solo lectura | Catálogo de usuarios (008) |
| Detalle | El que defina la 006 ("Ver expediente") cuando exista |

Si una pantalla nueva no encaja en ningún patrón, conviene pedir un boceto antes de especificarla.

## Descartados

- "Modal nuevo usuario": las cuentas se crean en `/admin`.
- Sistema de diseño "Corporate Modern Enterprise HR": se eligió "Enterprise Governance".
