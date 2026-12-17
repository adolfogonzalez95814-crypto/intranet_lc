# Feature Specification: Autenticación (login, logout y cuentas desde la consola de TI)

**Feature Branch**: `002-autenticacion`

**Created**: 2026-12-01

**Status**: Draft

**Input**: User description: "002-autenticacion: login con correo y logout, según docs/ARQUITECTURA.md §7 y §11.1 y la fila 002 de CONTEXTO_PROYECTO.md §4. LoginView con LoginForm (correo normalizado), LogoutView solo POST, PasswordChangeView voluntario; LoginRequiredMiddleware (públicas: login y /salud/). Sesión de 9 h, expira al cerrar el navegador. Consola de TI en /admin: alta sin contraseña con contraseña inicial mostrada una vez; acción Restablecer contraseña igual, auditada con log_event(\"users.reset_password\"). apps/audit: AuditLog + log_event según docs/PERMISOS.md §10. Comando seed_dev (solo con DEBUG). Layout base: Cerrar sesión pasa a funcionar; nombre del usuario en la barra lateral. Interfaz: referencia design/mockups/002-autenticacion/login.html con su mapa. Fuera de alcance: roles y permisos (004), expedientes (003), cambio obligatorio de contraseña."

> **Nota sobre el nivel técnico.** Como la 001, esta spec nombra algunas piezas de
> `docs/ARQUITECTURA.md` (§7, §11.1) y de `docs/PERMISOS.md` §10 porque fijan decisiones ya
> tomadas (login con correo, sesión de 9 h, sin cambio obligatorio de contraseña). El código y la
> configuración exacta van en `plan.md`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Entrar y salir de la intranet con el correo corporativo (Priority: P1)

Una persona con cuenta abre la intranet, escribe su correo corporativo y su contraseña y entra al
inicio, donde la barra lateral muestra su nombre. Cuando termina, pulsa "Cerrar sesión" y vuelve
a la pantalla de acceso.

**Why this priority**: sin entrar y salir no hay intranet utilizable; es el valor mínimo de la
spec y desbloquea todas las siguientes.

**Independent Test**: con una cuenta existente (creada con `seed_dev` o `createsuperuser`), entrar
con su correo y contraseña, comprobar que se llega al inicio con el nombre en la barra lateral,
pulsar "Cerrar sesión" y comprobar que volver al inicio pide acceso de nuevo.

**Acceptance Scenarios**:

1. **Given** una cuenta activa, **When** la persona escribe su correo y su contraseña correctos,
   **Then** entra al inicio y la barra lateral muestra su nombre.
2. **Given** una cuenta activa, **When** escribe el correo con mayúsculas o espacios al inicio o
   al final (p. ej. `  Ana.Lopez@Empresa.com `), **Then** entra igual que con el correo normalizado.
3. **Given** un correo que no existe, una contraseña incorrecta o una cuenta desactivada, **When**
   intenta entrar, **Then** permanece en la pantalla de acceso con el mensaje genérico "Correo o
   contraseña incorrectos" (el mismo en los tres casos, sin revelar cuál falló).
4. **Given** una sesión iniciada, **When** pulsa "Cerrar sesión" en la barra lateral, **Then** la
   sesión termina y se muestra la pantalla de acceso.
5. **Given** una sesión iniciada, **When** abre la dirección de cierre de sesión con un enlace
   (petición GET), **Then** la sesión **no** se cierra (el cierre solo se acepta por formulario).
6. **Given** una sesión iniciada, **When** abre la pantalla de acceso, **Then** se le lleva al
   inicio sin pedirle credenciales de nuevo.
7. **Given** una persona enviada a la pantalla de acceso desde una página interna, **When** entra
   correctamente, **Then** vuelve a esa página; un destino externo a la intranet se ignora y va al
   inicio.

---

### User Story 2 - Todo es privado salvo el acceso y la salud del contenedor (Priority: P1)

Quien no ha iniciado sesión no puede ver ninguna página de la intranet: cualquier dirección lo
envía a la pantalla de acceso. Solo dos direcciones son públicas: la pantalla de acceso y el
endpoint de salud del contenedor.

