# Feature Specification: Organización (departamentos, sucursales y empleados)

**Feature Branch**: `003-organizacion`

**Created**: 2026-12-17

**Status**: Draft

**Input**: User description: "003-organizacion: departamentos, sucursales y registro del empleado, sin pantallas en la intranet: TI los da de alta y los edita en la consola /admin, con auditoría (log_event) de cada alta y edición y con índices para que las consultas sean rápidas. Vínculo automático cuenta ↔ empleado por correo y sincronización del correo desde el empleado (P22). Carga inicial por captura manual de TI en /admin, sin importación en la v1 (P12). seed_dev se amplía con departamentos, sucursales y empleados. Según la fila 003 de CONTEXTO_PROYECTO.md §4, la decisión 27, docs/ARQUITECTURA.md §7 y §11.2 y docs/PERMISOS.md §10. Empleado ≠ expediente: el expediente son los documentos del empleado (007). Fuera de alcance: roles y permisos (004), pantalla de empleados para RH y bajas (005), catálogo de usuarios (006), expedientes y datos sensibles (007, P5)."

> **Nota sobre la descripción original.** El vínculo cuenta ↔ empleado por correo que pedía la
> descripción quedó sustituido en `## Clarifications` (P22, sesión 2026-12-17): TI vincula el
> usuario a su empleado en `/admin`, y se entra con el nombre de usuario o con el correo del
> empleado vinculado.

> **Nota sobre el nivel técnico.** Como la 001 y la 002, esta spec nombra algunas piezas de
> `docs/ARQUITECTURA.md` y `docs/PERMISOS.md` (campos del empleado, `receives_tickets`, jefe
> directo, `log_event`, `createsuperuser`) porque la spec 004 ya depende de ellas. El código, los
> códigos exactos de las acciones de auditoría, los índices y la configuración exacta van en
> `plan.md`.

> **Cambia comportamiento de la 002.** Esta spec cambia el acceso que entregó la 002 (entrar solo
> con el correo) y sustituye en ese punto la decisión 17 de `CONTEXTO_PROYECTO.md`: se entra con el
> nombre de usuario o con el correo del empleado vinculado (FR-021 a FR-024 y FR-035).

## Clarifications

### Session 2026-12-17

- Q: ¿El registro de la persona es su "expediente"? → A: No. El **empleado** es el registro de la persona (datos personales y laborales, departamento, sucursal y jefe directo); el **expediente** son sus documentos (spec 007) y nunca existe sin un empleado. Esta spec solo crea empleados.
- Q: ¿Quién da de alta y edita empleados mientras no exista la pantalla de RH, y en qué orden se construye? → A: La 003 es mínima y va antes de los permisos: solo departamentos, sucursales y empleados, sin pantallas en la intranet; TI los da de alta y los edita en la consola `/admin`. Después vienen 004 roles y permisos → 005 pantalla de empleados (ahí RH empieza a trabajar con empleados) → 006 catálogo de usuarios → 007 expedientes (decisión 27).
- Q: ¿Los cambios deben ser trazables? → A: Sí. Cada alta y edición de departamentos, sucursales y empleados queda en la auditoría del proyecto (`log_event`), con quién, cuándo, qué registro y qué campos cambiaron (antes y después).
- Q: ¿Cómo se mantienen rápidas las consultas? → A: Con índices en los campos por los que se busca y filtra a los empleados (correo, número, departamento, sucursal, jefe y estado); se definen en `plan.md`.
- Q: P22 — ¿Cómo se vincula la cuenta con su empleado? → A: Por selección de TI, no por coincidencia de correo. El nombre de usuario no tiene por qué coincidir con el correo; el usuario se vincula al correo cuando TI selecciona su empleado asociado en `/admin`. Un empleado puede existir sin usuario, y su correo no sirve para entrar a la intranet hasta que TI crea el usuario y lo vincula al empleado desde la consola. (Sustituye la primera respuesta de esta misma sesión: "vínculo automático por correo y correo de la cuenta sincronizado desde el empleado".)
- Q: ¿Con qué entra la persona a la intranet? → A: Con cualquiera de los dos: el nombre de usuario o el correo del empleado vinculado. También cambia el login de la 002.
- Q: ¿Se confirma el modelo de usuario, empleado y acceso? → A: Sí: (1) todo usuario tiene un nombre de usuario único, sin distinguir mayúsculas, que TI define al crearlo en `/admin`; (2) al crear o editar el usuario, TI puede elegir su empleado, y solo se ofrecen empleados que todavía no tienen usuario; (3) el usuario no tiene correo propio: usa el de su empleado, y si cambia el correo del empleado cambia el correo de acceso; (4) para entrar se usa el nombre de usuario o el correo del empleado vinculado; (5) un empleado sin usuario no puede entrar; (6) un usuario sin empleado (cuentas técnicas de TI) entra solo con su nombre de usuario; (7) TI puede cambiar o quitar el empleado de un usuario, y todo queda en la auditoría; (8) las cuentas que ya existen reciben un nombre de usuario (la parte antes de la @ de su correo actual) y conservan el acceso; (9) el login pasa de "Correo" a "Usuario o correo".
- Q: P12 — ¿Cómo se hace la carga inicial? → A: Solo captura manual, sin importación en la v1: TI captura todo a mano en `/admin`.
- Q: ¿Se pueden borrar empleados en `/admin`? → A: No. Borrar empleados está prohibido para conservar el historial; para sacar a alguien se usa la baja (inactivo) de la spec 005.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - TI administra los departamentos (Priority: P1)

