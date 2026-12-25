# Feature Specification: Fundación del proyecto (esqueleto)

**Feature Branch**: `001-fundacion`

**Created**: 2026-11-30

**Status**: Draft

**Input**: User description: "001-fundacion: esqueleto del proyecto, sin funcionalidades de negocio. Sigue docs/ARQUITECTURA.md (§2, §3, §9.2, §11.1) y la constitución. - Proyecto Django 5.2 con uv (pyproject.toml), Python 3.13, settings base/dev/prod que leen todo de variables de entorno, y .env.example. - Conexión a MySQL 8.4 (utf8mb4, sql_mode estricto, CONN_MAX_AGE y CONN_HEALTH_CHECKS); compose.dev.yml con MySQL local. - apps/accounts con el modelo User personalizado (correo como identificador), sin pantallas: debe existir antes de la primera migración. - apps/core con base.html y base_public.html según el layout de design/tokens.md (nombre de usuario, rol y módulos de la barra lateral como marcadores fijos: se llenan en las specs 002 y 004), páginas de error 403/404/500 y un endpoint de salud público para el contenedor. - Sistema de estilos: tokens.css con los valores de design/tokens.md, bootstrap-bridge.css y app.css; Bootstrap 5.3, htmx.min.js, Inter y Material Symbols como archivos locales en static/ (sin CDN ni Google Fonts). - pytest-django, ruff y cobertura configurados; test que falla si hay colores fijos fuera de tokens y temas. - Dockerfile de la app (Gunicorn, 2 workers) y deploy/compose.yml genéricos de referencia para el NAS (se ajustarán con la plantilla del proyecto existente). - GitHub Actions: ruff y pytest en cada push y PR. - Sección Interfaz: referencia visual = barra superior y lateral de design/mockups/005-empleados/empleados.png con las medidas de design/tokens.md; criterios visuales del layout base. Fuera de alcance: login, auditoría, permisos, expedientes y el modelo Theme (van en specs posteriores)."

> **Nota sobre el nivel técnico.** Esta spec es la base técnica del proyecto: sus "usuarios" son
> el equipo de desarrollo, TI (que despliega) y, de forma indirecta, los empleados que verán el
> layout. Por eso nombra el stack fijo de la constitución (art. III) y rutas de
> `docs/ARQUITECTURA.md`; no hay forma de describir un esqueleto sin ellos. El código y la
> configuración exacta van en `plan.md`.

## Clarifications

### Session 2026-11-30

- Q: ¿El endpoint de salud del contenedor debe comprobar también que MySQL responde, o solo que la aplicación está viva? → A: Solo "vida": responde 200 si la app corre, sin consultar la base de datos. Un solo endpoint.
- Q: ¿En pantallas de menos de 1280 px la barra lateral debe empezar escondida, o visible como en escritorio? → A: Empieza escondida por debajo de 1280 px; el estado que la persona elija con el clic en el logo se recuerda y manda sobre ese valor inicial.

### Session 2026-11-30 (checklist de revisión)

- Q: ¿Zona horaria e idioma? → A: `America/Mexico_City` y `es-mx`, con `USE_TZ` activo.
- Q: ¿Cómo se crean cuentas "normales" por línea de comandos? → A: No en esta spec: solo existe `createsuperuser` (cuentas de TI). Las cuentas normales llegan con `/admin` y las specs 003/006.
- Q: ¿Por debajo de 1280 px la barra lateral visible se superpone o desplaza el contenido? → A: Desplaza el contenido, igual que en escritorio. **Cambiado el 2026-12-25:** en el teléfono (menos de 768 px) va encima del contenido (FR-027).
- Q: ¿Qué marcadores fijos muestra la barra lateral y qué hay en el inicio? → A: Dos módulos, "Home" (activo en el inicio) y "Empleados/Usuarios"; el inicio muestra una tarjeta de bienvenida.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Arrancar el proyecto en local con su base de datos (Priority: P1)

