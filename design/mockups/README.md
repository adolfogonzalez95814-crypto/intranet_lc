# Bocetos — cómo usarlos

Exportados de Stitch (HTML con Tailwind + captura PNG). Son **referencia visual**: la implementación usa Django + Bootstrap 5.3 + los tokens de `design/tokens.md`. Nunca se copia el HTML ni las clases de Tailwind.

Cada boceto se enlaza desde la `spec.md` de su spec. **Las diferencias de esta lista mandan sobre el boceto.**

Cada pantalla con boceto tiene aquí su **mapa de elementos** (selector en el boceto ↔ `[data-ui]` en la intranet), que `ui-verifier` usa para medir ambos con ego-browser; se agrega al especificar la pantalla. Toda spec con interfaz (con o sin boceto) incluye en `spec.md` una sección **"Criterios visuales"** (5–10 puntos verificables: posición, jerarquía, colores por token, estados). Cómo se verifican: `docs/ARQUITECTURA.md` §9.4. Si una diferencia con el boceto es intencional, se anota aquí.

## 001-fundacion / layout base

Referencia: barra superior y barra lateral de `005-empleados/empleados.html`. El contenido central muestra solo una tarjeta de bienvenida (no se compara con el boceto); el nombre es el de la persona (desde la 002) y el rol y los módulos son los reales (desde la 004): solo aparecen los módulos con pantalla.

**Mapa de elementos**

| Elemento | En el boceto (`empleados.html`) | En la intranet |
|---|---|---|
| Barra superior | `header` | `[data-ui="topbar"]` |
| Logo (botón que esconde/muestra la lateral) | `header > div > div:first-child` | `[data-ui="logo"]` |
| Nombre de la empresa | `header > div > span` | `[data-ui="company"]` |
| Barra lateral | `aside` | `[data-ui="sidebar"]` |
| Bloque de usuario | `aside > div:first-child` | `[data-ui="user-block"]` |
| Avatar | `aside .w-16.h-16` | `[data-ui="avatar"]` |
| Nombre de usuario | `aside > div:first-child .font-headline-sm` | `[data-ui="user-name"]` |
| Rol | `aside > div:first-child .font-label-sm` | `[data-ui="user-role"]` |
| Menú | `aside nav` | `[data-ui="nav"]` |
| Ítem activo | `aside nav a.bg-primary-container` | `[data-ui="nav-item"][aria-current="page"]` |
| Ítem normal | `aside nav a:not(.bg-primary-container)` | `[data-ui="nav-item"]:not([aria-current])` |
| Cerrar sesión | `aside a.text-error` | `[data-ui="logout"]` |
| Contenido | `main` | `[data-ui="content"]` |

**Diferencias intencionales**
- Clic en el logo esconde o muestra la barra lateral, en cualquier tamaño (no está en el boceto). Con la lateral escondida, la barra superior y el contenido ocupan todo el ancho; la medición se hace con la lateral visible.
- Textos de ejemplo ("Nombre de la Empresa", "Nombre del módulo") no se comparan.
- Medido en la 001 (1920×1080, Edge + CDP): posiciones y tamaños dentro de ±2 px, salvo el ancho de los textos de ejemplo. Diferencias intencionales de color y tipografía: el boceto usa la paleta de Tailwind y la intranet usa `tokens.css` (texto, fondo del contenido, rojo de "Cerrar sesión", color del rol); el cuerpo es de 14 px (criterio 6) y el del boceto de 16 px; la parada intermedia del degradado de la barra lateral usa `--color-secondary`; el logo es la imagen provisional `static/img/logo.svg`; el rol usa 12 px (etiqueta de `tokens.md`) y no 11 px.
- "Cerrar sesión" deshabilitado se atenúa (opacidad), porque aún no tiene destino (spec 002).
- "Ítem normal" no existe hasta la 005: en la 004 el menú solo tiene "Home" (medido en `specs/004-autorizacion/capturas/`). En "Cambiar contraseña" ningún módulo aparece activo.
- Con varios roles, el texto bajo el nombre puede ocupar más de una línea centrada; el bloque de usuario crece y el menú baja lo mismo (spec 004).

## 002-autenticacion / `login`

Referencia: `002-autenticacion/login.html`. Los selectores se obtuvieron abriéndolo en ego-browser (viewport 1587×1040, sin leer el HTML como texto). `C` = `main > section > div:nth-child(2) > div > div:nth-child(3)` (la tarjeta de acceso).

**Mapa de elementos**