TI da de alta, renombra y consulta los departamentos de la empresa desde la consola `/admin`, e
indica cuáles reciben tickets. Es la base de todo lo demás: el alcance "departamento" de los
permisos (004) y la pantalla de empleados (005) se apoyan en ella.

**Why this priority**: sin departamentos no hay empleado completo ni alcance por departamento;
es la pieza de la que dependen 004 y 005.

**Independent Test**: con una cuenta de TI, crear "Recursos Humanos" con "Recibe tickets"
marcado y "Finanzas" sin marcar; verlos en el listado de la consola con esa marca; intentar crear
otro "Finanzas" y recibir el aviso de nombre repetido.

**Acceptance Scenarios**:

1. **Given** una cuenta de TI en la consola, **When** crea el departamento "Finanzas", **Then**
   aparece en el listado de departamentos con "Recibe tickets" desmarcado.
2. **Given** existe "Finanzas", **When** TI intenta crear otro departamento llamado "Finanzas"
   (o " finanzas "), **Then** la consola lo rechaza con un aviso de nombre repetido y no se crea
   nada.
3. **Given** existe "Sistemas", **When** TI marca "Recibe tickets" y guarda, **Then** el listado
   muestra "Sistemas" como departamento que recibe tickets.
4. **Given** un departamento con al menos un empleado asignado, **When** TI intenta borrarlo,
   **Then** la consola lo impide e indica que tiene empleados asignados.
5. **Given** una cuenta sin marca de TI, **When** intenta abrir la administración de
   departamentos, **Then** no tiene acceso.

---

### User Story 2 - TI administra las sucursales (Priority: P1)

TI da de alta, renombra y desactiva las sucursales. La sucursal solo sirve para clasificar y
filtrar empleados; no da permisos.

**Why this priority**: el empleado (decisión 18) lleva sucursal y la pantalla de empleados de la
005 filtra por ella.

**Independent Test**: con una cuenta de TI, crear "Matriz" y "Monterrey", desactivar "Monterrey" y
comprobar que sigue en el listado marcada como inactiva.

**Acceptance Scenarios**:

1. **Given** una cuenta de TI, **When** crea la sucursal "Matriz", **Then** aparece activa en el
   listado de sucursales.
2. **Given** existe "Matriz", **When** TI intenta crear otra "Matriz", **Then** la consola la
   rechaza por nombre repetido.
3. **Given** la sucursal "Monterrey" activa, **When** TI la desactiva, **Then** sigue en el
   listado como inactiva y los empleados que ya la tenían la conservan.
4. **Given** "Monterrey" inactiva, **When** TI asigna una sucursal a un empleado, **Then**
   "Monterrey" no se ofrece como opción.
5. **Given** una sucursal con empleados asignados, **When** TI intenta borrarla, **Then** la
   consola lo impide.

---

### User Story 3 - TI registra y edita empleados en la consola (Priority: P2)

TI da de alta y edita en `/admin` el registro de cada empleado con sus datos personales y
laborales, su departamento, su sucursal y su jefe directo. Es la carga inicial de la v1 (captura
manual, sin importación) y el dato del que dependen los permisos de la 004. RH trabajará con
empleados desde su pantalla en la 005. Registrar un empleado no le da acceso a la intranet: para
eso TI le crea un usuario (historia 4).

**Why this priority**: es el dato del que dependen el alcance por departamento y por jefe directo
(004) y todo lo de RH (005, 007); sin él, 004 no puede calcular permisos.

**Independent Test**: con una cuenta de TI, registrar a Ana en "Sistemas" y "Matriz", registrar a
Luis con Ana como jefa, buscarlos en el listado por correo y por número, filtrarlos por
departamento y por jefe, y comprobar que un segundo empleado con el mismo correo o el mismo número
es rechazado.

**Acceptance Scenarios**:

1. **Given** el departamento "Sistemas" y la sucursal "Matriz", **When** TI registra un empleado
   con número "E-0001", nombre, apellidos, puesto, correo, teléfono, fecha de nacimiento, fecha de
   ingreso, "Sistemas" y "Matriz", **Then** queda guardado y activo, sin usuario.
2. **Given** existe el empleado "E-0001", **When** TI registra otro con el número "E-0001",
   **Then** se rechaza por número repetido.
3. **Given** existe un empleado con `Ana.Lopez@lopezcastro.com`, **When** TI registra otro con
   `ana.lopez@lopezcastro.com `, **Then** se rechaza por correo repetido (el correo se compara sin
   mayúsculas ni espacios).
4. **Given** Ana con `ana.lopez@lopezcastro.com` y Luis con otro correo, **When** TI cambia el
   correo de Luis a `ana.lopez@lopezcastro.com`, **Then** el cambio se rechaza con un mensaje claro
   de que ese correo ya pertenece a otro empleado, y Luis no cambia.
5. **Given** el empleado Ana, **When** TI le asigna como jefe directo a la misma Ana, **Then** se
   rechaza.
6. **Given** Ana es jefa de Luis, **When** TI asigna a Luis como jefe de Ana, **Then** se rechaza
   por formar un ciclo de jefes.
7. **Given** el empleado Ana activo, **When** TI abre su edición en la consola, **Then** ve su
   estado "activo" pero no puede cambiarlo (las bajas llegan con la 005).
8. **Given** varios empleados registrados, **When** TI busca por nombre, número o correo, o
   filtra por departamento, sucursal, jefe o estado, **Then** el listado muestra solo los que
   cumplen la búsqueda o el filtro.