Una persona del equipo clona el repositorio, crea su archivo de entorno a partir del ejemplo
documentado, levanta el MySQL local con el compose de desarrollo, instala dependencias con uv,
aplica las migraciones y abre la intranet en el navegador. El modelo de cuentas (correo como
identificador) ya existe desde la primera migración, así que ninguna spec posterior tendrá que
rehacer la base de datos.

**Why this priority**: Sin proyecto que arranque y sin el modelo de cuenta definitivo antes de la
primera migración, ninguna otra spec puede empezar; cambiar el modelo de usuario después obliga a
rehacer la base de datos.

**Independent Test**: En un equipo limpio, seguir solo el README y el archivo de entorno de
ejemplo; el servidor arranca, las migraciones se aplican sin errores contra MySQL y se puede crear
una cuenta de TI con correo y contraseña desde la línea de comandos.

**Acceptance Scenarios**:

1. **Given** el repositorio recién clonado y un archivo de entorno copiado del ejemplo, **When**
   se levanta el MySQL local y se aplican las migraciones, **Then** terminan sin errores y la base
   usa `utf8mb4` / `utf8mb4_0900_ai_ci` con `sql_mode` estricto.
2. **Given** la base migrada, **When** se crea una cuenta con el comando de creación de
   superusuario, **Then** pide correo y contraseña (no nombre de usuario) y la cuenta queda con el
   correo en minúsculas y sin espacios.
3. **Given** ya existe una cuenta con `Ana@Empresa.com`, **When** se intenta crear otra con
   `ana@empresa.com ` (con espacio final), **Then** se rechaza por correo duplicado y no se crea
   una segunda cuenta.
4. **Given** falta una variable obligatoria en producción (p. ej. la clave secreta), **When** se
   arranca la aplicación, **Then** falla al inicio con un mensaje que nombra la variable que falta,
   en lugar de usar un valor inventado.
5. **Given** una cuenta de TI creada con `createsuperuser`, **When** entra a `/admin` con su correo y
   contraseña, **Then** ve la lista de cuentas identificadas por correo, sin campo de nombre de
   usuario.
6. **Given** la app arrancada, **When** se consulta la hora actual y se abre `/admin`, **Then** la
   hora local corresponde a `America/Mexico_City` y los textos de Django aparecen en español.

---

### User Story 2 - Ver el layout base de la intranet (Priority: P2)

Al abrir la página de inicio se ve el armazón de la intranet, igual al del boceto de empleados:
barra lateral blanca de 256 px y alto completo, con un bloque superior en degradado azul marino
(avatar, nombre y rol, por ahora marcadores fijos), lista de módulos de ejemplo y "Cerrar sesión"
abajo en rojo; a su derecha, la barra superior azul marino con el logo y el nombre de la empresa;
debajo, el área de contenido con una tarjeta de bienvenida. Un clic en el logo esconde o muestra la barra lateral en
cualquier tamaño de pantalla. Todo carga sin salir a internet. Las páginas públicas y las de error
usan un layout sin barra lateral.

**Why this priority**: Todas las pantallas de las specs siguientes se montan sobre este layout;
fijarlo ahora con los tokens evita que cada spec invente su propio estilo.

**Independent Test**: `ui-verifier` abre con ego-browser `design/mockups/005-empleados/empleados.html`
y la página de inicio a 1920×1080, mide los elementos del mapa de `design/mockups/README.md`
(sección 001) y no encuentra diferencias fuera de tolerancia; en el navegador, ningún recurso se
pide a un dominio externo.

**Acceptance Scenarios**:

1. **Given** el servidor de desarrollo arrancado, **When** se abre la página de inicio a
   1920×1080, **Then** la barra lateral, la barra superior y el contenido coinciden con la
   medición del boceto (±2 px; colores, radios y fuentes exactos) y con los criterios visuales.
   La medición se hace solo a 1920×1080; por debajo de 1280 px se comprueba solo FR-027.
2. **Given** la página de inicio abierta, **When** se revisan las peticiones de red, **Then**
   todas (CSS, JS, fuentes, íconos, imágenes) se sirven desde la propia intranet.
