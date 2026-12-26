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
- Clic en el logo esconde o muestra la barra lateral, en cualquier tamaño (no está en el boceto). Con la lateral escondida, la barra superior y el contenido ocupan todo el ancho; la medición se hace con la lateral visible. En el teléfono (menos de 768 px) la lateral va encima del contenido (spec 001, FR-027).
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
- Filtros: búsqueda (nombre, puesto o correo), **sucursal** y departamento; "Limpiar filtros". Paginación de 12 por página; el selector "Mostrar" permite 6, 12, 24 o 48. Todo con HTMX (la lista se actualiza sin recargar).
- Tarjeta: nombre, puesto, fecha de nacimiento y edad, correo y teléfono empresariales, departamento, sucursal, número de empleado: la ven todos (decisión 30). "Ver expediente" y el menú ⋮ (editar y dar de baja; en los dados de baja, editar y reactivar) solo aparecen para RH y TI; el resto no los ve.
- "+ Nuevo Empleado" solo aparece con `employees.manage` (`{% if_can %}`).
- **"Ver expediente" queda deshabilitado en la spec 005**, para quienes lo ven (RH y TI). La pantalla real (los documentos del empleado) es la spec 007; el usuario ya tiene su boceto, que se agrega al repositorio al especificarla. No inventarla.

Referencia: `005-empleados/empleados.html`. Selectores comprobados con ego-browser a 1920×1080. `V` = `#view-employees`; `T` = `V > div:nth-child(2) > div:first-child` (la primera tarjeta).

**Mapa de elementos**

| Elemento | En el boceto (`empleados.html`) | En la intranet |
|---|---|---|
| Barra de pestañas | `div:has(> div > #tab-employees)` | `[data-ui="directory-tabs"]` |
| Pestaña "Directorio de Empleados" | `#tab-employees` | `[data-ui="directory-tab"]` |
| Contador de empleados | `#badge-employees-count` | `[data-ui="directory-count"]` |
| Franja de filtros | `div:has(> div > div > div > #filter-search-input)` | `[data-ui="filters"]` |
| Búsqueda | `#filter-search-input` | `[data-ui="filter-search"]` |
| Filtro de sucursal | `#filter-branch` | `[data-ui="filter-branch"]` |
| Filtro de departamento | `#filter-dept` | `[data-ui="filter-department"]` |
| Filtro de estado (solo RH y TI) | no existe | `[data-ui="filter-status"]` |
| Limpiar filtros | `#btn-reset-filters` | `[data-ui="filters-reset"]` |
| "+ Nuevo Empleado" | `#btn-create-record` | `[data-ui="employee-new"]` |
| Título de la lista | `V > div:nth-child(1) > div:nth-child(1) > span:nth-child(1)` | `[data-ui="list-title"]` |
| "Mostrando X de Y" | `V > div:nth-child(1) > div:nth-child(1) > span:nth-child(2)` | `[data-ui="list-count"]` |
| "Ordenar por" | `V > div:nth-child(1) > div:nth-child(2)` | `[data-ui="list-order"]` |
| Rejilla | `V > div:nth-child(2)` | `[data-ui="employee-grid"]` |
| Tarjeta | `T` | `[data-ui="employee-card"]` |
| Menú ⋮ | `T button:has(> span:only-child)` | `[data-ui="card-menu"]` |
| "Editar" (menú ⋮ abierto) | no existe | `[data-ui="card-edit"]` |
| "Dar de baja" (menú ⋮ abierto, después de "Editar") | no existe | `[data-ui="card-deactivate"]` |
| "Reactivar" (en los dados de baja, en lugar de "Dar de baja") | no existe | `[data-ui="card-reactivate"]` |
| Etiqueta "Dado de baja" (pie de la tarjeta) | no existe | `[data-ui="card-status"]` |
| Silueta | `T .w-14.h-14` | `[data-ui="card-avatar"]` |
| Nombre | `T h3` | `[data-ui="card-name"]` |
| Puesto | `T h3 + span` | `[data-ui="card-position"]` |
| Datos (cinco líneas) | `T .space-y-2\.5` | `[data-ui="card-data"]` |
| Nacimiento y edad | `T .space-y-2\.5 > div:nth-child(1)` | `[data-ui="card-birth"]` |
| Correo | `T .space-y-2\.5 > div:nth-child(2)` | `[data-ui="card-email"]` |
| Teléfono | `T .space-y-2\.5 > div:nth-child(3)` | `[data-ui="card-phone"]` |
| Departamento | `T .space-y-2\.5 > div:nth-child(4)` | `[data-ui="card-department"]` |
| Sucursal | `T .space-y-2\.5 > div:nth-child(5)` | `[data-ui="card-branch"]` |
| Número de empleado | `T > div:last-child > span` | `[data-ui="card-number"]` |
| "Ver expediente" | `T > div:last-child > button` | `[data-ui="card-record"]` |
| Paginación | `V > div:nth-child(3)` | `[data-ui="pagination"]` |
| Selector "Mostrar" | `V > div:nth-child(3) select` | `[data-ui="page-size"]` |
| Página actual | `V > div:nth-child(3) .bg-primary-container` | `[data-ui="page-item"][aria-current="page"]` |