**Why this priority**: es la garantía de seguridad central; sin ella el login sería decorativo.
Va en P1 junto con la historia 1.

**Independent Test**: sin sesión, pedir el inicio y una dirección interna cualquiera y comprobar
que ambas redirigen a la pantalla de acceso; pedir el endpoint de salud y la pantalla de acceso y
comprobar que responden sin sesión.

**Acceptance Scenarios**:

1. **Given** una persona sin sesión, **When** abre el inicio o cualquier página interna, **Then**
   se le redirige a la pantalla de acceso conservando a dónde iba.
2. **Given** una persona sin sesión, **When** abre el endpoint de salud, **Then** responde con
   éxito sin pedir acceso (el contenedor sigue siendo comprobable).
3. **Given** una vista nueva agregada en el futuro sin marcarla como pública, **When** alguien sin
   sesión la abre, **Then** pide acceso (privado por defecto).
4. **Given** una sesión iniciada hace más de 9 horas, **When** la persona intenta continuar,
   **Then** debe iniciar sesión de nuevo.
5. **Given** una sesión iniciada, **When** la persona cierra el navegador por completo y lo abre de
   nuevo, **Then** debe iniciar sesión de nuevo.

---

### User Story 3 - TI crea cuentas y restablece contraseñas desde la consola (Priority: P2)

Una persona de TI entra a la consola (`/admin`), crea una cuenta indicando solo el correo (y,
opcionalmente, nombre y apellidos) y el sistema genera una contraseña inicial que se le muestra
una sola vez para entregarla al empleado. Si el empleado olvida su contraseña, TI usa la acción
"Restablecer contraseña": se genera otra, se muestra una sola vez y queda registrada en la
auditoría quién la restableció, a qué cuenta y cuándo.

**Why this priority**: sin esta consola no existen cuentas para los empleados, pero depende del
login (historias 1 y 2) y puede probarse aparte con una cuenta de TI.

**Independent Test**: con una cuenta de TI, crear una cuenta desde la consola y anotar la
contraseña mostrada; entrar con ella; restablecerla y comprobar que la anterior ya no sirve, que
la nueva sí y que existe un registro de auditoría `users.reset_password`.

**Acceptance Scenarios**:

1. **Given** una cuenta de TI en la consola, **When** crea una cuenta nueva con solo el correo,
   **Then** el sistema genera una contraseña inicial, la muestra una sola vez en pantalla y la
   cuenta puede entrar con ella.
2. **Given** la contraseña inicial ya mostrada, **When** TI vuelve a abrir esa cuenta o recarga la
   página, **Then** la contraseña no vuelve a mostrarse ni se puede recuperar.
3. **Given** una cuenta existente, **When** TI ejecuta "Restablecer contraseña", **Then** se genera
   una contraseña nueva, se muestra una sola vez, la anterior deja de funcionar y se cierra
   cualquier sesión abierta de esa cuenta.
4. **Given** un restablecimiento realizado, **When** se consulta la auditoría, **Then** hay un
   registro `users.reset_password` con quién lo hizo, la cuenta afectada, el resultado y la fecha,
   **sin** incluir la contraseña.
5. **Given** un correo ya existente (aunque difiera en mayúsculas), **When** TI intenta crear la
   cuenta, **Then** la consola lo rechaza con un mensaje de correo duplicado y no crea nada.
6. **Given** una persona con cuenta que no es de TI, **When** abre `/admin`, **Then** no obtiene
   acceso a la consola.

---

### User Story 4 - Cambiar la contraseña por voluntad propia (Priority: P3)

Una persona con sesión puede cambiar su contraseña cuando quiera: escribe la actual y la nueva dos
veces. Nunca se le obliga a cambiarla; la contraseña inicial sigue siendo válida.

**Why this priority**: mejora la seguridad personal, pero la intranet funciona sin ella (decisión
del usuario, 2026-11-30: sin cambio obligatorio).