3. **Given** la página de inicio abierta en cualquier ancho de ventana, **When** se hace clic en
   el logo, **Then** la barra lateral se esconde y la barra superior y el contenido ocupan todo el
   ancho; otro clic la vuelve a mostrar, y el estado elegido se mantiene al cambiar de página.
4. **Given** una URL que no existe, **When** se abre, **Then** se muestra la página 404 en
   español con el layout público y un enlace al inicio; lo mismo para la 403 con su mensaje. La
   500 se ve igual, pero es una página autónoma (FR-016).
5. **Given** la página de inicio abierta, **When** se revisa la barra lateral, **Then** muestra
   "Nombre Apellido", "Rol del usuario", "Home" como módulo activo, "Empleados/Usuarios" sin
   destino y "Cerrar sesión" deshabilitado, y el contenido muestra solo la tarjeta de bienvenida.
6. **Given** un formulario enviado por POST sin token CSRF, **When** la app lo recibe, **Then**
   responde con la página 403 en español.

---

### User Story 3 - Desplegar y comprobar la salud del contenedor (Priority: P3)

TI construye la imagen de la aplicación, la prueba en local y la levanta con el compose de
referencia. El contenedor tiene una comprobación de salud que consulta un endpoint público y
liviano. En cada push y pull request, GitHub ejecuta ruff y los tests automáticamente.

**Why this priority**: El despliegue real ocurre más adelante (y se ajustará con la plantilla del
proyecto que ya corre en el NAS), pero la imagen, el endpoint de salud y la integración continua
deben existir desde el inicio para no acumular deuda.

**Independent Test**: Construir la imagen, levantarla junto al MySQL local y consultar el
endpoint de salud; abrir un pull request de prueba y ver que el flujo de CI ejecuta ruff y pytest.

**Acceptance Scenarios**:

1. **Given** la imagen construida y el MySQL local arriba, **When** se arranca el contenedor de la
   app, **Then** sirve la intranet con Gunicorn y 2 workers, y su comprobación de salud pasa a
   "healthy".
2. **Given** la app arrancada, **When** se consulta el endpoint de salud sin sesión, **Then**
   responde con éxito, sin requerir autenticación y sin revelar versión, configuración ni datos.
3. **Given** un push o pull request en GitHub, **When** se ejecuta la integración continua,
   **Then** corre `ruff` y `pytest` y el resultado queda en rojo si cualquiera falla.
4. **Given** un archivo CSS fuera de `tokens.css` y `themes/` con un color fijo (`#abc`, `rgb(`),
   **When** se corre la suite de tests, **Then** un test falla nombrando el archivo y la línea.

---

### Edge Cases

- Correo con mayúsculas o espacios al crear una cuenta: se guarda normalizado (minúsculas, sin
  espacios); dos correos que solo difieren en eso son la misma cuenta.
- MySQL caído o inaccesible: las páginas que consultan la base (en esta spec, `/admin`)
  responden con la página 500; el inicio, las páginas de error y el endpoint de salud siguen
  respondiendo (es de "vida", no de base de datos; ver Assumptions).
- Conexiones cerradas por MySQL (`wait_timeout`): la app las detecta y reconecta sin error visible.
- `DEBUG` desactivado: se muestran las páginas de error personalizadas y nunca una traza; el
  error completo va a la salida estándar del contenedor (logs de Docker).
- Fallo de la base de datos o del contexto de la petición: la 500 no depende de ninguno de los dos
  (FR-016), así que se muestra igual.
- Archivo de tema en `static/css/themes/` con colores fijos: está permitido y el test no falla.

## Requirements *(mandatory)*

### Functional Requirements

**Proyecto y configuración**

- **FR-001**: El proyecto MUST gestionarse con uv (`pyproject.toml` y `uv.lock`) sobre Python 3.13
  y Django 5.2, con la estructura de carpetas de `docs/ARQUITECTURA.md` §3 para las piezas de
  esta spec.