Medidas del boceto a 1920×1080 (x, y · ancho×alto): barra de pestañas 288,88 · 1600×64; franja de filtros 288,176 · 1600×76; campos 304/711/1118,192 · 399×44; "+ Nuevo Empleado" 1678,192 · 195×44; título de la lista 288,276; rejilla 288,316, tarjetas de 382×315 (radio 16) con 24 de separación; silueta 56×56; "Ver expediente" 137×28; paginación 1600×68.

**Diferencias intencionales**
- Con una sola pestaña, esta ocupa todo el ancho de la barra hasta la 006.
- RH y TI tienen un filtro más, "Estado" (Activos / Dados de baja; empieza en "Activos", ícono `how_to_reg`), después del de departamento: los campos de la franja se reparten el ancho entre cuatro, así que los anchos y posiciones de campo del boceto (399 px) no se comparan. A 1920 px los cuatro y los dos botones caben en una fila. "Limpiar filtros" vuelve a "Activos".
- Con "Dados de baja" el título es "Colaboradores Dados de Baja". El contador de la pestaña sigue contando a los activos.
- Las tarjetas de los dados de baja llevan la etiqueta "Dado de baja" al pie, junto al número, en `--color-danger-soft` con `--color-danger`, y su menú ⋮ ofrece "Editar" y "Reactivar" (ícono `person_check`).
- El pie de la tarjeta no parte sus textos: con un número largo, o con la etiqueta en una tarjeta angosta (cerca de 330 px de ancho o menos), "Ver expediente" baja a una segunda fila, a la derecha, y la tarjeta crece unos 26 px.
- "Ordenar por: Nombre (A-Z)" es solo texto: el orden no se puede cambiar.
- La búsqueda dice "Buscar por nombre, puesto o correo…" (el boceto dice "cargo").
- Todas las tarjetas llevan la silueta: la foto entra en la 007.
- Quien no es RH ni TI no ve "+ Nuevo Empleado", ⋮ ni "Ver expediente"; los filtros ocupan el espacio del botón.
- Medido en la 005, T511 (1920×1080, `specs/005-empleados/capturas/`): posiciones, tamaños, radios y fuentes dentro de ±2 px. El boceto oculta la barra de desplazamiento del navegador; con ella a la vista, el contenido mide 15 px menos y las tarjetas 378 px. Sin "Ver expediente", la tarjeta mide 301 px de alto, no 315.
- Colores: la etiqueta "Mostrando X de Y" y "Ver expediente" usan `--color-primary-soft` con `--color-primary`; el fondo de los campos es `--color-bg`; los textos secundarios, `--color-text-muted`. La barra de la pestaña no lleva la sombra interior del boceto.
- La rejilla cambia de columnas según el ancho que deja la barra lateral, no según el de la pantalla: a 1366 px son 3 con la lateral abierta y 4 sin ella.
- Menú ⋮ (T520): el botón coincide con el boceto (32×32, a 16 px de las esquinas). El boceto no lo muestra abierto: es el desplegable de Bootstrap con los tokens, texto de 12 px e ícono de 18 px, alineado con la derecha del botón.

## 005-empleados / `empleados-modal`