**Independent Test**: con una sesión iniciada, abrir la pantalla de cambio de contraseña, cambiarla
y comprobar que la antigua ya no entra y la nueva sí, sin perder la sesión actual.

**Acceptance Scenarios**:

1. **Given** una sesión iniciada, **When** escribe su contraseña actual y una nueva válida
   (confirmada), **Then** la contraseña cambia, se muestra una confirmación y la sesión sigue
   abierta.
2. **Given** la pantalla de cambio, **When** la contraseña actual es incorrecta, las dos nuevas no
   coinciden o la nueva no cumple las reglas de contraseña del proyecto, **Then** se muestran los
   errores en línea y la contraseña no cambia.
3. **Given** una cuenta que acaba de recibir su contraseña inicial, **When** entra, **Then** llega
   al inicio sin que se le exija cambiarla.

---

### User Story 5 - Datos de prueba para desarrollo (Priority: P3)

Quien desarrolla ejecuta `seed_dev` y obtiene usuarios de prueba (una cuenta de TI y una de
empleado) con contraseñas conocidas para probar el login en local. El comando se niega a correr
fuera del modo de desarrollo.

**Why this priority**: es una herramienta del equipo; acelera pruebas manuales y de interfaz pero
no es funcionalidad para empleados.

**Independent Test**: con el modo de desarrollo activo, ejecutar `seed_dev` dos veces y comprobar
que existen los usuarios sin duplicados; con el modo de desarrollo apagado, comprobar que se
niega y no crea nada.

**Acceptance Scenarios**:

1. **Given** el modo de desarrollo activo, **When** se ejecuta `seed_dev`, **Then** se crean los
   usuarios de prueba y se imprimen sus correos y contraseñas.
2. **Given** los usuarios ya creados, **When** se ejecuta `seed_dev` otra vez, **Then** no se
   duplican y el comando termina sin error.
3. **Given** el modo de desarrollo apagado (producción), **When** se ejecuta `seed_dev`, **Then**
   termina con error, con un mensaje claro, sin crear ni modificar ninguna cuenta.

---

### Edge Cases

- Cuenta desactivada: no entra y recibe el mismo mensaje genérico que una contraseña incorrecta.
- Una persona con sesión abierta cuya cuenta TI desactiva o a la que restablece la contraseña
  pierde la sesión en su siguiente petición.
- Envío del formulario de acceso sin correo o sin contraseña: errores de campo obligatorio en
  línea, sin mensaje de credenciales incorrectas.
- Correo mal formado: el campo rechaza el valor antes de comprobar credenciales.
- Destino `next` externo o malicioso: se ignora y se envía al inicio.
- Dos restablecimientos seguidos de la misma cuenta: cada uno genera una contraseña distinta y un
  registro de auditoría propio; solo la última funciona.
- Restablecer la contraseña de la propia cuenta de TI: permitido; la sesión de TI se cierra y debe
  entrar con la nueva.
- Fallo al escribir la auditoría: el restablecimiento no se completa sin dejar su registro (ambas
  cosas ocurren juntas o ninguna).
- La contraseña mostrada una sola vez no aparece en la auditoría, en los registros del servidor ni
  en el historial de cambios de la consola.
- Cerrar sesión desde dos pestañas: la segunda pestaña, al actuar, es enviada a la pantalla de
  acceso.

## Requirements *(mandatory)*

### Functional Requirements

**Acceso (login y logout)**

- **FR-001**: El sistema MUST permitir entrar con el correo corporativo y la contraseña desde una
  pantalla de acceso; el campo se etiqueta "Correo electrónico".
- **FR-002**: El sistema MUST normalizar el correo escrito (quitar espacios al inicio y al final y
  pasarlo a minúsculas) antes de comprobar las credenciales.
- **FR-003**: Ante credenciales inválidas (correo inexistente, contraseña incorrecta o cuenta
  desactivada) el sistema MUST mostrar siempre el mismo mensaje: "Correo o contraseña incorrectos".
- **FR-004**: El sistema MUST llevar a la persona al inicio tras entrar, o a la página interna que
  intentaba abrir; MUST ignorar cualquier destino que no sea de la propia intranet.
