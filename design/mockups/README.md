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

- La segunda pestaña del boceto **no** se construyó en la 005: la agrega la spec 006 como "Usuarios en sistema" (sección 006) y solo se muestra con el permiso `users.view` (TI). Para quien no tenga ese permiso, la pantalla es solo "Directorio de Empleados".
- La barra lateral y la barra superior **no** son de esta spec: son el `base.html` de la 001.
- Filtros: búsqueda (nombre, puesto o correo), **sucursal** y departamento; "Limpiar filtros". Paginación de 12 por página; el selector "Mostrar" permite 6, 12, 24 o 48. Todo con HTMX (la lista se actualiza sin recargar).
- Tarjeta: nombre, puesto, fecha de nacimiento y edad, correo y teléfono empresariales, departamento, sucursal, número de empleado: la ven todos (decisión 30). "Ver expediente" y el menú ⋮ (editar y dar de baja; en los dados de baja, editar y reactivar) solo aparecen para RH y TI; el resto no los ve.
- "+ Nuevo Empleado" solo aparece con `employees.manage` (`{% if_can %}`).
- **"Ver expediente"** estuvo deshabilitado hasta la spec 007; desde entonces abre el expediente (sección `007-expedientes / expediente`). Lo ven RH y TI.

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
- Sin `users.view` hay una sola pestaña, que ocupa todo el ancho de la barra; con él, desde la 006, son dos del mismo ancho.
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

- Es la pestaña **"Usuarios en sistema"** de "Empleados/Usuarios", visible solo con `users.view` (TI). La barra lateral y la superior son el `base.html` de la 001.
- **"+ Nuevo Usuario"** y el menú ⋮ de cada tarjeta solo aparecen con `users.manage`. Abren ventanas en la intranet (spec 006); no enlazan a `/admin`.
- Menú ⋮: en una cuenta activa, "Editar" (`edit`), "Restablecer contraseña" (`lock_reset`) y "Desactivar" (`person_off`); en una desactivada, "Editar" y "Activar" (`person_check`); en la tarjeta propia, solo "Editar".
- Filtros: búsqueda (usuario, nombre o correo), rol, sucursal, departamento y estado ("Activas", valor inicial, o "Desactivadas"); "Limpiar filtros". Paginación como la del directorio.
- Tarjeta: nombre de usuario, roles, nombre del empleado, correo, último acceso, departamento, sucursal y número de empleado.
- En `/admin`, el enlace "Ver el sitio" lleva a esta pestaña.

Referencia: `006-catalogo-usuarios/usuarios.html`. Selectores comprobados con ego-browser a 1920×1080, con la página recién cargada (en el boceto, pulsar la pestaña de usuarios oculta la lista). `V` = `#view-employees` (en este boceto contiene las cuentas); `T` = `V > div:nth-child(2) > div:first-child` (la primera tarjeta).

**Mapa de elementos**