---

### User Story 4 - TI crea el usuario y lo vincula a su empleado (Priority: P2)

TI crea en `/admin` el usuario de cada persona con un nombre de usuario y, si corresponde, elige
su empleado. Desde ese momento la persona entra con su nombre de usuario o con el correo de su
empleado, y el sistema sabe a qué departamento y jefe pertenece. El usuario no tiene correo
propio: su correo de acceso es siempre el de su empleado.

**Why this priority**: la spec 004 calcula los alcances "propio", "departamento" y "jefe directo" a
partir de este vínculo; sin él, ninguna cuenta tiene departamento.

**Independent Test**: registrar a Ana sin usuario y comprobar que su correo no entra; crear el
usuario `alopez` eligiendo a Ana y comprobar que entra con `alopez` y con su correo; cambiar el
correo de Ana y comprobar que el anterior deja de servir; quitarle el empleado y comprobar que
solo entra con `alopez`.

**Acceptance Scenarios**:

1. **Given** el empleado Ana con `ana.lopez@lopezcastro.com` y sin usuario, **When** alguien
   intenta entrar con ese correo y cualquier contraseña, **Then** no entra y recibe el mensaje
   genérico "Usuario o contraseña incorrectos".
2. **Given** el empleado Ana sin usuario, **When** TI crea el usuario `alopez` y elige a Ana como
   su empleado, **Then** Ana entra con la contraseña inicial escribiendo `alopez`, `ALopez`,
   `ana.lopez@lopezcastro.com` o ` Ana.Lopez@LopezCastro.com ` en el campo "Usuario o correo".
3. **Given** Ana ya tiene usuario y Luis no, **When** TI crea o edita otro usuario y abre la
   lista de empleados, **Then** se ofrece Luis y no se ofrece Ana (al editar el usuario de Ana, Ana
   sí aparece como su empleado actual).
4. **Given** el usuario `alopez` vinculado a Ana, **When** TI cambia el correo de Ana a
   `ana.lopez.c@lopezcastro.com`, **Then** Ana entra con el correo nuevo y su misma contraseña, y
   con `ana.lopez@lopezcastro.com` ya no entra (mensaje genérico).
5. **Given** el usuario técnico `soporte` sin empleado, **When** entra con `soporte` y su
   contraseña, **Then** entra, y el sistema lo trata como cuenta sin departamento; no hay correo con
   el que pueda entrar.
6. **Given** el usuario `alopez` vinculado a Ana, **When** TI le quita el empleado, **Then** el
   cambio queda en la auditoría, `alopez` sigue entrando con su nombre de usuario, el correo de Ana
   deja de servir para entrar y Ana vuelve a ofrecerse para otro usuario.
7. **Given** el usuario `alopez` vinculado a Ana y el empleado Luis sin usuario, **When** TI
   cambia el empleado de `alopez` a Luis, **Then** el cambio queda en la auditoría con el empleado
   anterior y el nuevo, entra con el correo de Luis y ya no con el de Ana.
8. **Given** existe el usuario `alopez`, **When** TI intenta crear otro usuario `ALopez` (o
   ` alopez `), **Then** la consola lo rechaza con un mensaje de nombre de usuario repetido y no
   crea nada.
9. **Given** un usuario vinculado a su empleado, **When** TI cambia su nombre de usuario de
   `alopez` a `ana.lopez`, **Then** el cambio queda en la auditoría, entra con `ana.lopez` y ya no
   con `alopez`.

---

### User Story 5 - La persona entra con su usuario o su correo (Priority: P2)

La pantalla de acceso de la 002 cambia: el campo "Correo electrónico" pasa a ser "Usuario o
correo", y acepta el nombre de usuario o el correo del empleado vinculado. El resto del acceso
(contraseña, sesión, cierre de sesión, cambio de contraseña) sigue igual que en la 002.

**Why this priority**: sin este cambio, las cuentas técnicas sin empleado y las cuentas migradas
no podrían entrar.

**Independent Test**: en la pantalla de acceso, comprobar la etiqueta "Usuario o correo"; entrar
con un nombre de usuario y con el correo del empleado vinculado; comprobar que un usuario
inexistente, un correo sin usuario, una contraseña incorrecta y una cuenta desactivada dan el
mismo mensaje.

**Acceptance Scenarios**:

1. **Given** la pantalla de acceso, **When** se abre, **Then** el primer campo se etiqueta
   "Usuario o correo" y acepta texto sin exigir formato de correo.
2. **Given** un usuario inexistente, un correo de un empleado sin usuario, una contraseña
   incorrecta o una cuenta desactivada, **When** se intenta entrar, **Then** se permanece en la
   pantalla de acceso con el mensaje genérico "Usuario o contraseña incorrectos" (el mismo en
   todos los casos, como en la 002).
3. **Given** el formulario de acceso, **When** se envía sin usuario o correo, o sin contraseña,
   **Then** aparecen los errores de campo obligatorio en línea, sin mensaje de credenciales
   incorrectas.
4. **Given** una persona que entró con su correo, **When** cierra sesión o cambia su contraseña,
   **Then** todo funciona igual que en la 002.

---

### User Story 6 - Las cuentas existentes conservan el acceso (Priority: P2)

Las cuentas creadas en la 002 (con correo) reciben un nombre de usuario al aplicar esta spec y
siguen entrando con su contraseña de siempre.

**Why this priority**: sin la migración, nadie con cuenta podría entrar tras desplegar esta spec,
incluida la cuenta de TI que administra la consola.