- **FR-002**: La configuración MUST dividirse en base, desarrollo y producción, y MUST leer de
  variables de entorno todo valor que cambie por entorno o sea secreto (clave secreta, `DEBUG`,
  hosts permitidos, credenciales de base de datos). Ningún secreto MUST estar en el repositorio.
  Desarrollo MAY usar valores por defecto solo para `DEBUG` (verdadero), `ALLOWED_HOSTS`
  (`localhost`, `127.0.0.1`), `DB_HOST` (`127.0.0.1`), `DB_PORT` (`3306`) y una `SECRET_KEY`
  marcada como insegura; las credenciales de la base siempre salen del entorno.
- **FR-003**: El archivo de entorno de ejemplo (`.env.example`) MUST documentar cada variable que
  la configuración lee, con un comentario en español y un valor de ejemplo no secreto.
- **FR-004**: En producción, la ausencia de una variable obligatoria MUST impedir el arranque con
  un error que la nombre. Son obligatorias: `SECRET_KEY`, `ALLOWED_HOSTS`,
  `CSRF_TRUSTED_ORIGINS`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` y `DB_HOST` (`DB_PORT` toma
  `3306` si falta).
- **FR-005**: La configuración de producción MUST tener `DEBUG` falso y cookies de sesión y CSRF
  seguras (`Secure`), confiar en la cabecera `X-Forwarded-Proto` del proxy HTTPS del NAS y
  aceptar solo los orígenes de `CSRF_TRUSTED_ORIGINS`. HSTS lo configura el proxy, no Django.

**Base de datos**

- **FR-006**: La conexión a MySQL 8.4 MUST usar `utf8mb4` con colación `utf8mb4_0900_ai_ci`,
  `sql_mode` estricto (incluye `STRICT_TRANS_TABLES`, `NO_ZERO_IN_DATE`, `NO_ZERO_DATE`,
  `ERROR_FOR_DIVISION_BY_ZERO` y `NO_ENGINE_SUBSTITUTION`), `CONN_MAX_AGE = 60` y `CONN_HEALTH_CHECKS` activo, según
  `docs/ARQUITECTURA.md` §2.
- **FR-007**: El repositorio MUST incluir `compose.dev.yml`, que levanta MySQL 8.4 local con esa
  configuración de caracteres y modo estricto.
- **FR-008**: Los tests MUST ejecutarse contra la base de desarrollo o de CI, nunca contra una base
  real.
- **FR-028**: La zona horaria MUST ser `America/Mexico_City` con `USE_TZ` activo, y el idioma
  `es-mx`.

**Cuentas**

- **FR-009**: MUST existir un modelo de cuenta propio (app `accounts`) declarado como modelo de
  usuario del proyecto antes de la primera migración, con el correo como identificador único y sin
  nombre de usuario, según `docs/ARQUITECTURA.md` §11.1.
- **FR-010**: El correo MUST guardarse normalizado (sin espacios al inicio ni al final y todo en
  minúsculas, incluida la parte antes de la @) y MUST ser único tras la normalización. Un correo
  vacío, mal formado o duplicado MUST rechazarse con el mensaje de validación de Django en
  español, sin crear la cuenta. Se aceptan los correos que acepta el validador de correo de
  Django (incluidos dominios con acentos), sin convertirlos.
- **FR-011**: La creación de cuentas de TI por línea de comandos (`createsuperuser`) MUST pedir
  solo correo y contraseña y dejar `is_staff` y `is_superuser` activos. No hay comando para
  cuentas normales en esta spec.
- **FR-012**: Esta spec MUST NOT agregar pantallas de cuentas (login, logout, cambio de
  contraseña ni personalización de la consola de TI). La consola de TI (`/admin`) MUST quedar
  habilitada con `User` registrado, con solo el ajuste necesario para trabajar con correo en lugar
  de nombre de usuario.

**Layout, errores y salud**

- **FR-013**: MUST existir una plantilla base con barra superior y barra lateral, y una plantilla
  pública sin barra lateral, ambas con `lang="es"` y el atributo `data-theme` preparado para
  temas (vacío mientras no exista el modelo de temas), según `docs/ARQUITECTURA.md` §9.2.
- **FR-014**: El nombre de usuario, el rol y los módulos de la barra lateral MUST ser marcadores
  fijos; las specs 002 y 004 los reemplazan. Marcadores: avatar circular con el ícono genérico
  `person` de Material Symbols, nombre "Nombre Apellido", rol "Rol del usuario" y dos módulos:
  "Home" (ícono `home`, enlaza al inicio y está activo en él) y "Empleados/Usuarios" (ícono
  `group`, sin destino: inerte hasta la spec 005). "Cerrar sesión" se muestra deshabilitado
  (`aria-disabled="true"`, sin destino) hasta la spec 002.
- **FR-015**: MUST existir una página de inicio que use la plantilla base y muestre en el área de
  contenido solo una tarjeta de bienvenida con el texto "Bienvenido a la Intranet LC".
- **FR-016**: MUST existir páginas de error 403 y 404 en español sobre la plantilla pública, y una
  500 autónoma con el mismo aspecto (ver abajo), todas
  con un mensaje claro y un enlace al inicio; la 500 MUST renderizarse sin consultar la base de
  datos. Textos: 403 "Acceso denegado" / "No tienes permiso para ver esta página."; 404 "Página
  no encontrada" / "La página que buscas no existe o se movió."; 500 "Error del servidor" /
  "Ocurrió un problema inesperado. Intenta de nuevo en unos minutos." La 500 es una página
  autónoma con el mismo aspecto que la plantilla pública (mismas hojas de estilo), pero sin
  heredar plantillas ni usar el contexto de la petición. En esta spec la 403 aparece ante un
  fallo de CSRF o una denegación explícita (`PermissionDenied`).
- **FR-017**: MUST existir un único endpoint de salud público (sin sesión) que responda con éxito
  (HTTP 200) mientras la aplicación esté viva, sin consultar la base de datos y sin exponer
  información interna: su cuerpo es exactamente `{"status": "ok"}`, sin cabeceras propias además de las que pone
  Django (ninguna con la versión de la app o del servidor). Una caída de MySQL MUST NOT hacer que el contenedor se marque como no
  saludable. MUST quedar marcado como público para que siga accesible cuando la spec 002 haga todo
  privado por defecto.

- **FR-026**: Los elementos del layout MUST llevar los atributos `data-ui` del mapa de elementos
  de `design/mockups/README.md` (sección 001); el ítem activo, además, `aria-current="page"`.
- **FR-027**: El logo MUST ser un botón accesible (`aria-expanded`, `aria-controls`) que esconde y
  muestra la barra lateral en cualquier tamaño de pantalla y recuerda el estado entre páginas. Sin
  estado elegido, la barra lateral empieza visible desde 1280 px de ancho y escondida por debajo;
  el estado elegido con el clic manda sobre ese valor inicial. Es la
  única pieza de JavaScript propio de esta spec (art. VI: justificada por este requisito). El estado elegido se recuerda en el navegador (también
  tras cerrarlo) hasta que se vuelva a hacer clic. Desde 768 px la barra lateral visible
  desplaza el contenido. En el teléfono (menos de 768 px) va encima, sin moverlo: empieza debajo de la
  barra superior, oscurece el resto, se cierra con el logo o tocando fuera, y cada página empieza con
  ella cerrada, sin recordar el estado. Aparece y se oculta con una transición corta (180 ms), que se
  omite si el equipo pide menos movimiento. Sin JavaScript, la barra lateral se muestra
  según el ancho (visible desde 1280 px).

**Estilos y recursos estáticos**

- **FR-018**: `tokens.css` MUST contener exactamente las variables y valores de
  `design/tokens.md` (colores, tipografía, forma y espacio, imagen de marca).
- **FR-019**: `bootstrap-bridge.css` MUST conectar los tokens con Bootstrap una sola vez, según
  `docs/ARQUITECTURA.md` §11.4; `app.css` MUST usar solo `var(--…)` para colores y fuentes.
- **FR-020**: Bootstrap 5.3 (CSS y JS), `htmx.min.js`, Inter (`.woff2`, pesos 400/500/600/700),
  Material Symbols Outlined y el logo MUST servirse como archivos locales en `static/`; ninguna
  página MUST pedir recursos a un dominio externo.
- **FR-021**: Un test automático MUST fallar si encuentra colores fijos (`#rgb`, `#rrggbb`,
  `rgb(`, `rgba(`, `hsl(`, `hsla(` o nombres de color como `white` o `red`; se permiten
  `transparent`, `currentColor` e `inherit`) o una `font-family` distinta de `var(--…)` en CSS
  o plantillas propias (incluidos los atributos `style="…"`) fuera de `static/css/tokens.css` y
  `static/css/themes/`, indicando archivo y línea. Las librerías de terceros quedan
  excluidas: archivos minificados (`*.min.css`, `*.min.js`) y `static/fonts/`.