| Elemento | En el boceto (`usuarios.html`) | En la intranet |
|---|---|---|
| Barra de pestañas | `div:has(> div > #tab-employees)` | `[data-ui="directory-tabs"]` |
| Pestaña "Directorio de Empleados" | `#tab-employees` | `[data-ui="directory-tab"]` |
| Contador de empleados | `#badge-employees-count` | `[data-ui="directory-count"]` |
| Pestaña "Usuarios en sistema" | `#tab-users` | `[data-ui="users-tab"]` |
| Contador de usuarios | `#badge-users-count` | `[data-ui="users-count"]` |
| Franja de filtros | `div:has(> div > div > div > #filter-search-input)` | `[data-ui="filters"]` |
| Búsqueda | `#filter-search-input` | `[data-ui="filter-search"]` |
| Filtro de rol | `#filter-role` | `[data-ui="filter-role"]` |
| Filtro de sucursal | no existe | `[data-ui="filter-branch"]` |
| Filtro de departamento | no existe | `[data-ui="filter-department"]` |
| Filtro de estado | no existe | `[data-ui="filter-status"]` |
| Limpiar filtros | `#btn-reset-filters` | `[data-ui="filters-reset"]` |
| "+ Nuevo Usuario" | `#btn-create-record` | `[data-ui="user-new"]` |
| Título de la lista | `V > div:nth-child(1) > div:nth-child(1) > span:nth-child(1)` | `[data-ui="list-title"]` |
| "Mostrando X de Y" | `V > div:nth-child(1) > div:nth-child(1) > span:nth-child(2)` | `[data-ui="list-count"]` |
| "Ordenar por" | `V > div:nth-child(1) > div:nth-child(2)` | `[data-ui="list-order"]` |
| Rejilla | `V > div:nth-child(2)` | `[data-ui="user-grid"]` |
| Tarjeta | `T` | `[data-ui="user-card"]` |
| Menú ⋮ | `T button:has(> span:only-child)` | `[data-ui="card-menu"]` |
| "Editar" (menú ⋮ abierto) | no existe | `[data-ui="card-edit"]` |
| "Restablecer contraseña" (menú ⋮ abierto) | no existe | `[data-ui="card-reset-password"]` |
| "Desactivar" (menú ⋮ abierto) | no existe | `[data-ui="card-deactivate"]` |
| "Activar" (en las desactivadas) | no existe | `[data-ui="card-activate"]` |
| Silueta | `T .w-14.h-14` | `[data-ui="card-avatar"]` |
| Nombre de usuario | `T h3` | `[data-ui="card-username"]` |
| Roles | `T h3 + span` | `[data-ui="card-roles"]` |
| Datos (cinco líneas) | `T .space-y-2\.5` | `[data-ui="card-data"]` |
| Empleado | `T .space-y-2\.5 > div:nth-child(1)` | `[data-ui="card-employee"]` |
| Correo | `T .space-y-2\.5 > div:nth-child(2)` | `[data-ui="card-email"]` |
| Último acceso (en el boceto, teléfono) | `T .space-y-2\.5 > div:nth-child(3)` | `[data-ui="card-last-access"]` |
| Departamento | `T .space-y-2\.5 > div:nth-child(4)` | `[data-ui="card-department"]` |
| Sucursal | `T .space-y-2\.5 > div:nth-child(5)` | `[data-ui="card-branch"]` |
| Número de empleado | `T > div:last-child > span` | `[data-ui="card-number"]` |
| Etiqueta "Desactivada" (pie de la tarjeta) | no existe | `[data-ui="card-status"]` |
| Paginación | `V > div:nth-child(3)` | `[data-ui="pagination"]` |
| Selector "Mostrar" | `V > div:nth-child(3) select` | `[data-ui="page-size"]` |
| Página actual | `V > div:nth-child(3) .bg-primary-container` | `[data-ui="page-item"][aria-current="page"]` |

Medidas del boceto a 1920×1080 (x, y · ancho×alto): barra de pestañas 288,88 · 1600×64 (radio 16), cada pestaña 790×52 (radio 12) en x 294 y 1092; franja de filtros 288,176 · 1600×76; búsqueda 304,192 · 816×44 y rol 1128,192 · 404×44 (radio 12); "Limpiar filtros" 1548,192 · 137×44; "+ Nuevo Usuario" 1692,192 · 180×44; título de la lista 288,276; rejilla 288,316, tarjetas de 382×301 (radio 16) con 24 de separación; silueta 56×56; menú ⋮ 32×32, a 16 px de las esquinas; datos 334×134 (líneas de 18 cada 28); paginación 288,966 · 1600×68.

**Diferencias intencionales**
- La pestaña y el título de la lista dicen "Usuarios en sistema" (el boceto, "Cuentas de Usuarios de Sistema" y "Usuarios de Sistema Activos"), con cualquier estado elegido.
- El tercer renglón es el último acceso (ícono `schedule`), no el teléfono: "Último acceso: 24 diciembre 2026" o "Nunca ha entrado".
- Al pie va el número de empleado ("ID: 1024"), no "ID: USR-0000"; sin empleado, "Sin empleado".
- Hay tres filtros más que en el boceto: sucursal, departamento y estado. Los campos se reparten la franja, así que sus anchos y posiciones (búsqueda 816 px, rol 404 px) no se comparan; con menos ancho pasan a más filas, sin desplazamiento horizontal.
- El filtro de rol empieza en "Todos los roles" (el boceto, "Rol en el sistema").
- La búsqueda dice "Usuario, nombre o correo…" (el boceto, "Buscar por nombre de usuario o empleado..."): con cinco campos y "+ Nuevo Usuario" en una fila, un texto más largo se recorta.
- La pestaña que no está activa y su contador usan una mezcla de `--color-text` y `--color-text-muted`: el gris solo no llega al contraste de 4.5:1 sobre el fondo de la barra.
- Varios roles van juntos en la etiqueta, separados por " · "; una etiqueta larga se recorta y se lee completa al pasar el cursor.
- La silueta es de un solo color, el del directorio (el boceto alterna dos).
- Las cuentas desactivadas llevan al pie la etiqueta "Desactivada" en `--color-danger-soft` con `--color-danger`; si además su empleado está dado de baja, el nombre va seguido de "(dado de baja)".
- El menú ⋮ no está abierto en el boceto: es el del directorio (005), con las opciones de arriba.
- "Ordenar por: Nombre de usuario (A-Z)" es solo texto: el orden no se puede cambiar.
- Sin `users.manage` no hay "+ Nuevo Usuario" ni ⋮; los filtros ocupan el espacio del botón.