**Independent Test**: con cuentas `ana.lopez@lopezcastro.com` y `Ana.Lopez@otro.com` creadas
antes de la migración, aplicarla y comprobar que reciben `ana.lopez` y `ana.lopez2`, que entran
con ellos y su contraseña de siempre, y que el número de cuentas no cambia.

**Acceptance Scenarios**:

1. **Given** una cuenta existente con `Luis.Perez@lopezcastro.com`, **When** se aplica la
   migración, **Then** recibe el nombre de usuario `luis.perez` y entra con él y su contraseña de
   siempre.
2. **Given** dos cuentas existentes cuyo correo tiene la misma parte antes de la @, **When** se
   aplica la migración, **Then** la primera recibe esa parte y la segunda la misma con un sufijo
   numérico (`ana.lopez2`), y ninguna queda sin nombre de usuario.
3. **Given** cuentas existentes activas, inactivas y de TI, **When** se aplica la migración,
   **Then** conservan su contraseña, nombre, apellidos, estado y marca de TI, y no se borra ninguna
   cuenta ni ningún registro de auditoría.
4. **Given** una cuenta migrada, **When** TI la vincula a su empleado, **Then** vuelve a entrar
   también con el correo de ese empleado.

---

### User Story 7 - Los cambios de organización y de usuarios quedan trazables (Priority: P2)

Cada alta y edición de departamentos, sucursales y empleados hecha en la consola, y cada alta de
usuario, cambio de nombre de usuario y vínculo, cambio o retiro del empleado de un usuario, queda
en la auditoría del proyecto: quién la hizo, cuándo, sobre qué registro y qué campos cambiaron,
con su valor anterior y el nuevo. Así se puede reconstruir, por ejemplo, desde cuándo una persona
está en un departamento, quién le cambió el jefe o quién vinculó un usuario a un empleado.

**Why this priority**: los cambios de departamento, de jefe y de vínculo alteran lo que cada
persona podrá ver desde la 004; sin trazabilidad no se puede explicar un acceso.

**Independent Test**: con una cuenta de TI, crear un departamento, cambiar el departamento y el
jefe de un empleado, vincular un usuario a un empleado, y comprobar en la auditoría un registro
por operación con quién, cuándo, el registro afectado y los valores anterior y nuevo de cada campo
cambiado.

**Acceptance Scenarios**:

1. **Given** una cuenta de TI, **When** crea la sucursal "Matriz", **Then** la auditoría registra
   el alta con quién la hizo, la fecha, la sucursal y sus datos iniciales.
2. **Given** Luis en "Sistemas" con jefa Ana, **When** TI lo cambia a "Finanzas" con jefe Pedro,
   **Then** la auditoría registra quién y cuándo, el empleado Luis y los cambios
   "Sistemas → Finanzas" y "Ana → Pedro".
3. **Given** un empleado o un usuario, **When** TI guarda su edición sin cambiar ningún campo,
   **Then** no se registra un cambio vacío.
4. **Given** el empleado Luis sin usuario, **When** TI crea el usuario `lperez` y elige a Luis,
   **Then** la auditoría registra el alta del usuario con su nombre de usuario y el vínculo con
   Luis.
5. **Given** el usuario `lperez` vinculado a Luis, **When** TI cambia su nombre de usuario o le
   cambia o quita el empleado, **Then** la auditoría registra el usuario afectado y el valor
   anterior y nuevo (nombre de usuario o empleado; "sin empleado" al quitarlo).
6. **Given** cualquier cuenta, incluida una de TI, **When** intenta modificar o borrar un
   registro de la auditoría, **Then** no puede (la auditoría es de solo lectura, como en la 002).

---

### User Story 8 - Datos de prueba de organización (Priority: P3)

`seed_dev` crea departamentos, sucursales y empleados de prueba, y los usuarios `ti` y `empleado`
vinculados a sus empleados, para poder probar 004 y 005 sin capturar datos a mano.

**Why this priority**: acelera el desarrollo y la verificación visual, pero no aporta valor al
usuario final.

**Independent Test**: ejecutar `seed_dev` dos veces sobre una base vacía y comprobar que existen
los datos de prueba sin duplicados, que el usuario `empleado` tiene empleado con jefe directo y
que ambos usuarios entran con su nombre de usuario y con el correo de su empleado.

**Acceptance Scenarios**:

1. **Given** una base de desarrollo vacía, **When** se ejecuta `seed_dev`, **Then** imprime las
   cuentas de prueba y deja creados departamentos, sucursales, empleados y los usuarios `ti` y
   `empleado` vinculados a sus empleados.
2. **Given** `seed_dev` ya se ejecutó, **When** se ejecuta de nuevo, **Then** no duplica nada.
3. **Given** `DEBUG` apagado, **When** se ejecuta `seed_dev`, **Then** se niega a correr, como en
   la 002.

---

### Edge Cases

- Nombre de departamento o sucursal con espacios al inicio o al final, o que solo difiere en
  mayúsculas de uno existente: se considera repetido.
- Empleado sin departamento o sin sucursal: se permite (p. ej., mientras se captura), y para
  los permisos de 004 equivale a "sin departamento".
- Borrar un departamento o una sucursal con empleados asignados: se impide; primero se
  reasignan los empleados.
- Jefe directo dado de baja (empleado inactivo): el vínculo se conserva; reasignar jefes en
  bajas es parte de 005.