| Elemento | En el boceto (`login.html`) | En la intranet |
|---|---|---|
| Fondo de la página (degradado) | `main` | `[data-ui="login-page"]` |
| Barra superior | `main > header` | `[data-ui="topbar"]` |
| Logo (cuadro con ícono) | `header > div > div:first-child` | `[data-ui="logo"]` |
| Nombre del portal | `header > div > div:nth-child(2) > span` | `[data-ui="company"]` |
| Bloque de bienvenida (izquierda) | `main > section > div:nth-child(1)` | `[data-ui="welcome"]` |
| Etiqueta "INTRANET LC" | `section > div:nth-child(1) > p` | `[data-ui="welcome-eyebrow"]` |
| Título de bienvenida | `section > div:nth-child(1) > h2` | `[data-ui="welcome-title"]` |
| Tarjeta de acceso | `C` | `[data-ui="login-card"]` |
| Marca de la tarjeta (ícono + "Lopez Castro") | `C > div:nth-child(1) > div:nth-child(1)` | `[data-ui="card-brand"]` |
| Título "Iniciar Sesión" | `C > div:nth-child(1) > h1` | `[data-ui="login-title"]` |
| Subtítulo | `C > div:nth-child(1) > p` | `[data-ui="login-subtitle"]` |
| Formulario | `C > form` | `[data-ui="login-form"]` |
| Etiqueta del correo | `form > div:nth-child(1) > label` | `[data-ui="email-label"]` |
| Campo de correo | `form > div:nth-child(1) input` | `[data-ui="email-input"]` |
| Etiqueta de la contraseña | `form > div:nth-child(2) > label` | `[data-ui="password-label"]` |
| Campo de contraseña | `form > div:nth-child(2) input` | `[data-ui="password-input"]` |
| Botón mostrar/ocultar contraseña | `form > div:nth-child(2) button` | `[data-ui="password-toggle"]` |
| Botón "Iniciar Sesión" | `form > button` | `[data-ui="login-submit"]` |
| Aviso "¿Problemas para acceder?" | `form > div:nth-child(4)` | `[data-ui="login-help"]` |
| Pie de página | `main > footer` | `[data-ui="login-footer"]` |

Medidas del boceto a 1587×1040 (x, y, ancho×alto): barra superior 0,0 · 1587×68; tarjeta 940,229 · 509×602; título 1108,342 · 174×36; campos 989,460 y 989,546 · 411×44; botón 989,610 · 411×44; aviso 989,686 · 411×96.

Medidas del boceto a 1920×1080 (T212; la intranet coincide con ellas): barra superior padding 16/64, logo 36×36 (radio 8) en x 64, nombre en x 110; bienvenida x 304 · 576×232 (título 60/68 px, etiqueta 14 px peso 600); tarjeta x 1107, y 249 · 509×602 (padding 48); marca 16 px peso 400 con gap 12; título peso 600; formulario 344 de alto; botón de contraseña 32×32 (radio 8); aviso 96 de alto con padding 14 e ícono `support_agent`; pie 1440×48 centrado. En el `password-change-form` y el resto de la pantalla de cambio de contraseña (`password-change-card`, `password-change-submit`, `password-change-link`) no hay boceto: se construyen con los patrones de la intranet.

**Diferencias intencionales**

- El campo dice **"Usuario o correo"** (spec 003): se entra con el nombre de usuario o con el correo del empleado vinculado. El campo es de texto, no de tipo correo, para aceptar nombres de usuario. Los atributos `email-label` y `email-input` del mapa se conservan. (En la 002 decía "Correo electrónico" y era de tipo correo, porque se entraba solo con el correo.) Por lo mismo, el subtítulo dice "Ingrese con su usuario o correo corporativo" (el boceto: "Ingrese sus credenciales para acceder al sistema") y el marcador es "usuario o nombre@lopezcastro.com"; el ícono es la persona del boceto.
- Remedido en T310 (spec 003, 1920×1080): marca (logo en cuadro de 40×40 con `--color-primary` y "Lopez Castro"), título y subtítulo centrados, campos, botón y aviso (con el texto completo del boceto) coinciden dentro de ±2 px. El pie queda vacío como en el boceto, sin leyenda de derechos.
- Barra superior: logo provisional `static/img/logo.svg` en vez del ícono `domain` del boceto, hasta que haya logo definitivo.
- El botón de mostrar/ocultar contraseña es la única pieza de JavaScript propio (unas líneas en `app.js`).
- Sin "recordarme" ni "olvidé mi contraseña": el aviso "¿Problemas para acceder? Comuníquese con el Departamento de Sistemas" se mantiene.
- Colores: el boceto usa la paleta de Material/Tailwind y la intranet usa `tokens.css`; no se agregan tokens nuevos. Equivalencias: `#435aa4` → `--color-secondary` (etiqueta "INTRANET LC", ícono del aviso); `#0b1c30` → `--color-text`; `#454650` → `--color-text-muted` (algo más claro); `#eff4ff` → `--color-primary-soft` (fondo de campos y aviso); `#d3e4fe` y `#6b7280` → `--color-border` (borde del aviso y de los campos); `#ba1a1a` → `--color-danger` (asterisco de obligatorio).
- Fondo: el degradado (`#eef2f9`, `#e5ecf8`, `#dde6f5`) y las manchas difuminadas se derivan de los tokens con `color-mix` (por ejemplo `color-mix(in srgb, var(--color-primary) 6%, var(--color-bg))`), sin colores fijos.
- Sombras: la tarjeta y la barra superior usan las sombras de Bootstrap (`shadow-lg` y `shadow`), no las exactas del boceto.