**Ventana de alta y edición** (sin boceto): la ventana de empleados (005), con su encabezado, campos, pie y ancho; referencia `specs/005-empleados/capturas/ventana-alta.png` y `ventana-edicion.png`.

| Elemento | En la intranet |
|---|---|
| Ventana | `[data-ui="user-modal"]` |
| Encabezado, título, descripción y X | `[data-ui="modal-header"]`, `modal-title`, `modal-description`, `modal-close` |
| Formulario y campos | `[data-ui="user-form"]`, `form-fields` |
| Nombre de usuario | `[data-ui="username-input"]` |
| Empleado | `[data-ui="employee-input"]` |
| Nombre y apellidos (solo con "Sin empleado") | `[data-ui="first-name-input"]`, `last-name-input` |
| Roles (casillas) | `[data-ui="roles-input"]` |
| Aviso de contraseña nueva al cambiar de empleado | `[data-ui="employee-notice"]` |
| Aviso del rol TI | `[data-ui="it-role-notice"]` |
| Error de un campo | `[data-ui="field-error"]` |
| Aviso de que los datos cambiaron | `[data-ui="form-error"]` |
| Pie, "Cancelar" y "Registrar Usuario"/"Guardar Cambios" | `[data-ui="modal-footer"]`, `modal-cancel`, `modal-submit` |

- Alta: título "Nuevo Usuario", ícono `person_add`, descripción "Registre el acceso de una persona a la intranet.", botón "Registrar Usuario".
- Edición: título "Editar Usuario", ícono `edit`, descripción "Actualice la cuenta de acceso.", botón "Guardar Cambios", con los datos cargados.
- Campos en orden: nombre de usuario, empleado y roles. "Empleado" ocupa todo el ancho; cada opción se lee "Ana López (1024)", además de "Sin empleado". "Nombre" y "Apellidos" aparecen debajo, en dos columnas, solo con "Sin empleado".
- En la edición de una cuenta con empleado, bajo "Empleado" se lee "Si lo cambia o lo quita, se generará una contraseña nueva."; al guardar ese cambio, la ventana pasa a "Contraseña nueva". En la cuenta propia, el empleado que ya tiene se ve deshabilitado (FR-037).
- El rol Empleado no aparece entre las casillas. Junto a TI: "Da acceso total, también a la consola.". En la cuenta propia, las casillas se ven deshabilitadas.
- Los errores van en `--color-danger` con ícono bajo su campo.

**Contraseña a la vista** (sin boceto): dentro de la misma ventana, tras el alta, el restablecimiento o el cambio de empleado.

| Elemento | En la intranet |
|---|---|
| Contenido | `[data-ui="user-password"]` |
| Encabezado, título y descripción (sin X) | `[data-ui="modal-header"]`, `modal-title`, `modal-description` |
| Nombre de usuario | `[data-ui="password-username"]` |
| Contraseña | `[data-ui="password-value"]` |
| Aviso | `[data-ui="password-notice"]` |
| Pie y "Listo" | `[data-ui="modal-footer"]`, `modal-submit` |

- Título "Contraseña inicial" en el alta y "Contraseña nueva" en los demás casos, ícono `key`, descripción "Entregue estos datos a la persona.".
- Usuario y contraseña en texto grande y seleccionable. Aviso: "Se muestra una sola vez; entréguela a la persona de forma segura.".
- Un único botón, "Listo", en `--color-primary`. Sin X; no se cierra con Escape ni con un clic fuera.

**Ventanas de confirmación** (sin boceto): encabezado, pie, rellenos y ancho de las de baja y reactivación de la 005 (`specs/005-empleados/capturas/ventana-baja.png` y `ventana-reactivar.png`).