**Calidad, contenedor e integración continua**

- **FR-022**: pytest-django, ruff y la medición de cobertura MUST estar configurados en
  `pyproject.toml`; la suite MUST fallar si la cobertura queda por debajo de 80 % (art. X).
- **FR-023**: El repositorio MUST incluir un `Dockerfile` de la app (Python 3.13, Gunicorn con 2
  workers, sin herramientas de desarrollo en la imagen) con comprobación de salud contra el
  endpoint de FR-017, y un `deploy/compose.yml` genérico de referencia para el NAS con límite de
  memoria (~512 MB) y archivo de entorno externo.
- **FR-024**: Un flujo de GitHub Actions MUST ejecutar `ruff format --check`, `ruff check` y
  `pytest` (con MySQL 8.4 como servicio) en cada push y pull request.
- **FR-025**: El README MUST explicar en español cómo arrancar en local, correr los tests y
  construir la imagen.

### Key Entities

- **Cuenta (User)**: persona que podrá entrar a la intranet. Se identifica por su correo
  corporativo (único, normalizado). Conserva nombre, apellido, activa/inactiva y las marcas de
  acceso a la consola de TI (`is_staff`, `is_superuser`), que nunca se usan en lógica de negocio.
  En esta spec no se vincula con expedientes ni roles (specs 003 y 004).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Una persona nueva en el equipo pone en marcha el proyecto en local, solo con el
  README y el archivo de entorno de ejemplo, en menos de 15 minutos (sin contar descargas).