- **FR-005**: Una persona con sesión que abre la pantalla de acceso MUST ser llevada al inicio.
- **FR-006**: El cierre de sesión MUST aceptarse solo por envío de formulario (POST); una petición
  GET a esa dirección no cierra la sesión. Tras cerrar, la persona MUST ver la pantalla de acceso.
- **FR-007**: El enlace "Cerrar sesión" de la barra lateral MUST dejar de estar deshabilitado y
  cerrar la sesión de verdad.
- **FR-008**: La barra lateral MUST mostrar el nombre de la persona con sesión (nombre y apellidos;
  si no los tiene, su correo) en lugar del marcador fijo de la 001. El rol y los módulos siguen
  siendo marcadores hasta la spec 004.

**Protección por defecto**

- **FR-009**: Todas las páginas MUST exigir sesión por defecto. Las únicas públicas MUST ser la
  pantalla de acceso y el endpoint de salud del contenedor; el inicio, que en la 001 era público,
  pasa a ser privado.
- **FR-010**: Una vista nueva MUST ser privada sin tener que declararlo; ser pública exige una
  marca explícita.
- **FR-011**: La sesión MUST durar como máximo 9 horas y MUST terminar al cerrar el navegador.
  En producción las cookies de sesión y de protección de formularios MUST viajar solo por HTTPS.

**Cambio de contraseña voluntario**

- **FR-012**: Una persona con sesión MUST poder cambiar su contraseña indicando la actual y la
  nueva dos veces; la nueva MUST cumplir las reglas de contraseña ya configuradas en el proyecto.
- **FR-013**: Tras cambiar la contraseña, la sesión actual MUST seguir abierta y se MUST mostrar
  una confirmación; las demás sesiones de esa cuenta dejan de ser válidas.
- **FR-014**: El sistema MUST NOT exigir cambio de contraseña en ningún momento (ni al primer
  acceso ni tras un restablecimiento).

**Consola de TI (`/admin`)**

- **FR-015**: Solo las cuentas de TI MUST poder entrar a la consola. Esta spec no introduce roles ni
  permisos: el acceso a la consola sigue la marca de personal de TI de la cuenta.
- **FR-016**: El alta de cuenta en la consola MUST pedir solo el correo (obligatorio) y, si se
  quiere, nombre y apellidos; MUST NOT pedir contraseña.
- **FR-017**: Al crear la cuenta el sistema MUST generar una contraseña inicial aleatoria, mostrarla
  una sola vez a quien la crea y guardarla únicamente de forma no recuperable.
- **FR-018**: La consola MUST ofrecer la acción "Restablecer contraseña" sobre las cuentas
  seleccionadas: por cada una genera una contraseña nueva, la muestra una sola vez, invalida la
  anterior y cierra las sesiones abiertas de esa cuenta.
- **FR-019**: Cada restablecimiento MUST registrar un evento de auditoría `users.reset_password`
  con la persona que lo ejecutó, la cuenta afectada, el resultado y la fecha, sin datos de la
  contraseña.
- **FR-020**: El correo de una cuenta MUST ser único sin distinguir mayúsculas; la consola MUST
  rechazar el duplicado con un mensaje claro.

**Auditoría (`apps/audit`)**

- **FR-021**: El sistema MUST contar con un registro de auditoría persistente (quién, qué acción,
  sobre qué entidad, resultado, datos adicionales y fecha, según `docs/PERMISOS.md` §2 y §10) y una
  función única `log_event` para escribirlo desde los servicios.
- **FR-022**: Los registros de auditoría MUST ser de solo lectura para todos: no se editan ni se
  borran desde la consola. La consola de TI puede consultarlos.
- **FR-023**: Esta spec MUST estrenar la acción `users.reset_password`; las demás acciones del
  catálogo de `docs/PERMISOS.md` §10 las agregan las specs que las usan.

**Datos de prueba**

- **FR-024**: El comando `seed_dev` MUST crear usuarios de prueba (al menos una cuenta de TI y una
  de empleado) con contraseñas conocidas, de forma repetible sin duplicar.