- Intento de borrar un empleado (también el de un jefe): la consola no ofrece la opción, ni
  individual ni en lote; el empleado, sus subordinados y su usuario quedan intactos.
- Empleado sin usuario: existe y se administra normalmente, pero su correo no sirve para entrar.
- Correo escrito con distinta capitalización o espacios en el acceso: se considera el mismo
  correo del empleado.
- Nombre de usuario escrito con distinta capitalización o espacios: se considera el mismo.
- Nombre de usuario con "@" o con espacios intermedios: se rechaza al crearlo o editarlo, para
  que nunca se confunda con un correo (regla inferida, FR-014).
- Cambiar el correo de un empleado a uno que ya usa otro empleado: se rechaza con un mensaje claro
  y no cambia nada.
- Cambiar el correo de un empleado con usuario: el correo nuevo sirve para entrar desde ese
  momento y el anterior deja de servir.
- Usuario vinculado que se borra: el empleado se conserva sin usuario y vuelve a ofrecerse.
- Usuario desactivado: no entra ni con su nombre de usuario ni con el correo de su empleado, y
  recibe el mismo mensaje genérico.
- Dos cuentas existentes con la misma parte antes de la @ (en distintos dominios o con distinta
  capitalización): la migración les asigna nombres distintos con sufijo numérico.
- La auditoría no se puede escribir: el alta o la edición no se guarda (ambas cosas ocurren juntas o
  ninguna), como en la 002.
- Guardar sin cambios: no deja un registro de auditoría vacío.

## Requirements *(mandatory)*

### Functional Requirements

**Departamentos**

- **FR-001**: El sistema DEBE guardar departamentos con un nombre único (sin distinguir
  mayúsculas ni espacios de los extremos) de hasta 100 caracteres y una marca "Recibe tickets",
  desmarcada por defecto.
- **FR-002**: TI DEBE poder crear, renombrar, consultar y marcar o desmarcar "Recibe tickets" en
  los departamentos desde la consola `/admin`; el listado muestra nombre y la marca, y se puede
  buscar por nombre.
- **FR-003**: El sistema DEBE impedir borrar un departamento que tenga empleados asignados.
- **FR-004**: Los departamentos no tienen subdepartamentos ni estado activo/inactivo en esta spec.

**Sucursales**

- **FR-005**: El sistema DEBE guardar sucursales con un nombre único (mismas reglas que FR-001)
  de hasta 100 caracteres y una marca de activa, activa por defecto.
- **FR-006**: TI DEBE poder crear, renombrar, consultar, activar y desactivar sucursales desde la
  consola `/admin`; el listado muestra nombre y estado, se puede buscar por nombre y filtrar por
  estado.
- **FR-007**: El sistema DEBE impedir borrar una sucursal con empleados asignados, y NO DEBE
  ofrecer sucursales inactivas al asignar una sucursal a un empleado; los empleados que ya la
  tenían la conservan.

**Empleado**

- **FR-008**: El sistema DEBE guardar por persona un registro de empleado con: número de empleado
  (único, hasta 20 caracteres), nombre, apellidos, puesto, correo (único entre empleados; es el
  correo de acceso de su usuario, si lo tiene), teléfono, fecha de nacimiento, fecha de ingreso,
  departamento (opcional), sucursal (opcional), jefe directo (opcional, otro empleado) y estado
  activo (activo por defecto). Un empleado puede existir sin usuario.
- **FR-009**: El sistema DEBE normalizar el correo del empleado (sin espacios en los extremos y en
  minúsculas) antes de compararlo o guardarlo, y DEBE rechazar con un mensaje claro un alta o un
  cambio de correo cuyo correo ya pertenezca a otro empleado, sin modificar nada.
- **FR-010**: El sistema DEBE rechazar que un empleado sea su propio jefe directo y que la
  cadena de jefes forme un ciclo.
- **FR-011**: El sistema NO DEBE permitir borrar empleados desde la consola `/admin` (ni uno por
  uno ni en lote), para conservar su historial; sacar a alguien es una baja (inactivo) de la spec
  005.
- **FR-012**: TI DEBE poder dar de alta, editar y consultar empleados desde la consola `/admin`;
  el listado muestra número, nombre, correo, departamento, sucursal, jefe directo y estado, se
  puede buscar por nombre, número o correo y filtrar por departamento, sucursal, jefe directo y
  estado. Esta spec no agrega pantallas a la intranet.
- **FR-013**: El estado activo DEBE verse en la consola pero NO DEBE poder cambiarse ahí: las
  bajas y reactivaciones (P14) llegan con la 005.

**Usuario y vínculo con su empleado**

- **FR-014**: Todo usuario DEBE tener un nombre de usuario único sin distinguir mayúsculas, que TI
  define al crearlo en `/admin`. El sistema DEBE guardarlo sin espacios en los extremos y en
  minúsculas, y DEBE rechazar con un mensaje claro un nombre repetido. *Inferido:* hasta 150
  caracteres, solo letras sin acentos (a-z), números y `.`, `_`, `-`, `+`, sin espacios ni "@" (así nunca se
  confunde con un correo).
- **FR-015**: El usuario NO DEBE tener correo propio: su correo de acceso es el de su empleado
  vinculado. Si cambia el correo del empleado, el correo de acceso cambia en ese mismo momento y el
  anterior deja de servir para entrar.
- **FR-016**: Un usuario DEBE poder estar vinculado a lo sumo a un empleado y un empleado a lo
  sumo a un usuario. El vínculo solo lo hace TI en `/admin`, eligiendo el empleado al crear o
  editar el usuario; la lista ofrece solo empleados que todavía no tienen usuario (al editar,
  también el empleado actual). Tener el mismo correo no vincula nada.