- **SC-002**: El 100 % de los recursos que cargan la página de inicio y las páginas de error
  provienen de la propia intranet (0 peticiones externas).
- **SC-003**: El layout base cumple los 9 criterios visuales y la medición de `ui-verifier`
  contra `empleados.html` no tiene diferencias fuera de tolerancia ni diferencias visuales abiertas.
- **SC-004**: Un color fijo fuera de tokens o temas, un error de ruff o un test en rojo ponen la
  integración continua en rojo el 100 % de las veces.
- **SC-005**: La cobertura de la suite es ≥ 80 % y `ruff` no reporta nada al cerrar la spec.
- **SC-006**: El contenedor de la app queda "healthy" en menos de 60 segundos tras arrancar y
  consume menos de 512 MB en reposo.

## Interfaz *(obligatoria: si la spec no tiene pantallas, escribir solo "Sin interfaz")*

**Referencia visual**: barra superior y barra lateral de
`design/mockups/005-empleados/empleados.html` (se mide en ego-browser; `empleados.png` solo
como vista previa).

**Mapa de elementos**: `design/mockups/README.md`, sección "001-fundacion / layout base", con sus
diferencias intencionales (clic en el logo; textos de ejemplo). El contenido central muestra
solo la tarjeta de bienvenida. Las capturas aprobadas quedan en `specs/001-fundacion/capturas/` y sirven de referencia del
layout a las specs siguientes.