- Patrón HTMX: el botón carga el parcial `_formulario.html` dentro de un modal de Bootstrap; si hay errores, Django devuelve el mismo parcial con los mensajes, sin cerrar el modal.
- **Campos del boceto:** nombre, apellido, correo empresarial, teléfono empresarial, departamento, sucursal.
- **Campos que faltan en el boceto y sí van:** número de empleado, puesto, fecha de nacimiento, fecha de ingreso y jefe directo.
- El **correo empresarial es el mismo con el que el empleado entrará a la intranet** (debe ser único).
- **La misma ventana sirve para editar**: cambian el título ("Editar Empleado"), su ícono (`edit`), la descripción ("Actualice la información del colaborador en el sistema."), el botón ("Guardar Cambios") y que los datos ya están cargados.

Referencia: `005-empleados/empleados-modal.html`. Selectores comprobados con ego-browser a 1920×1080. `M` = `div:has(> #new-employee-form)`; `F` = `#new-employee-form`.

**Mapa de elementos**

| Elemento | En el boceto (`empleados-modal.html`) | En la intranet |
|---|---|---|
| Ventana | `M` | `[data-ui="employee-modal"]` |
| Encabezado | `M > div:first-child` | `[data-ui="modal-header"]` |
| Título | `M h2` | `[data-ui="modal-title"]` |
| Descripción | `M > div:first-child p` | `[data-ui="modal-description"]` |
| Botón X | `M > div:first-child > button` | `[data-ui="modal-close"]` |
| Formulario | `F` | `[data-ui="employee-form"]` |
| Campos (dos columnas) | `F > div:nth-child(2)` | `[data-ui="form-fields"]` |
| Etiqueta (nombre) | `F > div:nth-child(2) > div:nth-child(1) > label` | `[data-ui="first-name-label"]` |
| Nombre | `#input-nombre` | `[data-ui="first-name-input"]` |
| Apellidos | `#input-apellido` | `[data-ui="last-name-input"]` |
| Correo empresarial | `#input-correo` | `[data-ui="email-input"]` |
| Teléfono empresarial | `#input-telefono` | `[data-ui="phone-input"]` |
| Departamento | `#input-departamento` | `[data-ui="department-input"]` |
| Sucursal | `#input-sucursal` | `[data-ui="branch-input"]` |
| Número de empleado | no existe | `[data-ui="employee-number-input"]` |
| Puesto | no existe | `[data-ui="position-input"]` |
| Fecha de nacimiento (tres listas) | no existe | `[data-ui="birth-date-input"]` |
| Fecha de ingreso (tres listas) | no existe | `[data-ui="hire-date-input"]` |
| Jefe directo | no existe | `[data-ui="manager-input"]` |
| Error de un campo | `#error-correo` | `[data-ui="field-error"]` |
| Pie | `F > div:last-child` | `[data-ui="modal-footer"]` |
| "Cancelar" | `F > div:last-child > button:nth-child(1)` | `[data-ui="modal-cancel"]` |
| "Registrar Empleado" | `F > div:last-child > button:nth-child(2)` | `[data-ui="modal-submit"]` |

Medidas del boceto a 1920×1080: ventana de 576 de ancho (radio 16), encabezado de 93 de alto, campos de 251×40 (radio 12) en dos columnas con 16 de separación, "Cancelar" 94×40 y "Registrar Empleado" 176×40.

**Diferencias intencionales**
- Sin el bloque "Foto de perfil" (`F > div:nth-child(1)`): entra en la 007 (P23).
- La ventana es más alta que la del boceto por los cinco campos que se agregan; el alto no se compara. Los campos nuevos repiten el tamaño y el estilo de los del boceto.
- Orden de los campos, por filas: número de empleado y puesto; nombre y apellidos; correo y teléfono; nacimiento e ingreso; departamento y sucursal; jefe directo. La posición de los campos del boceto cambia; su tamaño, no.
- Jefe directo ocupa toda la fila (las dos columnas y su separación). Cada opción se lee "Ana López (E-0001)" y la primera es "Sin jefe directo".
- Íconos y textos de ejemplo de los campos nuevos: número de empleado, `tag` y "1024"; puesto, `work` y "Puesto del empleado"; jefe directo, `supervisor_account`.
- La etiqueta dice "Apellidos" (el boceto, "Apellido").
- Cada fecha son tres listas (día, mes con nombre, año) dentro del ancho de una columna (251 px), con el alto, el borde y el radio de los demás campos; sin ícono dentro.
- Bajo el correo hay un texto de ayuda ("Es el correo con el que la persona entra a la intranet.", FR-017 de la 005). Con error, el mensaje va pegado al campo y la ayuda queda debajo.
- Cada lista de fecha lleva la misma flecha que las demás listas (`expand_more`), más pequeña.
- Si el contenido no cabe en la pantalla, la barra de desplazamiento resta unos 7 px a cada columna.