| Elemento | En la intranet |
|---|---|
| Ventana de restablecer contraseña | `[data-ui="reset-password-modal"]` |
| Ventana de desactivar | `[data-ui="deactivate-modal"]` |
| Ventana de activar | `[data-ui="activate-modal"]` |
| Encabezado, título, descripción y X | `[data-ui="modal-header"]`, `modal-title`, `modal-description`, `modal-close` |
| Pregunta de confirmación | `[data-ui="confirm-question"]` |
| Consecuencias (lista) | `[data-ui="consequences"]` |
| Motivo del bloqueo | `[data-ui="block-reason"]` |
| Pie, "Cancelar"/"Cerrar" y el botón de la acción | `[data-ui="modal-footer"]`, `modal-cancel`, `modal-submit` |

- Las tres llevan la descripción "Revise las consecuencias antes de confirmar." y "Cancelar" en el estilo secundario, con el foco inicial. La pregunta nombra el usuario y la persona.
- **Restablecer:** título "Restablecer Contraseña", ícono `lock_reset`, "¿Restablecer la contraseña de ana.lopez (Ana López)?". Consecuencias: "La contraseña actual dejará de servir." y "Se cerrarán sus sesiones.". Botón "Restablecer" en `--color-primary`.
- **Desactivar:** título "Desactivar Usuario", ícono `person_off`, "¿Desactivar a ana.lopez (Ana López)?". Consecuencias: "La persona ya no podrá entrar a la intranet.", "Se cerrarán sus sesiones." y, solo si su empleado está activo, "Seguirá en el directorio de empleados.". Botón "Desactivar" en `--color-danger`.
- **Activar:** título "Activar Usuario", ícono `person_check`, "¿Activar a ana.lopez (Ana López)?". Consecuencia: "Entrará con su contraseña de siempre.". Botón "Activar" en `--color-primary`.
- **Variante bloqueada** (sin consecuencias y solo "Cerrar", además de la X), con la descripción "No se puede restablecer la contraseña de esta cuenta.", "No se puede desactivar esta cuenta." o "No se puede activar esta cuenta.": al restablecer en una cuenta desactivada, "Esta cuenta está desactivada; actívela primero."; al activar una cuenta cuyo empleado está dado de baja, "El empleado de esta cuenta está dado de baja; reactívalo primero en el directorio."; si la cuenta cambió de estado, "Esta cuenta ya está activa." o "Esta cuenta ya está desactivada.".

## 007-expedientes / `expediente`

- Se abre con "Ver expediente" desde la tarjeta del directorio; solo con `documents.view` (RH y TI). Define el patrón de las pantallas de **detalle**.
- Dos listas independientes, "Personales" y "Responsivas", cada una con su propio catálogo. Al cambiar de pestaña, buscar o filtrar, el visor conserva el documento abierto.
- "Salir" vuelve al directorio con la búsqueda, los filtros y la página que tenía.
- El documento dibujado en el visor (folio, logotipo, firmas, "Página 1 de 3") es un ejemplo: ahí va el archivo real.

Referencia: `007-expedientes/expediente.html`. Selectores comprobados con ego-browser a 1920×1080. `C` = `main > div:nth-child(2)`; `L` = `C > section:nth-child(1)`; `W` = `C > *:nth-child(2)`; `D` = `#document-list`.

**Mapa de elementos**