- **FR-017**: TI DEBE poder cambiar o quitar el empleado de un usuario. Al quitarlo, el usuario
  sigue entrando con su nombre de usuario, el correo del empleado deja de servir para entrar y el
  empleado vuelve a ofrecerse para otro usuario. Los usuarios sin empleado (p. ej., cuentas
  técnicas de TI) DEBEN seguir funcionando.
- **FR-018**: TI DEBE poder cambiar el nombre de usuario de un usuario; desde ese momento se entra
  con el nombre nuevo y el anterior deja de servir.
- **FR-019**: El alta de usuario en la consola DEBE pedir el nombre de usuario (obligatorio) y, si
  se quiere, el empleado, el nombre y los apellidos; NO DEBE pedir correo ni contraseña (la
  contraseña inicial se genera y se muestra una sola vez, como en la 002). `createsuperuser` DEBE
  pedir nombre de usuario y contraseña, sin correo; la cuenta queda sin empleado.
- **FR-020**: El departamento y el jefe directo de una persona DEBEN leerse solo de su
  empleado; el usuario no guarda departamento ni jefe.

**Acceso (cambia la 002)**

- **FR-021**: La pantalla de acceso DEBE etiquetar el primer campo "Usuario o correo" y aceptar
  texto sin exigir formato de correo. El sistema DEBE quitar los espacios de los extremos y no
  distinguir mayúsculas antes de comprobar las credenciales.
- **FR-022**: El sistema DEBE dejar entrar con la contraseña correcta escribiendo el nombre de
  usuario o el correo del empleado vinculado a ese usuario. Un empleado sin usuario no puede
  entrar; un usuario sin empleado entra solo con su nombre de usuario; un usuario desactivado no
  entra.