**Ventana de baja** (T523; sin boceto): encabezado, pie, rellenos y ancho de la ventana de alta, que es la referencia con la que se miden.

| Elemento | En la intranet |
|---|---|
| Ventana | `[data-ui="deactivate-modal"]` |
| Encabezado, título, descripción y X | `[data-ui="modal-header"]`, `modal-title`, `modal-description`, `modal-close` |
| Pregunta de confirmación | `[data-ui="confirm-question"]` |
| Consecuencias (lista) | `[data-ui="consequences"]` |
| Motivo del bloqueo | `[data-ui="block-reason"]` |
| Pie, "Cancelar"/"Cerrar" y "Dar de baja" | `[data-ui="modal-footer"]`, `modal-cancel`, `modal-submit` |

- Título "Dar de Baja Empleado", ícono `person_off`, descripción "Revise las consecuencias antes de confirmar.".
- Pregunta: "¿Dar de baja a Ana López (E-0100)?". Consecuencias: "Dejará de aparecer en el directorio general."; solo con cuenta activa, "Su cuenta se desactivará y ya no podrá entrar a la intranet."; solo si es jefe directo de personas activas, "3 personas tienen a este empleado como jefe directo. Conservarán el vínculo hasta que se les asigne otro jefe." (o "1 persona tiene a este empleado como jefe directo. Conservará el vínculo hasta que se le asigne otro jefe."); y "Sus datos no se borran.".
- Pie: "Cancelar" (secundario, con el foco inicial) y "Dar de baja" en `--color-danger` con el ícono `person_off`.
- **Variante bloqueada** (uno mismo, una persona de TI cuando quien actúa no lo es, o alguien ya dado de baja): descripción "No se puede dar de baja a este empleado.", el nombre y el motivo ("No puedes darte de baja a ti mismo.", "Solo una persona de TI puede dar de baja a otra persona de TI." o "Este empleado ya está dado de baja."); sin consecuencias y solo "Cerrar" al pie (y la X).

**Ventana de reactivación** (T527; sin boceto): encabezado, pie, rellenos y ancho de la ventana de alta.

| Elemento | En la intranet |
|---|---|
| Ventana | `[data-ui="reactivate-modal"]` |
| Encabezado, título, descripción y X | `[data-ui="modal-header"]`, `modal-title`, `modal-description`, `modal-close` |
| Pregunta de confirmación | `[data-ui="confirm-question"]` |
| Consecuencias (lista) | `[data-ui="consequences"]` |
| Motivo del bloqueo | `[data-ui="block-reason"]` |
| Pie, "Cancelar"/"Cerrar" y "Reactivar" | `[data-ui="modal-footer"]`, `modal-cancel`, `modal-submit` |

- Título "Reactivar Empleado", ícono `person_check`, descripción "Revise las consecuencias antes de confirmar.".
- Pregunta: "¿Reactivar a Ana López (E-0100)?". Consecuencias: "Volverá al directorio de todos con los datos que tenía."; solo si tiene cuenta, "Su cuenta seguirá desactivada hasta que TI la active.".
- Pie: "Cancelar" (secundario, con el foco inicial) y "Reactivar" en el estilo principal (`--color-primary`, como el del alta) con el ícono `person_check`.
- **Variante bloqueada** (alguien que ya está activo): descripción "No se puede reactivar a este empleado.", el nombre y "Este empleado ya está activo."; solo "Cerrar" al pie (y la X).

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
| Campo de fecha | Tres listas: día, mes con nombre y año (005; `docs/ARQUITECTURA.md` §9.5) |
| Catálogo de solo lectura | Catálogo de usuarios (006) |
| Detalle | El que defina la 007 ("Ver expediente") cuando exista |

Si una pantalla nueva no encaja en ningún patrón, conviene pedir un boceto antes de especificarla.

## Descartados

- "Modal nuevo usuario": las cuentas se crean en `/admin`.
- Sistema de diseño "Corporate Modern Enterprise HR": se eligió "Enterprise Governance".