| Elemento | En el boceto (`expediente.html`) | En la intranet |
|---|---|---|
| Título | `main h1` | `[data-ui="record-title"]` |
| Nombre y número | `main h1 + p` | `[data-ui="record-employee"]` |
| "Salir" | `main > div:nth-child(1) button` | `[data-ui="record-exit"]` |
| Panel de la lista | `L` | `[data-ui="record-list-panel"]` |
| Pestaña "Personales" | `L > div:nth-child(1) > button:nth-child(1)` | `[data-ui="personal-tab"]` |
| Pestaña "Responsivas" | `L > div:nth-child(1) > button:nth-child(2)` | `[data-ui="responsive-tab"]` |
| Búsqueda | `L input` | `[data-ui="document-search"]` |
| Filtro de estado | `L select` | `[data-ui="document-status"]` |
| "Limpiar filtros" | `L select + button` | `[data-ui="document-filters-reset"]` |
| Lista | `D` | `[data-ui="document-list"]` |
| Renglón con archivo | `D > button:nth-child(1)` | `[data-ui="document-item"]` |
| Renglón seleccionado | `D > button:nth-child(1)` | `[data-ui="document-item"][aria-current="true"]` |
| Ícono del renglón | `D > button:nth-child(3) > div:nth-child(1)` | `[data-ui="document-icon"]` |
| Nombre del documento | `D > button:nth-child(3) > div:nth-child(2) > p` | `[data-ui="document-name"]` |
| Formato y fecha | `D > button:nth-child(1) > div:nth-child(2) > p:nth-child(2)` | `[data-ui="document-meta"]` |
| "Pendiente de subir" | `D > button:nth-child(3) > div:nth-child(2) > div > span:nth-child(2)` | `[data-ui="document-pending"]` |
| Panel del visor | `W` | `[data-ui="viewer"]` |
| Encabezado del visor | `W > div:nth-child(1)` | `[data-ui="viewer-header"]` |
| Nombre en el visor | `W > div:nth-child(1) > div:nth-child(1) > *:nth-child(1)` | `[data-ui="viewer-title"]` |
| Formato y fecha en el visor | `W > div:nth-child(1) > div:nth-child(1) > *:nth-child(2)` | `[data-ui="viewer-meta"]` |
| "Descargar" | `W > div:nth-child(1) > div:nth-child(2) > button:nth-child(1)` | `[data-ui="document-download"]` |
| "Eliminar" | `W > div:nth-child(1) > div:nth-child(2) > button:nth-child(2)` | `[data-ui="document-delete"]` |
| "Subir nuevo" | `W > div:nth-child(1) > div:nth-child(2) > button:nth-child(3)` | `[data-ui="document-upload"]` |
| "Generar responsiva" | no existe | `[data-ui="responsive-generate"]` |
| "Subir plantilla" | no existe | `[data-ui="template-upload"]` |
| Barra del zoom (solo imágenes) | `W > div:nth-child(2) > div:nth-child(1)` | `[data-ui="viewer-toolbar"]` |
| Zoom | `W > div:nth-child(2) > div:nth-child(1) > div:nth-child(2)` | `[data-ui="viewer-zoom"]` |
| Área del documento | `W > div:nth-child(2) > div:nth-child(2)` | `[data-ui="viewer-content"]` |
| Visor sin archivo | no existe | `[data-ui="viewer-empty"]` |

Medidas del boceto a 1920×1080: panel de la lista de 552×868 y visor de 1024×868 (radio 12), con 24 de separación; pestañas de 275×50; búsqueda de 526×34; renglón de 520×68, o 77 si está pendiente (radio 8); ícono de 36×36; encabezado del visor de 75 de alto; barra del zoom de 63; "Salir" 79×34, "Descargar" 113×36, "Eliminar" 100×36 y "Subir nuevo" 120×34.

**Diferencias intencionales**
- Tipografía: la del proyecto (Inter, de `tokens.css`). La vista previa se ve con una letra con remates porque el boceto no la cargó.
- Un PDF se muestra con el visor del navegador, con su propio zoom y sus páginas: sin la barra de zoom del boceto ni "Página 1 de 3". La barra de zoom aparece solo con imágenes.
- "Tipo de documento" se sustituye por el formato del archivo: "PDF • 05/01/2027". Un pendiente lleva solo la etiqueta "Pendiente de subir".
- Número de empleado sin el prefijo "EMP-", como en el directorio: "Ana López • ID: 1024".
- En un pendiente, "Descargar" y "Eliminar" aparecen deshabilitados. Al entrar no hay nada seleccionado: el visor dice "Seleccione un documento de la lista.".
- En una responsiva se agregan "Generar responsiva" y "Subir plantilla", con el estilo de "Descargar".
- Con menos de 992 px de ancho, el visor va debajo de la lista.

## 007-expedientes / `alta` (tres pasos)

- La ventana de alta y de edición pasa a tener tres pasos: datos (`alta-1-datos`), documentación (`alta-2-documentos`) y equipos (`alta-3-equipos`). Nada se guarda hasta el botón final.
- El paso 1 es la ventana de la 005, con sus campos, su orden y sus diferencias (sección `005-empleados / empleados-modal`, que manda sobre este boceto), más el bloque "Foto de perfil" y con "Siguiente" en lugar de "Registrar Empleado".

Referencias: `007-expedientes/alta-1-datos.html`, `alta-2-documentos.html` y `alta-3-equipos.html`. Selectores comprobados con ego-browser a 1920×1080. `M` = `div:has(> #new-employee-form)`; `F` = `#new-employee-form`; `P` = `F > div:nth-child(1)`; `G` = `P > div:nth-child(2)`.

**Mapa de elementos** (además de los de `empleados-modal`)