- **FR-025**: `seed_dev` MUST negarse a ejecutarse cuando el modo de desarrollo (`DEBUG`) está
  apagado, con un mensaje claro y sin tocar ninguna cuenta.

**Interfaz**

- **FR-026**: La pantalla de acceso MUST seguir la referencia visual y los criterios de la sección
  Interfaz, con los elementos clave marcados con `data-ui` según el mapa de
  `design/mockups/README.md`.
- **FR-027**: La pantalla de acceso MUST incluir un botón para mostrar u ocultar la contraseña;
  no incluye "recordarme" ni "olvidé mi contraseña", y mantiene el aviso "¿Problemas para acceder?
  Comuníquese con el Departamento de Sistemas".

### Key Entities *(include if feature involves data)*

- **Cuenta (User)**: ya existe desde la 001 (identificada por correo único). Esta spec no agrega
  campos; solo usa correo, nombre, apellidos, estado activo y marca de personal de TI.
- **Registro de auditoría (AuditLog)**: un evento inmutable: quién actuó (puede ser nadie en tareas
  del sistema), acción (p. ej. `users.reset_password`), entidad y su identificador (la cuenta
  afectada), resultado (permitido o denegado), datos adicionales y fecha y hora.
- **Sesión**: periodo de acceso de una cuenta; dura hasta 9 horas o hasta cerrar el navegador.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Una persona con cuenta puede entrar a la intranet en menos de 15 segundos desde que
  abre la pantalla de acceso, y cerrar sesión en un solo clic.
- **SC-002**: El 100 % de las direcciones de la intranet, salvo la pantalla de acceso y la salud
  del contenedor, redirigen a la pantalla de acceso cuando no hay sesión (comprobado sobre todas
  las rutas registradas). Las direcciones de la consola `/admin` pueden redirigir, en cambio, al acceso
  nativo de la consola (`/admin/login/`), que también es público; sin sesión no muestran contenido.
- **SC-003**: Los tres casos de credenciales inválidas muestran exactamente el mismo mensaje y no
  hay forma de distinguir si el correo existe.
- **SC-004**: TI puede crear una cuenta y entregar su contraseña inicial en menos de 1 minuto, y la
  contraseña inicial no vuelve a mostrarse en ningún lugar de la consola, la auditoría ni los
  registros.
- **SC-005**: Cada restablecimiento de contraseña deja exactamente un registro de auditoría con
  autor, cuenta afectada y fecha, y la contraseña anterior deja de funcionar de inmediato.
- **SC-006**: `seed_dev` deja un entorno local listo para entrar en menos de 1 minuto y no modifica
  nada cuando el modo de desarrollo está apagado.
- **SC-007**: La pantalla de acceso, medida a 1587×1040 contra el boceto, coincide en posiciones y
  tamaños dentro de ±2 px, salvo las diferencias intencionales anotadas en
  `design/mockups/README.md`.

## Interfaz *(obligatoria: si la spec no tiene pantallas, escribir solo "Sin interfaz")*

**Referencia visual**:
- Pantalla de acceso: boceto `design/mockups/002-autenticacion/login.html` (se mide en ego-browser;
  `login.png` solo como vista previa).
- Cambio de contraseña y mensajes de la consola: sin boceto; se construyen con `design/tokens.md`,
  el layout base y el patrón de la página de inicio aprobada en la 001
  (`specs/001-fundacion/capturas/inicio-lateral-visible.png`). La consola `/admin` usa la
  apariencia nativa de Django y no se mide.

**Mapa de elementos**: `design/mockups/README.md`, sección "002-autenticacion / `login`" (19
elementos, de `login-page` a `login-footer`) y sus diferencias intencionales (textos, colores por
token, fondo derivado con `color-mix`, sombras de Bootstrap). La pantalla de cambio de contraseña
usa `data-ui` análogos (`password-change-form`, `password-change-submit`) que se agregan al mapa al
planificar.