**Criterios visuales** (los revisa `ui-verifier` al cerrar la historia 2):
1. Barra superior en `--color-primary`, de 64 px de alto, que con la lateral visible empieza en
   su borde derecho (x = 256 px) y con la lateral escondida en x = 0; a la izquierda, el logo dentro de un cuadro redondeado y el nombre de
   la empresa en blanco.
2. Barra lateral de `--sidebar-width` (256 px) y alto completo, fondo `--color-surface`; su bloque
   superior en degradado azul marino muestra avatar circular de 64 px, nombre y rol (marcadores
   fijos) centrados.
3. Lista de módulos con ícono de Material Symbols de 20 px (relleno y grosor como en el boceto)
   y texto; el módulo activo como píldora
   de fondo `--color-primary`, texto blanco y radio de 12 px; el resto en `--color-text-muted`.
4. "Cerrar sesión" al pie de la barra lateral, con ícono y texto en `--color-danger`.
5. Área de contenido sobre `--color-bg` (y `--bg-image`), con ancho máximo `--content-max`; en
   esta spec contiene solo la tarjeta blanca de bienvenida (`--color-surface`, `--radius-md`).
6. Todo el texto en Inter (`--font-base`), cuerpo de 14 px.
7. Clic en el logo esconde o muestra la barra lateral en cualquier ancho; con la lateral
   escondida, la barra superior y el contenido ocupan todo el ancho. En el teléfono, la lateral
   visible va encima del contenido y no lo mueve.
8. Páginas 403 y 404 sobre la plantilla pública y 500 autónoma con el mismo aspecto (sin barra
   lateral): código, mensaje en español
   y botón "Ir al inicio" en `--color-primary`.
9. Hover y foco: los ítems no activos cambian de fondo al pasar el puntero, como en el boceto; el
   logo y "Cerrar sesión" solo cambian el cursor, sin cambio de color. Al navegar con teclado, el
   logo, los ítems y "Cerrar sesión" muestran un contorno de foco de 2 px en `--color-primary`
   sobre fondo claro y en `--color-surface` sobre la barra superior.

## Permisos *(obligatoria si la spec muestra o modifica datos)*

- Permisos que usa: ninguno. La spec no muestra ni modifica datos de negocio; el sistema de
  permisos (`authorize`, `scope_filter`) nace en la spec 004.
- Permisos o recursos nuevos: ninguno.
- La página de inicio y las de error son públicas en esta spec porque aún no hay login; la spec
  002 las vuelve privadas por defecto (salvo el endpoint de salud).

## Assumptions

- El endpoint de salud es de "vida" (la app responde) y no comprueba MySQL, decisión confirmada
  en la sesión de aclaraciones: así un corte del servidor de base de datos no provoca reinicios en
  cadena del contenedor en el NAS.
- En pantallas de menos de 1280 px la barra lateral empieza escondida (si no, dejaría poco espacio
  al contenido), decisión confirmada en la sesión de aclaraciones; el clic en el logo funciona
  igual y su estado manda.
- La página de inicio y los marcadores de la barra lateral son provisionales; el contenido real del
  inicio se define en una spec posterior.
- El nombre de la empresa y el logo usan un texto ("Intranet LC") y un `logo.svg` provisionales
  hasta que se entreguen los definitivos.
- `deploy/compose.yml` y el `Dockerfile` son genéricos: se ajustarán con la plantilla del proyecto
  que ya corre en el NAS. El proxy HTTPS, Nginx y los respaldos quedan fuera de esta spec.
- El modelo `Theme` y la carga de temas son de la spec 008; aquí solo existen la carpeta
  `static/css/themes/` y el atributo `data-theme`.
- Fuera de alcance: login, logout, cambio de contraseña, auditoría, permisos, expedientes,
  `seed_dev` y el modelo `Theme`.
- Gunicorn, el conector de MySQL, pytest-django y la herramienta de cobertura son dependencias
  implícitas del stack pedido; `plan.md` las lista y justifica (art. III).
- Bootstrap, HTMX, Inter y Material Symbols se descargan una sola vez de sus fuentes oficiales
  durante la implementación y se versionan en `static/` con su licencia.