- **FR-023**: Ante credenciales inválidas (usuario o correo inexistente, correo de un empleado sin
  usuario, contraseña incorrecta o cuenta desactivada) el sistema DEBE mostrar siempre el mismo
  mensaje genérico "Usuario o contraseña incorrectos" (en la 002 decía "Correo o contraseña
  incorrectos"). Enviar el formulario sin usuario o correo, o
  sin contraseña, da errores de campo obligatorio en línea, como en la 002.
- **FR-024**: El resto del acceso de la 002 (destino tras entrar, sesión de 9 h, cierre de sesión
  por POST, cambio de contraseña voluntario) NO DEBE cambiar. *Inferido:* la pantalla de acceso
  nativa de `/admin` acepta lo mismo que la de la intranet (usuario o correo), y la barra lateral
  muestra nombre y apellidos o, si no los hay, el nombre de usuario (antes, el correo).

**Migración de las cuentas existentes**

- **FR-025**: Al aplicar esta spec, cada cuenta existente DEBE recibir como nombre de usuario la
  parte antes de la @ de su correo actual, en minúsculas y sin acentos (`josé.lópez` → `jose.lopez`);
  los demás caracteres no permitidos se quitan. *Inferido:* si ese nombre ya lo tiene
  otra cuenta, se agrega un sufijo numérico empezando en 2 (`ana.lopez2`, `ana.lopez3`…), en el
  orden de alta de las cuentas.
- **FR-026**: Las cuentas existentes DEBEN conservar su contraseña, nombre, apellidos, estado y
  marca de TI, y entrar con su nombre de usuario sin intervención de TI. La migración NO DEBE borrar
  cuentas, empleados ni registros de auditoría. *Inferido:* como antes de esta spec no hay
  empleados, la migración no vincula ninguna cuenta; el correo anterior de la cuenta deja de servir
  para entrar hasta que TI la vincula a su empleado, y si se conserva como dato histórico lo decide
  `plan.md`.

**Carga inicial y datos de prueba**

- **FR-027**: La carga inicial de departamentos, sucursales y empleados DEBE hacerse por captura
  manual de TI en la consola `/admin`; la v1 no incluye importación desde Excel ni desde otro
  archivo (P12).
- **FR-028**: `seed_dev` DEBE crear, solo con `DEBUG` encendido y sin duplicar al repetirse, al
  menos dos departamentos (uno que recibe tickets), dos sucursales, y los usuarios `ti` y
  `empleado` vinculados a sus empleados, con el empleado de TI como jefe directo del otro.
  *Inferido:* los correos de esos empleados son `ti@dev.local` y `empleado@dev.local`, los mismos
  de la 002.

**Auditoría**

- **FR-029**: Cada alta y cada edición de departamentos, sucursales y empleados hecha en la
  consola `/admin` DEBE registrar un evento en la auditoría del proyecto (`log_event`, como
  `users.reset_password` en la 002) con quién lo hizo, cuándo, qué registro y, en las ediciones,
  los campos cambiados con su valor anterior y el nuevo. Guardar sin cambios no registra nada.
- **FR-030**: Los cambios de departamento, sucursal, jefe directo y correo de un empleado DEBEN
  registrarse siempre, con su valor anterior y el nuevo.
- **FR-031**: El alta de un usuario (con su nombre de usuario y su empleado, si lo tiene), el
  cambio de su nombre de usuario y el vínculo, cambio o retiro de su empleado DEBEN registrarse,
  indicando el usuario afectado y el valor anterior y el nuevo.
- **FR-032**: El cambio y su registro de auditoría DEBEN guardarse juntos: si no se puede escribir
  la auditoría, el cambio no se guarda.
- **FR-033**: *Inferido:* la migración de FR-025 no registra eventos de auditoría (no la hace una
  persona); su resultado se comprueba en el listado de cuentas.
- **FR-034**: Las acciones de auditoría de esta spec son las de `docs/PERMISOS.md` §10 (altas y
  ediciones de departamentos, sucursales y empleados en la consola de TI; alta y cambio de nombre
  de usuario, y vínculo, cambio o retiro del empleado de un usuario). Los códigos exactos de las
  acciones van en `plan.md`.

**Cambios a la spec 002**

- **FR-035**: Esta spec sustituye de la 002: FR-001 (campo "Correo electrónico" → "Usuario o
  correo", FR-021), FR-002 (la normalización vale para usuario o correo, FR-021), FR-008 (sin
  nombre, la barra muestra el nombre de usuario, FR-024), FR-016 (el alta pide nombre de usuario,
  no correo, FR-019), FR-020 (lo único es el nombre de usuario, FR-014) y el caso "Correo mal
  formado", que deja de aplicar. FR-003 (mismo mensaje genérico en todos los casos) se conserva,
  con el texto nuevo "Usuario o contraseña incorrectos" (FR-023). También sustituye la decisión 17
  de `CONTEXTO_PROYECTO.md` en "acceso solo con correo".

### Key Entities

- **Departamento**: área de la empresa. Nombre único y marca "Recibe tickets" (solo esos
  departamentos podrán recibir tickets en el futuro). Sin jerarquía.
- **Sucursal**: ubicación física. Nombre único y estado activa/inactiva. Solo clasifica y filtra;
  no da permisos.
- **Empleado**: registro de una persona con sus datos personales y laborales: número, nombre,
  apellidos, puesto, correo, teléfono, fecha de nacimiento, fecha de ingreso y estado activo.
  Pertenece a lo sumo a un departamento y a una sucursal, tiene a lo sumo un jefe directo (otro
  empleado) y puede tener subordinados. Puede existir sin usuario. No es el expediente: el
  expediente (sus documentos, 007) depende de él.
- **Usuario (cuenta, ya existe desde la 002; cambia)**: acceso con nombre de usuario único y
  contraseña. No tiene correo propio: si está vinculado a un empleado, también entra con el correo
  de ese empleado. Se vincula a lo sumo con un empleado, por elección de TI; no guarda
  departamento ni jefe.
- **Registro de auditoría (ya existe, 002)**: evento inmutable con quién, qué acción, sobre qué
  registro, resultado, datos adicionales (aquí, los valores anterior y nuevo) y fecha.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: TI da de alta un departamento o una sucursal en menos de 1 minuto desde la consola.
- **SC-002**: El 100 % de los intentos de crear un departamento, una sucursal, un número de
  empleado, un correo de empleado o un nombre de usuario repetidos (incluidas variantes de
  mayúsculas y espacios) se rechazan sin dejar datos a medias.
- **SC-003**: Ningún empleado queda con jefe directo propio ni en un ciclo de jefes: el 100 % de
  esos intentos se rechazan.
- **SC-004**: El 100 % de las altas y ediciones de departamentos, sucursales y empleados, y de las
  altas de usuario, cambios de nombre de usuario y vínculos, cambios o retiros de empleado de un
  usuario en la consola dejan exactamente un registro de auditoría con quién, cuándo, el registro y
  los valores anterior y nuevo de cada campo cambiado; ningún cambio queda sin registro.
- **SC-005**: El 100 % de los intentos de acceso con la contraseña correcta y el nombre de usuario
  o el correo actual del empleado vinculado (con cualquier capitalización y espacios en los
  extremos) entran; el 100 % de los intentos con el correo de un empleado sin usuario, con un
  correo anterior o con un nombre de usuario anterior se rechazan con el mensaje genérico.
- **SC-006**: Con 2,000 empleados registrados, buscar o filtrar empleados en la consola por correo,
  número, departamento, sucursal, jefe directo o estado muestra los resultados en menos de
  1 segundo.
- **SC-007**: Tras `seed_dev`, el 100 % de las cuentas de prueba tienen su empleado vinculado, y
  repetir el comando deja el mismo número de registros.
- **SC-008**: Las pruebas de autenticación de la 002 siguen pasando, salvo las que comprueban que
  se entra solo con el correo, que se actualizan a la regla nueva (FR-021 a FR-023).
- **SC-009**: Tras la migración, el 100 % de las cuentas existentes tienen un nombre de usuario
  único y entran con él y su contraseña de siempre, y el número de cuentas es el mismo que antes.

## Interfaz *(obligatoria: si la spec no tiene pantallas, escribir solo "Sin interfaz")*

**Referencia visual**: esta spec no agrega pantallas a la intranet. La administración ocurre en la
consola `/admin`, que usa la apariencia nativa de Django y no se mide (igual que en la 002). Sí
cambia una pantalla existente: la de acceso de la 002, cuyo campo pasa de "Correo electrónico" a
"Usuario o correo". Se mide contra su referencia, `design/mockups/002-autenticacion/login.html`,
con la diferencia intencional anotada en `design/mockups/README.md`, y se reemplaza su captura en
`specs/002-autenticacion/capturas/`.

**Mapa de elementos**: el de la pantalla de acceso en `design/mockups/README.md`, sin cambios
(*inferido:* se conservan `email-label` y `email-input`; renombrarlos lo decide `plan.md`). La
consola no tiene mapa.

**Criterios visuales**:
1. Pantalla de acceso: el primer campo se etiqueta "Usuario o correo", con el mismo tamaño y
   estilo que tenía "Correo electrónico", el ícono de persona del boceto (`person`) y el marcador
   "usuario o nombre@lopezcastro.com"; el subtítulo dice "Ingrese con su usuario o correo
   corporativo". La tarjeta (marca, título, campos, botón y aviso) coincide con el boceto
   dentro de ±2 px y el pie va sin texto (ajuste de T310).
2. Pantalla de acceso: el campo acepta texto (no es de tipo correo), así que el navegador no
   rechaza un nombre de usuario; el error de credenciales pasa a ser "Usuario o contraseña
   incorrectos" (FR-023), con el mismo estilo y posición que en la 002.
3. Consola (revisión funcional, sin medir): secciones "Departamentos", "Sucursales" y "Empleados"
   con títulos en español.
4. Consola: el listado de departamentos muestra nombre y "Recibe tickets"; el de sucursales,
   nombre y estado; ambos con búsqueda por nombre. El de empleados muestra número, nombre, correo,
   departamento, sucursal, jefe directo y estado, con búsqueda y filtros (FR-012).
5. Consola: los nombres, números, correos y nombres de usuario repetidos se rechazan con un
   mensaje en español junto al campo.
6. Consola: borrar un departamento o una sucursal con empleados asignados muestra la explicación
   de por qué no se puede.
7. Consola: en la edición de un empleado el estado se ve pero no se puede cambiar. En el alta y la
   edición de un usuario se ven "Nombre de usuario" y "Empleado"; la lista de empleados ofrece solo
   los que no tienen usuario (y el actual); no hay campo de correo.

## Permisos *(obligatoria si la spec muestra o modifica datos)*

- Permisos que usa: ninguno del catálogo de `docs/PERMISOS.md` §3. Como en la 002, el acceso a la
  consola `/admin` lo da la marca de personal de TI de la cuenta (`is_staff`); departamentos,
  sucursales y cuentas se administran fuera del catálogo (`docs/PERMISOS.md` §3), y en esta spec
  también los empleados, solo desde la consola.
- Vínculo usuario ↔ empleado: lo hace solo TI en `/admin`, al crear o editar el usuario; RH no
  vincula cuentas (ni en esta spec ni con `employees.manage` en la 005).
- Permisos o recursos nuevos: ninguno. Esta spec crea los datos (departamento del empleado, jefe
  directo y vínculo usuario ↔ empleado) que usarán los alcances "propio", "departamento" y "jefe
  directo" de la 004; los permisos `employees.view` y `employees.manage` se usan a partir de la
  005.
- Auditoría: agrega acciones nuevas para las altas y ediciones de departamentos, sucursales y
  empleados, el alta y el cambio de nombre de usuario, y el vínculo, cambio o retiro del empleado
  de un usuario; se agregan a `docs/PERMISOS.md` §10 dentro de esta spec (FR-034).
- Datos sensibles (P5): no se agregan campos sensibles (NSS, CURP, RFC, cuenta bancaria,
  domicilio); quién ve la fecha de nacimiento y el permiso `employees.view_sensitive` se deciden
  en 004/005.

## Assumptions

- Orden de desarrollo (decisión 27): 003 organización → 004 roles y permisos → 005 pantalla de
  empleados → 006 catálogo de usuarios → 007 expedientes. En la 003 solo TI administra, en
  `/admin`; **RH empieza a trabajar con empleados en la 005**, desde su pantalla.
- Riesgo: esta spec toca la autenticación y las cuentas ya guardadas (migración de FR-025 y
  FR-026), así que `plan.md` la trata como de **riesgo alto**, con verificación independiente.
- Fuera de alcance: el expediente (documentos, foto, CV, NSS…) es la spec 007 y nunca existe sin
  un empleado; el botón "Ver expediente" de la pantalla de empleados (005) queda deshabilitado
  hasta la 007.
- La carga inicial es captura manual de TI en `/admin`; no hay importación desde el Excel de RH en
  la v1 (P12). La lista de departamentos y sucursales y cuáles reciben tickets la captura TI.
- El catálogo de campos del empleado es el de `docs/ARQUITECTURA.md` §11.2 y la decisión 18 de
  `CONTEXTO_PROYECTO.md`; los datos sensibles (P5), la foto (P23) y los documentos (P6) quedan
  para 005 y 007.
- Los índices de los campos por los que se busca y filtra a los empleados (correo, número,
  departamento, sucursal, jefe y estado) se definen en `plan.md`.
- El nombre y apellidos del usuario y los del empleado no se sincronizan en esta spec. La barra
  lateral sigue mostrando el nombre de la cuenta, como en la 002 (FR-024).
- Las bajas de empleados (estado inactivo), la reasignación de jefes al dar de baja y la
  desactivación de la cuenta en la baja (P14) son parte de la 005; en la 003 el estado existe,
  vale "activo" por defecto y no se edita en la consola.
- Los departamentos no se desactivan en esta spec. Para retirar uno se reasignan sus empleados
  y se le quita "Recibe tickets"; si más adelante hace falta ocultarlo, se agrega el estado
  inactivo (`docs/PERMISOS.md` §11). Borrar solo se permite a un departamento sin empleados
  (p. ej., creado por error).
- Las aplicaciones nuevas siguen la estructura de carpetas de `docs/ARQUITECTURA.md` §3; el
  detalle va en `plan.md`.