| Elemento | En el boceto | En la intranet |
|---|---|---|
| Bloque "Foto de perfil" | `alta-1`: `P` | `[data-ui="photo-block"]` |
| Foto o silueta | `alta-1`: `P > div:nth-child(1) > div:nth-child(1)` | `[data-ui="photo-preview"]` |
| Ayuda de la foto | `alta-1`: `G > p` | `[data-ui="photo-help"]` |
| "Cargar foto" | `alta-1`: `G > div:nth-child(3) > *:nth-child(1)` | `[data-ui="photo-upload"]` |
| "Eliminar" foto | `alta-1`: `G > div:nth-child(3) > *:nth-child(2)` | `[data-ui="photo-delete"]` |
| Título de la lista | `alta-2` y `alta-3`: `F h3` | `[data-ui="step-title"]` |
| Contador | `alta-2` y `alta-3`: `F h3 + span` | `[data-ui="step-count"]` |
| Casillas | `alta-2` y `alta-3`: `G` | `[data-ui="step-options"]` |
| Una casilla | `alta-2` y `alta-3`: `G > label:nth-child(1)` | `[data-ui="step-option"]` |
| "Cancelar" | los tres: `F > div:last-child > button:nth-child(1)` | `[data-ui="modal-cancel"]` |
| "Anterior" | `alta-2` y `alta-3`: `F > div:last-child > button:nth-child(2)` | `[data-ui="modal-previous"]` |
| "Siguiente" | `alta-1`: `F > div:last-child > button:nth-child(2)`; `alta-2`: `F > div:last-child > button:nth-child(3)` | `[data-ui="modal-next"]` |
| "Registrar Empleado" | `alta-3`: `F > div:last-child > button:nth-child(3)` | `[data-ui="modal-submit"]` |

Medidas del boceto a 1920×1080: bloque de la foto de 518×111 (radio 12) con un círculo de 64; casilla de 39 de alto (radio 12) con el cuadro de 16, en dos columnas con 10 de separación; lista de documentos con un máximo de 380 de alto y desplazamiento propio; "Anterior" 89×40, "Siguiente" 118×40 y "Registrar Empleado" 176×40.

**Diferencias intencionales**
- Los pasos 2 y 3 miden 576 de ancho, como el primero, y no 768 (petición del usuario): la ventana no cambia de ancho al avanzar. Cada casilla mide 251 de ancho y su texto puede ocupar dos renglones.
- Paso 1: los campos, las etiquetas y los mensajes son los de la 005, no los del boceto.
- Las casillas muestran los nombres del catálogo, sin numerarlos.
- En la edición, el título es "Editar Empleado" y el botón final, "Guardar Cambios"; también se recorren los tres pasos.
- El aviso verde del boceto ("¡Colaborador registrado exitosamente en el sistema!") no va: la confirmación es la de la 005.

**Ventanas sin boceto** (encabezado, pie, rellenos y ancho de las de la 005):

| Ventana | Referencia | En la intranet |
|---|---|---|
| Subir o reemplazar un documento, y subir una plantilla | `specs/005-empleados/capturas/ventana-alta.png` | `[data-ui="upload-modal"]` |
| Eliminar un documento | `specs/005-empleados/capturas/ventana-baja.png` | `[data-ui="delete-modal"]` |

En la de subir, el botón del campo de archivo lleva el estilo del proyecto; su texto ("Elegir archivo") lo pone el navegador en su idioma.

**Directorio**: se agrega el filtro "Documentación" (`[data-ui="filter-documents"]`), con la forma del filtro de estado de la 005; y la foto sustituye a la silueta en la tarjeta (`card-avatar`) y en la barra lateral, con el mismo tamaño y recortada en círculo.

## Pantallas sin boceto

No inventan estilo: usan `design/tokens.md`, el layout base y el patrón de una pantalla ya aprobada, que su `spec.md` indica como referencia visual (con la ruta de su captura en `specs/NNN-*/capturas/`):

| Tipo de pantalla | Patrón a reutilizar |
|---|---|
| Listado con filtros y paginación | Directorio de empleados (005) |
| Alta o edición | Modal de empleado (005), con errores en línea |
| Campo de fecha | Tres listas: día, mes con nombre y año (005; `docs/ARQUITECTURA.md` §9.5) |
| Detalle | Expediente del empleado (007): `specs/007-expedientes/capturas/expediente-pdf.png` |

Si una pantalla nueva no encaja en ningún patrón, conviene pedir un boceto antes de especificarla.

## Descartados

- Boceto "Modal nuevo usuario": la ventana de alta de cuentas (006) sigue el patrón de la de empleados.
- Sistema de diseño "Corporate Modern Enterprise HR": se eligió "Enterprise Governance".