## 005-empleados / `empleados`

- La pestaña **"Cuentas de Usuarios de Sistema"** **no** se construye en la 005: se agrega en la spec 006 y solo se muestra con el permiso `users.view` (TI). Hasta entonces, y para quien no tenga ese permiso, la pantalla es solo "Directorio de Empleados".
- La barra lateral y la barra superior **no** son de esta spec: son el `base.html` de la 001.
- Filtros: búsqueda (nombre, puesto o correo), **sucursal** y departamento; "Limpiar filtros". Paginación de 12 por página. Todo con HTMX (la lista se actualiza sin recargar).
- Tarjeta: nombre, puesto, fecha de nacimiento y edad, correo y teléfono empresariales, departamento, sucursal, número de empleado: la ven todos (decisión 30). "Ver expediente" y el menú ⋮ (editar, dar de baja) solo aparecen para RH y TI; el resto no los ve.
- "+ Nuevo Empleado" solo aparece con `employees.manage` (`{% if_can %}`).
- **"Ver expediente" queda deshabilitado en la spec 005**, para quienes lo ven (RH y TI). La pantalla real (los documentos del empleado) es la spec 007; el usuario ya tiene su boceto, que se agrega al repositorio al especificarla. No inventarla.

## 005-empleados / `empleados-modal`

- Patrón HTMX: el botón carga el parcial `_formulario.html` dentro de un modal de Bootstrap; si hay errores, Django devuelve el mismo parcial con los mensajes, sin cerrar el modal.
- **Campos del boceto:** nombre, apellido, correo empresarial, teléfono empresarial, departamento, sucursal.
- **Campos que faltan en el boceto y sí van:** número de empleado, puesto, fecha de nacimiento, fecha de ingreso y jefe directo.
- El **correo empresarial es el mismo con el que el empleado entrará a la intranet** (debe ser único).

## 006-catalogo-usuarios / `usuarios`

- **Solo lectura**, visible solo con `users.view` (TI). Es la pestaña "Cuentas de Usuarios de Sistema" de la pantalla de empleados.
- **"+ Nuevo Usuario"** es un enlace a `/admin` (alta de cuenta), no un modal.
- **Menú ⋮ de cada tarjeta → "Configurar"**: enlace a la página de esa cuenta en `/admin` (roles, desactivar, restablecer contraseña).
- Tarjeta: **nombre de usuario** y, si tiene empleado, su **correo** (decisión 28), roles, empleado asociado, departamento, sucursal, estado (activa/inactiva), ID.
- Filtros: búsqueda (correo o nombre del empleado) y rol. Paginación de 12.
- En `/admin`, el enlace "Ver sitio" regresa a este catálogo.

## Pantallas sin boceto

No inventan estilo: usan `design/tokens.md`, el layout base y el patrón de una pantalla ya aprobada, que su `spec.md` indica como referencia visual (con la ruta de su captura en `specs/NNN-*/capturas/`):

| Tipo de pantalla | Patrón a reutilizar |
|---|---|
| Listado con filtros y paginación | Directorio de empleados (005) |
| Alta o edición | Modal de empleado (005), con errores en línea |
| Catálogo de solo lectura | Catálogo de usuarios (006) |
| Detalle | El que defina la 007 ("Ver expediente") cuando exista |

Si una pantalla nueva no encaja en ningún patrón, conviene pedir un boceto antes de especificarla.

## Descartados

- "Modal nuevo usuario": las cuentas se crean en `/admin`.
- Sistema de diseño "Corporate Modern Enterprise HR": se eligió "Enterprise Governance".