**Criterios visuales** (los revisa `ui-verifier` al cerrar la historia 1):
1. La pantalla de acceso no usa el layout con barra lateral: barra superior en `--color-primary` de
   68 px con el logo en un cuadro redondeado y "INTRANET CORPORATIVO", y debajo el fondo en
   degradado suave derivado de los tokens.
2. Dos columnas desde 1024 px: a la izquierda el bloque de bienvenida (etiqueta "INTRANET LC" y
   título "Bienvenido al portal corporativo de Lopez Castro"); a la derecha la tarjeta de acceso
   (509×602 px a 1587×1040, bordes redondeados, sombra). Por debajo de 1024 px, una sola columna.
3. Jerarquía de la tarjeta: marca "Lopez Castro", título "Iniciar Sesión" (28 px), subtítulo,
   campo "Correo electrónico", campo "Contraseña" con botón de mostrar/ocultar, botón primario a
   todo el ancho y aviso de ayuda al pie.
4. Campos de 44 px de alto con ícono a la izquierda y fondo `--color-primary-soft`; el botón
   "Iniciar Sesión" de 44 px en `--color-primary` con texto blanco.
5. Colores solo por token (equivalencias de la sección del mapa); el asterisco de obligatorio y los
   errores en `--color-danger`.
6. Estados: error de credenciales como mensaje visible arriba del formulario con
   "Correo o contraseña incorrectos"; errores de campo en línea bajo el campo; contraseña oculta por
   defecto y visible mientras el botón está activo.
7. Foco por teclado visible (contorno de 2 px en `--color-primary`) en campos y botones.
8. Cambio de contraseña: dentro del layout base, en una tarjeta `--color-surface` con los tres
   campos, errores en línea y botón primario; confirmación visible tras el cambio.
9. Layout base: el nombre de la persona aparece en `user-name` de la barra lateral y "Cerrar
   sesión" (en `--color-danger`) ya está habilitado.

## Permisos *(obligatoria si la spec muestra o modifica datos)*

- Permisos que usa: ninguno del catálogo de `docs/PERMISOS.md` §3. El sistema de permisos
  (`authorize`, `scope_filter`) nace en la spec 004. En esta spec el acceso a la consola `/admin` lo
  da la marca de personal de TI de la cuenta (`is_staff`), el único uso permitido de esa marca
  (`docs/PERMISOS.md` §2); ninguna vista de negocio la consulta.
- Permisos o recursos nuevos: ninguno. Sí estrena la acción de auditoría `users.reset_password`,
  que ya figura en `docs/PERMISOS.md` §10.
- Las cuentas se crean sin roles; el rol `Empleado` automático llega con la spec 004.

## Assumptions

- Las reglas de contraseña son las ya configuradas en la 001 (similitud con datos personales,
  longitud mínima y contraseñas comunes); no se agregan reglas nuevas.
- La contraseña inicial y la de restablecimiento son aleatorias de unos 12 caracteres, generadas
  por el sistema; la longitud exacta se fija en `plan.md`.
- Costo asumido y ya aceptado (`docs/ARQUITECTURA.md` §7): TI conoce la contraseña inicial, así que
  la auditoría no prueba por sí sola quién actuó con una cuenta.
- Descartado a propósito (intranet detrás de WatchGuard): bloqueo por intentos fallidos,
  "recordarme", recuperación de contraseña por correo y Argon2.
- La consola `/admin` conserva su pantalla de acceso nativa de Django, que ya usa el correo como
  identificador; no se rediseña.
- Cambiar la propia contraseña no se registra en la auditoría (no figura en la lista de
  `docs/PERMISOS.md` §10).
- Las páginas de error 403, 404 y 500 siguen mostrándose sin sesión, con el aspecto de la 001.
- Los usuarios de `seed_dev` usan direcciones de prueba y contraseñas fijas y conocidas, válidas
  solo en desarrollo; sus valores exactos se definen en `plan.md`.
- Fuera de alcance: roles y permisos (spec 004), expedientes y vinculación cuenta ↔ expediente
  (spec 003), cambio obligatorio de contraseña, recuperación por correo, bloqueo por intentos.
