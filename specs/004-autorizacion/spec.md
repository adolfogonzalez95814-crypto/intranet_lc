# Feature Specification: Autorización (roles y permisos)

**Feature Branch**: `004-autorizacion`

**Created**: 2026-12-24

**Status**: Implementada (2026-12-24)

**Input**: User description: "004-autorizacion: roles y permisos de la intranet. Alcance: catálogo de permisos en código, roles con alcance (own, department, all), authorize() y scope_filter(), sync_permissions, PermissionsMiddleware y {% if_can %}. En la consola: asignar roles a un usuario sin poder cambiar los propios (B2) y rol Empleado automático al crear la cuenta, con migración de datos para las cuentas que ya existen. Auditoría de los DENY en escrituras. Menú lateral con el rol y los módulos reales. seed_dev se amplía con roles. Tests obligatorios de PERMISOS.md §12. Según la fila 004 de CONTEXTO_PROYECTO.md §4, docs/PERMISOS.md §2 a §7, §9, §10 y §12, y docs/ARQUITECTURA.md §5, §7 y §11.3. Fuera de alcance: pantalla de empleados y bajas (005), catálogo de usuarios (006), expedientes y datos sensibles (007), y los módulos de tickets, vacaciones y contenidos."

> **Nota sobre el nivel técnico.** Como las anteriores, esta spec nombra piezas ya decididas en
> `docs/PERMISOS.md` y `docs/ARQUITECTURA.md` (códigos de permiso, alcances, `authorize()`,
> `scope_filter()`, `sync_permissions`, `seed_dev`, `/admin`) porque las specs siguientes dependen
> de ellas. Las tablas, los archivos y el código van en `plan.md`.

> **`docs/PERMISOS.md` es vinculante.** Esta spec no repite el catálogo (§3), los alcances (§4), el
> algoritmo (§5), las reglas (§6), la matriz (§7) ni la tabla de tests (§12): los exige. Lo que aquí
> cambie de ese documento se corrige en el mismo commit.

> **Reglas inferidas.** Lo marcado como *Inferido* no estaba en la descripción ni en los documentos:
> es un valor por defecto propuesto para que el usuario lo confirme o lo cambie.

## Clarifications

### Session 2026-12-24

- Q: ¿Qué permisos carga la 004? → A: Solo los de los módulos de la v1: `employees.view`, `employees.manage`, `documents.view`, `documents.manage`, `module.rh.access` y `users.view`. Los de tickets, vacaciones y contenidos, con sus roles, reglas y filas de prueba, llegan con la spec de cada módulo. Se ajustan `docs/PERMISOS.md` §3, §6, §7 y §12.
- Q: ¿Cómo se relaciona el rol TI con el acceso a la consola `/admin`? → A: Es un solo control. Asignar el rol TI da el acceso a la consola y quitarlo lo retira; desaparecen las casillas de personal y de superusuario de la edición de usuarios. Así, la regla B2 impide también darse o quitarse la consola a uno mismo.
- Q: ¿Dónde quedan registrados los cambios de roles y de permisos de un rol? → A: En la auditoría del proyecto, con valor anterior y nuevo como los cambios de la 003, además del historial de la consola. Se actualiza `docs/PERMISOS.md` §10.
- Q: ¿Se pueden borrar cuentas en la consola, y puede alguien de TI desactivar o borrar la suya? → A: No. Las cuentas no se borran, solo se desactivan, para que la auditoría conserve siempre a su autor; y nadie puede desactivar la suya, así que siempre queda alguien de TI con acceso a la consola.
- Q: ¿Qué debe mostrar el menú lateral de un módulo cuya pantalla todavía no existe? → A: Nada. El menú muestra solo módulos que ya funcionan y para los que la persona tiene permiso. En la 004 es solo "Home"; "Empleados/Usuarios" aparece en la 005 con su pantalla.
- Q: ¿Qué cuentas existentes reciben el rol TI en la migración? → A: Solo las que hoy administran todo: activas y marcadas como personal y superusuario. Las demás pierden el acceso a la consola y la migración muestra sus nombres de usuario, para que TI decida si les da el rol.
- Q: ¿Desactivar o reactivar una cuenta debe quedar en la auditoría del proyecto? → A: Sí, con quién, cuándo y el estado anterior y nuevo, como los demás cambios que dan o quitan acceso. Se agrega a `docs/PERMISOS.md` §10.
- Q: (revisión T418) Si los roles o el estado de una cuenta cambian mientras otra persona de TI la tiene abierta para editarla, ¿qué pasa al guardar? → A: No se guarda nada y se avisa; hay que revisar los datos actuales y volver a intentarlo.
- Q: (revisión T418) ¿Qué se hace con la pantalla de la consola que permite escribirle una contraseña a otra cuenta? → A: Se conserva, y cada uso queda en la auditoría como un restablecimiento de contraseña.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - El catálogo de permisos y los roles iniciales existen (Priority: P1)

Al instalar o actualizar la intranet quedan cargados los permisos de los módulos de la v1 y los
cuatro roles que los usan (Empleado, Jefe, RH y TI), cada uno con sus permisos y alcances. TI no
tiene que capturarlos, y su rol recibe siempre todos los permisos.

**Why this priority**: sin catálogo ni roles no hay nada que decidir; todo lo demás se apoya aquí.

**Independent Test**: sobre una base recién preparada, ejecutar `sync_permissions` y comparar los
permisos y los roles cargados con las tablas de FR-001 y FR-003; ejecutarlo otra vez y comprobar que
nada cambia.

**Acceptance Scenarios**:

1. **Given** una base recién preparada, **When** se ejecuta `sync_permissions`, **Then** los
   permisos cargados son exactamente los seis de FR-001, y los cuatro roles tienen los permisos y
   alcances de FR-003.
2. **Given** el catálogo cargado, **When** se agrega un permiso nuevo al catálogo y se ejecuta
   `sync_permissions`, **Then** el rol TI lo recibe con su alcance más amplio y los demás roles no
   cambian.
3. **Given** un permiso que se quitó del catálogo, **When** se ejecuta `sync_permissions`, **Then**
   deja de existir y ningún rol lo conserva.
4. **Given** TI cambió los permisos del rol Jefe, **When** se ejecuta `sync_permissions`, **Then**
   el ajuste de TI se conserva.
5. **Given** `sync_permissions` ya se ejecutó, **When** se ejecuta de nuevo sin cambios en el
   catálogo, **Then** los permisos y los roles quedan igual.

---

### User Story 2 - Cada persona ve y hace solo lo que sus roles permiten (Priority: P1)

Toda acción protegida de la intranet se decide en un solo lugar, siempre con las mismas reglas:
quién es la persona, qué roles tiene, a qué departamento pertenece su empleado y sobre qué registro
actúa. Lo que ninguna regla permite está prohibido, también para TI.

**Why this priority**: es el objetivo de la spec. La pantalla de empleados (005) y todos los módulos
siguientes confían en esta decisión.

**Independent Test**: ejecutar las pruebas de decisión de FR-016 y, con empleados de dos
departamentos, comprobar que el listado de cada persona contiene exactamente los registros que puede
ver uno por uno.

**Acceptance Scenarios**:

1. **Given** Marta con los roles Empleado y Jefe en "Finanzas", **When** consulta empleados,
   **Then** puede ver a todos los de "Finanzas" y a ninguno de "Sistemas" que no le reporte.
2. **Given** Luis con solo el rol Empleado, **When** consulta empleados, **Then** solo puede ver su
   propio registro.
3. **Given** Ana, jefa directa de Luis, que está en otro departamento, **When** Ana consulta el
   registro de Luis, **Then** puede verlo (regla C4), aunque Ana solo tenga el rol Empleado.
4. **Given** una persona con dos roles que dan el mismo permiso, uno con alcance "propio" y otro
   con "todos", **When** se decide una acción, **Then** cuenta el más amplio, sin importar en qué
   orden se asignaron.
5. **Given** una cuenta sin empleado, o con un empleado sin departamento, y un permiso con alcance
   "departamento", **When** actúa sobre un registro ajeno, **Then** se le niega, aunque ese registro
   tampoco tenga departamento.
6. **Given** una cuenta que conserva las marcas técnicas de la consola pero no tiene ningún rol que
   dé `users.view`, **When** se decide ese permiso, **Then** se le niega: esas marcas no cuentan.
7. **Given** una acción cuyo permiso no está en el catálogo, **When** cualquiera la intenta,
   incluida TI, **Then** se niega y queda un error en el registro técnico.
8. **Given** una persona con la sesión abierta, **When** TI le quita un rol, **Then** en su
   siguiente clic ya no tiene lo que ese rol daba, sin cerrar sesión.
9. **Given** una persona sin permiso para una página, **When** abre su dirección directamente,
   **Then** recibe la página 403 "Acceso denegado", con "No tienes permiso para ver esta página." y
   el botón "Ir al inicio".

---

### User Story 3 - Todas las cuentas tienen el rol Empleado (Priority: P1)

Cada cuenta nueva nace con el rol Empleado, sin que TI tenga que recordarlo, y las cuentas que ya
existen lo reciben al aplicar esta spec. Nadie puede quitarlo.

**Why this priority**: como lo no permitido está prohibido, una cuenta sin rol no podría usar ningún
módulo. Sin la migración, las cuentas actuales quedarían así el día del despliegue.

**Independent Test**: con cuentas creadas antes de esta spec (activas, inactivas y de TI), aplicar
la migración y comprobar que todas tienen el rol Empleado, que las activas entran a la intranet igual
que antes y que solo las que administraban todo tienen el rol TI; crear una cuenta en la consola y
comprobar que nace con ese rol y que no se puede quitar.

**Acceptance Scenarios**:

1. **Given** una cuenta de TI en la consola, **When** crea el usuario `lperez`, **Then** queda
   creado con el rol Empleado sin haberlo elegido.
2. **Given** el usuario `lperez`, **When** TI intenta quitarle el rol Empleado, **Then** la consola
   no lo permite.
3. **Given** cuentas existentes activas e inactivas, **When** se aplica la migración, **Then** todas
   tienen el rol Empleado y conservan su nombre de usuario, contraseña, empleado y estado.
4. **Given** una cuenta activa que hoy administra toda la consola (personal y superusuario), **When**
   se aplica la migración, **Then** tiene además el rol TI y sigue entrando a la consola.
5. **Given** una cuenta que hoy entra a la consola con permisos limitados, **When** se aplica la
   migración, **Then** no recibe el rol TI, deja de entrar a la consola, sigue entrando a la
   intranet y su nombre de usuario aparece en el resultado de la migración.
6. **Given** una instalación nueva sin cuentas, **When** se crea la primera con `createsuperuser`,
   **Then** nace con los roles Empleado y TI, y entra a la consola.
7. **Given** el rol Empleado no se puede asignar por un error, **When** TI crea una cuenta, **Then**
   la cuenta tampoco se crea.

---

### User Story 4 - TI asigna roles a las personas (Priority: P2)

TI decide en la consola `/admin` qué roles tiene cada usuario, además de Empleado. El rol TI es
también la llave de la consola: quien lo recibe entra a ella y quien lo pierde deja de entrar. Nadie,
tampoco TI, puede cambiar sus propios roles.

**Why this priority**: es lo que reparte el acceso real a jefes, RH y TI. Va después de la P1 porque
con el rol Empleado las personas ya pueden entrar y usar lo básico.

**Independent Test**: con la cuenta `ti`, dar el rol Jefe a otro usuario y comprobar que cambia lo
que puede ver; darle y quitarle el rol TI y comprobar que entra y deja de entrar a la consola; abrir
la edición de la propia cuenta `ti` y comprobar que sus roles se ven pero no se pueden cambiar,
tampoco enviando el formulario manipulado.

**Acceptance Scenarios**:

1. **Given** el usuario `mruiz` con el rol Empleado, **When** TI le asigna el rol Jefe y guarda,
   **Then** el listado de usuarios muestra sus dos roles y `mruiz` tiene lo que da Jefe desde su
   siguiente clic.
2. **Given** `mruiz` con el rol Jefe, **When** un envío repite el rol Jefe, **Then** lo tiene una sola
   vez: en la consola cada rol es una casilla.
3. **Given** TI abre su propia cuenta, **When** llega a la sección de roles, **Then** los ve pero no
   puede agregar, cambiar ni quitar ninguno (regla B2).
4. **Given** TI envía el formulario de su propia cuenta manipulado para agregarse o quitarse un rol,
   **When** se procesa, **Then** sus roles quedan igual.
5. **Given** la edición de un usuario, **When** TI la abre, **Then** no hay campos de grupos, de
   permisos sueltos, de personal ni de superusuario: el acceso se da solo con roles.
6. **Given** varios usuarios, **When** TI filtra el listado por el rol RH, **Then** ve solo a
   quienes lo tienen.
7. **Given** el usuario `mruiz` sin acceso a la consola, **When** TI le asigna el rol TI, **Then**
   `mruiz` entra a `/admin` y administra todo lo que ofrece, sin ninguna otra marca.
8. **Given** `mruiz` con el rol TI y la consola abierta, **When** otra persona de TI se lo quita,
   **Then** en su siguiente clic ya no tiene acceso a la consola y sigue entrando a la intranet.
9. **Given** TI abre su propia cuenta, **When** intenta desactivarla, también con un envío
   manipulado, **Then** la cuenta sigue activa.
10. **Given** cualquier cuenta, **When** TI busca cómo borrarla, **Then** la consola no ofrece
    borrarla, ni individualmente ni en lote; solo desactivarla.

---

### User Story 5 - La barra lateral muestra el rol y los módulos de cada quien (Priority: P2)

La barra lateral deja de mostrar textos fijos: bajo el nombre aparece el rol de la persona, y el
menú lista solo los módulos que ya funcionan y a los que tiene acceso. Por ahora es solo "Home"; el
siguiente módulo llega con la 005.

**Why this priority**: es la parte de esta spec que todos ven, pero no protege nada por sí sola; la
protección es la historia 2.

**Independent Test**: entrar con `ti` y con `empleado` y comprobar que cada barra muestra el rol
correcto y solo "Home" en el menú; con un módulo de prueba, dar y quitar su permiso a un rol y
comprobar que la entrada aparece y desaparece en el siguiente clic.

**Acceptance Scenarios**:

1. **Given** una persona con solo el rol Empleado, **When** entra, **Then** bajo su nombre dice
   "Empleado".
2. **Given** una persona con los roles Empleado, Jefe y RH, **When** entra, **Then** bajo su nombre
   dice "Jefe · RH".
3. **Given** un módulo con pantalla y una persona con su permiso en cualquier alcance, **When**
   entra, **Then** el menú muestra "Home" y ese módulo.
4. **Given** el mismo módulo y una persona sin su permiso, **When** entra, **Then** el menú muestra
   solo "Home".
5. **Given** la pantalla de empleados todavía no existe (005), **When** entra cualquier persona,
   también de TI, **Then** el menú muestra solo "Home".

---

### User Story 6 - Los intentos denegados y los cambios de roles quedan trazables (Priority: P2)

Cuando alguien intenta crear, cambiar o borrar algo sin permiso, el intento queda en la auditoría.
También queda quién dio o quitó un rol, quién cambió lo que da un rol y quién desactivó o reactivó
una cuenta, con la fecha y el valor anterior y el nuevo.

**Why this priority**: permite detectar abusos y errores de configuración, y explicar por qué una
persona tuvo cierto acceso. No bloquea el uso de los permisos.

**Independent Test**: enviar una escritura protegida con una cuenta sin permiso y comprobar que no
cambia nada y que aparece un registro con resultado denegado; asignar un rol a un usuario, cambiar
el alcance de un permiso en un rol y comprobar que cada cambio deja un registro con quién, cuándo y
los valores anterior y nuevo.

**Acceptance Scenarios**:

1. **Given** una persona sin el permiso de una acción de escritura, **When** la envía, **Then** no
   se guarda nada, recibe la 403 y la auditoría registra un evento denegado con quién, cuándo, qué
   permiso faltó, qué se intentó y, si lo hay, sobre qué registro.
2. **Given** una persona con el permiso general pero sin alcance sobre un registro concreto, **When**
   intenta modificarlo, **Then** se deniega y se registra igual que en el caso anterior.
3. **Given** una persona sin permiso para una página de consulta, **When** la abre, **Then** recibe
   la 403 y no se registra ningún evento.
4. **Given** una visita sin sesión, **When** intenta una escritura, **Then** va a la pantalla de
   acceso, como hoy, y no se registra un evento denegado.
5. **Given** `mruiz` con los roles Empleado y Jefe, **When** TI le quita Jefe y le da RH en la misma
   edición, **Then** la auditoría registra un evento con quién, cuándo, el usuario afectado y sus
   roles antes (Empleado, Jefe) y después (Empleado, RH).
6. **Given** el rol Jefe con `employees.view` en "departamento", **When** TI lo cambia a "todos",
   **Then** la auditoría registra quién, cuándo, el rol, el permiso y su alcance anterior y nuevo.
7. **Given** el usuario `mruiz` activo, **When** TI lo desactiva y después lo reactiva, **Then** la
   auditoría registra dos eventos con quién, cuándo, el usuario afectado y su estado anterior y
   nuevo.
8. **Given** un usuario o un rol, **When** TI guarda su edición sin cambiar nada, **Then** no se
   registra un cambio vacío.

---

### User Story 7 - TI ajusta los roles sin tocar código (Priority: P3)

TI puede crear roles nuevos y cambiar qué permisos da cada uno desde la consola, sin esperar una
versión nueva. El rol TI y la lista de permisos no se editan a mano.

**Why this priority**: los roles iniciales cubren la v1; ajustar o crear roles es ocasional.

**Independent Test**: crear el rol "Auditor" con `employees.view` para todos, asignarlo a alguien y
comprobar que ve a todos los empleados; intentar un alcance no válido y borrar un rol en uso, y
comprobar que se rechazan.

**Acceptance Scenarios**:

1. **Given** una cuenta de TI, **When** crea el rol "Auditor" con `employees.view` y alcance "todos",
   **Then** se puede asignar y quien lo tiene ve a todos los empleados.
2. **Given** un permiso que solo admite el alcance "todos", **When** TI le pone "departamento" en un
   rol, **Then** la consola lo rechaza e indica los alcances válidos.
3. **Given** un rol que ya tiene `employees.view`, **When** TI lo agrega otra vez con otro alcance,
   **Then** la consola lo rechaza: cada permiso aparece una sola vez por rol.
4. **Given** los roles TI y Empleado, **When** alguien intenta borrarlos o cambiarles el nombre,
   **Then** la consola no lo permite.
5. **Given** el rol "Auditor" asignado a una persona, **When** TI intenta borrarlo, **Then** la
   consola lo impide e indica que está en uso.
6. **Given** el rol TI, **When** alguien abre sus permisos en la consola, **Then** los ve pero no
   puede cambiarlos.

---

### User Story 8 - Datos de prueba con roles (Priority: P3)

`seed_dev` deja listas cuentas con roles distintos, para probar esta spec y la 005 sin capturar
nada.

**Why this priority**: acelera el desarrollo y la verificación visual, pero no aporta valor al
usuario final.

**Independent Test**: ejecutar `seed_dev` dos veces y comprobar que cada cuenta de prueba tiene sus
roles, sin duplicados.

**Acceptance Scenarios**:

1. **Given** una base de desarrollo vacía, **When** se ejecuta `seed_dev`, **Then** existen `ti`
   (Empleado y TI), `rh` (Empleado y RH), `jefe` (Empleado y Jefe) y `empleado` (Empleado), cada una
   con su empleado.
2. **Given** una base con los datos de prueba de la 003, **When** se ejecuta `seed_dev`, **Then** se
   agregan las cuentas y los roles que faltan, sin duplicar ni cambiar lo que ya existía.
3. **Given** el modo de desarrollo apagado, **When** se ejecuta `seed_dev`, **Then** se niega a
   correr, como en la 002.

---

### Edge Cases

- Cuenta desactivada con el rol TI: se le niega todo.
- Cuenta sin ningún rol (creada por fuera de la consola): se le niega todo lo protegido, salvo lo que
  dé una regla de concesión (C4: un jefe directo sigue viendo a sus subordinados); el menú muestra
  solo "Home" y bajo el nombre dice "Sin rol" (*inferido*).
- Cuenta sin empleado (técnica de TI): puede tener roles; solo cumple los alcances "propio" y
  "todos".
- TI cambia el departamento del empleado de una persona, o le quita el empleado: su alcance
  "departamento" cambia en su siguiente clic.
- Empleado sin cuenta: su registro no tiene dueño, así que nadie lo ve por alcance "propio"; sí por
  "departamento", por "todos" o como jefe directo.
- Dos personas de TI: cada una puede cambiar los roles de la otra, nunca los suyos. Como nadie se
  quita su propio rol TI, quien hace el cambio conserva la consola.
- Rol creado por TI con todos los permisos del catálogo: da lo mismo que TI en la intranet, pero no
  abre la consola; eso solo lo hace el rol TI.
- Dos personas de TI se quitan el rol TI, o se desactivan, una a la otra al mismo tiempo: solo se
  aplica el primer cambio; el segundo se rechaza porque quien lo envía ya no tiene acceso.
- TI guarda la edición de una cuenta cuyos roles o estado cambió otra persona mientras tanto: no se
  guarda nada y se avisa, para no devolver un acceso recién retirado. Otros cambios de la cuenta no
  impiden guardar.
- A alguien le quitan el rol TI, o lo desactivan, justo mientras se guarda su contraseña: la
  contraseña se guarda y el retiro del acceso se mantiene.
- Al aplicar la migración ninguna cuenta cumple para recibir el rol TI: la migración termina y avisa;
  el acceso a la consola se recupera con `createsuperuser` (FR-019).
- Cuenta creada por error: se desactiva y, si hace falta, se le quita el empleado para vincularlo a
  otra cuenta; no se borra.
- Cuenta desactivada con roles: los conserva, y vuelven a valer si TI la reactiva.
- La auditoría de un intento denegado no se puede escribir: el intento sigue denegado.
- La auditoría de un cambio de roles no se puede escribir: el cambio no se guarda, como en la 003.
- Una acción se deniega a mitad de una operación: no se guarda nada de la operación, pero el
  registro del intento sí queda.
- Actualización de una parte de la página sin permiso: se deniega igual que la página completa, sin
  cambiar datos.
- Se quita del catálogo un permiso que TI había dado a un rol: el rol deja de tenerlo y conserva los
  demás.
- Nombre de rol repetido, también si solo difiere en mayúsculas o espacios de los extremos: se
  rechaza, como en departamentos y sucursales.

## Requirements *(mandatory)*

### Functional Requirements

**Catálogo y roles**

- **FR-001**: Los permisos DEBEN formar un catálogo cerrado definido en el código, cada uno con su
  código, su descripción y sus alcances válidos, según `docs/PERMISOS.md` §3. Un permiso que no está
  en el catálogo no existe. En esta spec el catálogo DEBE contener solo los seis permisos de los
  módulos de la v1: `employees.view`, `employees.manage`, `documents.view`, `documents.manage`,
  `module.rh.access` y `users.view`. Los demás de §3 los agrega la spec de su módulo.
- **FR-002**: Los alcances DEBEN ser "propio", "departamento" y "todos", en ese orden de amplitud.
  Un rol DEBE tener cada permiso una sola vez y solo con un alcance válido para ese permiso; lo
  contrario se rechaza con un mensaje que indica los alcances válidos.
- **FR-003**: DEBEN existir cuatro roles iniciales, con los permisos de FR-001 y los alcances que
  les da `docs/PERMISOS.md` §7. Cada rol tiene nombre único y descripción.

  | Permiso | Empleado | Jefe | RH | TI |
  |---|---|---|---|---|
  | `employees.view` | propio | departamento | todos | todos |
  | `employees.manage` | | | todos | todos |
  | `documents.view` | propio | | todos | todos |
  | `documents.manage` | | | todos | todos |
  | `module.rh.access` | | | todos | todos |
  | `users.view` | | | | todos |

  *Inferido:* Soporte (área) y Comunicación no se crean todavía, porque solo dan permisos de tickets y
  de contenidos y quedarían vacíos; llegan con esos módulos. Los roles de sistema, que no se borran
  ni se renombran, son Empleado y TI.
- **FR-004**: `sync_permissions` DEBE dejar la lista de permisos igual al catálogo y dar al rol TI
  todos los permisos con su alcance más amplio. Se ejecuta en cada despliegue y repetirlo sin
  cambios no altera nada. *Inferido:* los roles iniciales se cargan una sola vez; después, el
  comando no recrea ni sobrescribe los ajustes de TI en los demás roles, salvo quitarles los
  permisos que salieron del catálogo.
- **FR-005**: El acceso DEBE darse solo con roles. NO DEBE haber permisos sueltos por usuario,
  herencia entre roles ni permisos negativos. La consola NO DEBE mostrar grupos ni permisos nativos
  por usuario, que hoy sí aparecen.

**Decisión de acceso**

- **FR-006**: Toda decisión de acceso de la intranet DEBE pasar por una sola función,
  `authorize()`, que sigue el orden exacto de `docs/PERMISOS.md` §5. Lo que ninguna regla permite se
  deniega.
- **FR-007**: La decisión NO DEBE depender de las marcas de acceso a la consola ni del nombre de un
  rol. TI puede todo porque su rol tiene todos los permisos, y las reglas de bloqueo también le
  aplican.
- **FR-008**: Los alcances DEBEN evaluarse como define `docs/PERMISOS.md` §4, incluidos sus casos
  borde. El departamento de la persona es siempre el de su empleado vinculado.
- **FR-009**: Con varios roles, DEBE contar el alcance más amplio de cada permiso, sin importar el
  orden de asignación.
- **FR-010**: De las reglas de dominio de `docs/PERMISOS.md` §6, en esta spec DEBEN aplicarse B2
  (nadie cambia sus propios roles) y C4 (el jefe directo ve a sus subordinados directos), y ninguna
  otra. B1, B3 y C1 a C3 llegan con vacaciones y tickets. La decisión DEBE conservar el paso de
  bloqueo antes del de concesión, para que esas reglas se agreguen sin cambiar el algoritmo.
- **FR-011**: Los listados DEBEN mostrar exactamente los registros que la persona puede ver uno por
  uno, incluidos los que da una regla de dominio (`scope_filter()`). En esta spec se demuestra con
  los empleados, el único recurso protegido que ya existe.
- **FR-012**: Los permisos DEBEN calcularse en cada petición, sin guardarse entre una y otra. Un
  cambio de roles, de permisos de un rol, de empleado vinculado o de departamento se refleja en el
  siguiente clic, sin volver a entrar.
- **FR-013**: Quien no tiene permiso DEBE recibir la página 403 existente ("Acceso denegado"), sin
  revelar datos del registro. *Inferido:* una actualización parcial de la página recibe la misma
  denegación.
- **FR-014**: Las pantallas DEBEN poder mostrar u ocultar menús y botones según los permisos. Ocultar
  no protege: la misma acción enviada directamente DEBE denegarse.
- **FR-015**: Toda acción de escritura de la intranet DEBE exigir un permiso del catálogo. Las únicas
  excepciones son entrar, salir y cambiar la propia contraseña, que actúan solo sobre la cuenta de
  quien las usa. Una prueba automática DEBE recorrer todas las direcciones de la intranet y fallar si
  aparece una escritura sin permiso fuera de esa lista.
- **FR-016**: DEBEN existir como pruebas automáticas las filas de la tabla de `docs/PERMISOS.md` §12
  que aplican a los permisos de FR-001 (1, 2, 11, 12, 13, 18 y 19) y las cuatro pruebas generales:
  equivalencia, catálogo, rutas y rol TI. Las filas 3 a 10 y 14 a 17 pasan a las specs de vacaciones,
  tickets y contenidos. *Inferido:* las filas 1, 11 y 12, escritas con tickets, documentos y
  vacaciones, se prueban con `employees.view` sobre empleados, y se agregan filas con empleados para
  que cada paso del algoritmo tenga al menos una: mismo departamento, otro departamento, registro
  propio, registro ajeno, jefe directo, alcance "todos" y una regla de bloqueo de ejemplo (las
  reales, B1 y B3, llegan con sus módulos).

**Rol Empleado y cuentas**

- **FR-017**: Toda cuenta creada en la consola DEBE recibir el rol Empleado de forma automática, y la
  consola NO DEBE permitir quitarlo. La cuenta y su rol se guardan juntos o no se guarda ninguno.
- **FR-018**: Al aplicar esta spec, todas las cuentas existentes, activas e inactivas, DEBEN recibir
  el rol Empleado sin perder nombre de usuario, contraseña, empleado, estado ni registros de
  auditoría. DEBEN recibir además el rol TI solo las cuentas activas marcadas como personal y como
  superusuario; las demás con alguna de esas marcas las pierden, y la migración DEBE mostrar sus
  nombres de usuario. *Inferido:* la migración no registra eventos de auditoría porque no la hace una
  persona (como en la 003).
- **FR-019**: *Inferido:* `createsuperuser` DEBE dar a la cuenta los roles Empleado y TI. Sin esto,
  en una instalación nueva nadie podría tener el rol TI: la primera cuenta no puede dárselo a sí
  misma (B2) y no hay otra que lo haga.

**Consola de TI**

- **FR-020**: TI DEBE poder asignar y quitar roles a un usuario desde su edición en `/admin`. El
  listado de usuarios muestra los roles y permite filtrar por rol. *Inferido:* el alta no cambia; los
  roles adicionales se asignan en la edición, que se abre al terminar el alta.
- **FR-021**: Nadie DEBE poder agregar, cambiar ni quitar sus propios roles (B2): se ven sin poder
  editarse, y un envío manipulado no los modifica.
- **FR-022**: El rol TI DEBE ser el único control del acceso a la consola `/admin`: asignarlo da
  acceso a todo lo que la consola ofrece y quitarlo lo retira en el siguiente clic. La edición de
  usuarios NO DEBE mostrar las marcas de personal ni de superusuario, y ningún otro rol da acceso a
  la consola. La decisión de permisos de la intranet sigue sin mirar esas marcas (FR-007). Ningún otro
  guardado de la cuenta, tampoco el de una contraseña, DEBE cambiar su acceso ni su estado.
- **FR-034**: La consola NO DEBE permitir borrar cuentas, ni una por una ni en lote: solo
  desactivarlas. Nadie DEBE poder desactivar su propia cuenta, tampoco con un envío manipulado. Con
  FR-021, siempre queda al menos una persona de TI activa.
- **FR-023**: TI DEBE poder crear roles y editar el nombre, la descripción y los permisos de los que
  no son de sistema, y también los permisos del rol Empleado. Los permisos del rol TI solo los cambia
  `sync_permissions`. Un rol de sistema o asignado a alguien NO DEBE poder borrarse.
- **FR-024**: La lista de permisos DEBE poder consultarse en la consola, pero NO DEBE poder
  editarse, agregarse ni borrarse a mano.

**Barra lateral**

- **FR-025**: La barra lateral DEBE mostrar bajo el nombre los roles de la persona en lugar del texto
  fijo "Rol del usuario". *Inferido:* si tiene otros roles además de Empleado, se muestran solo los
  otros, en orden alfabético y separados por " · "; si solo tiene Empleado, "Empleado"; si no tiene
  ninguno, "Sin rol".
- **FR-026**: El menú DEBE mostrar "Home" a todas las personas, y cada módulo solo si su pantalla
  existe y la persona tiene su permiso en cualquier alcance. En esta spec ningún módulo tiene
  pantalla, así que la entrada fija "Empleados/Usuarios" DEBE desaparecer; vuelve en la 005, que la
  agrega con su permiso.
- **FR-027**: *Inferido:* el menú DEBE resaltar "Home" solo en el inicio; en "Cambiar contraseña" no
  resalta ningún módulo. Hoy "Home" aparece resaltado siempre.

**Auditoría**

- **FR-028**: Toda escritura de la intranet denegada a una persona con sesión DEBE dejar un registro
  en la auditoría con resultado denegado: quién, cuándo, qué permiso faltó, qué se intentó y, si lo
  hay, sobre qué registro. El registro se conserva aunque la operación no se guarde.
- **FR-029**: Las consultas denegadas y las visitas sin sesión NO DEBEN generar registros de
  denegación. *Inferido:* la consola `/admin` queda fuera de FR-028, porque no usa el catálogo de
  permisos.
- **FR-030**: Los cambios de roles de un usuario, la desactivación y reactivación de su cuenta, y el
  alta, la edición, el borrado y los cambios de permisos o alcances de un rol DEBEN registrarse en la
  auditoría del proyecto con quién, cuándo, el usuario o rol afectado y los valores anterior y nuevo,
  además del historial de la consola. El cambio y su registro se guardan juntos o no se guarda
  ninguno, y guardar sin cambios no registra nada. También se registra cada contraseña que TI cambia
  a otra cuenta en la consola, sin la contraseña. *Inferido:* el registro del alta de una cuenta incluye sus roles iniciales, y
  `sync_permissions` no registra eventos, porque no lo ejecuta una persona de la intranet. Los
  códigos de las acciones van en `plan.md`.

**Datos de prueba**

- **FR-031**: `seed_dev` DEBE asignar roles a las cuentas de prueba, solo con el modo de desarrollo
  encendido y sin duplicar al repetirse. *Inferido:* además de `ti` y `empleado` crea `rh` y `jefe`,
  con sus empleados; `jefe` está en el mismo departamento que `empleado`, para poder probar el
  alcance "departamento" en la 005.

**Cambios a specs y documentos anteriores**

- **FR-032**: Esta spec sustituye: de la 001, el rol y los módulos fijos de FR-014; de la 002, la
  frase "el rol y los módulos siguen siendo marcadores" de FR-008 y el supuesto de que las cuentas se
  crean sin roles; y de la 003, el contenido de `seed_dev` (FR-028), que se amplía, y el caso borde
  "Usuario vinculado que se borra", porque las cuentas ya no se borran (FR-034). El resto
  del acceso (entrar, salir, sesión y contraseñas) NO DEBE cambiar.
- **FR-033**: Los documentos vinculantes DEBEN corregirse en el mismo commit que esta spec, para que
  no la contradigan:
  - `docs/PERMISOS.md` §3, §6, §7 y §12: indicar qué permisos, reglas, roles y filas entran en la 004
    y cuáles llegan con su módulo, y agregar las filas con empleados de FR-016.
  - `docs/PERMISOS.md` §2 y `docs/ARQUITECTURA.md` §5 y §7: el rol TI da y quita la consola (FR-022),
    y `createsuperuser` asigna los roles Empleado y TI (FR-019).
  - `docs/PERMISOS.md` §10: los cambios de roles y la desactivación y reactivación de cuentas también
    van a la auditoría del proyecto (FR-030).
  - `docs/PERMISOS.md` §2 y `docs/ARQUITECTURA.md` §7: las cuentas no se borran, solo se desactivan, y
    nadie desactiva la suya (FR-034).

### Key Entities

- **Permiso**: una acción concreta sobre un módulo (p. ej. `employees.view`), con descripción y
  alcances válidos. Nace del catálogo en código; nadie lo crea a mano.
- **Rol**: paquete con nombre único de permisos con su alcance. Puede ser de sistema (Empleado y TI),
  y entonces no se borra ni se renombra. Es genérico: nunca por departamento. Solo el rol TI da
  además acceso a la consola.
- **Permiso de un rol**: qué permiso da un rol y con qué alcance. Un permiso aparece una sola vez
  por rol.
- **Rol de un usuario**: qué roles tiene cada cuenta. Una cuenta puede tener varios; sus permisos se
  suman.
- **Empleado (ya existe, 003)**: aporta el departamento y el jefe directo con los que se evalúan los
  alcances. Es el primer recurso protegido por permisos.
- **Registro de auditoría (ya existe, 002)**: esta spec estrena el resultado "denegado".

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: El 100 % de las filas de decisión de FR-016 da el resultado esperado, y cada paso del
  algoritmo tiene al menos una.
- **SC-002**: Para el 100 % de las combinaciones de persona y empleado de los datos de prueba, el
  listado y la decisión individual coinciden: ningún registro de más ni de menos.
- **SC-003**: Tras aplicar la migración, el 100 % de las cuentas tiene el rol Empleado, el número de
  cuentas es el mismo y todas las activas entran a la intranet con las credenciales de siempre.
- **SC-004**: El 100 % de los cambios de rol se refleja en el siguiente clic de la persona, sin
  volver a entrar.
- **SC-005**: Ningún intento de cambiar los propios roles tiene efecto, tampoco con un envío
  manipulado; y el 100 % de las cuentas activas con acceso a la consola tiene el rol TI, y viceversa.
  Ninguna operación de la consola deja la intranet sin una persona de TI activa.
- **SC-006**: El 100 % de las escrituras denegadas deja exactamente un registro de auditoría y ningún
  cambio en los datos; el 100 % de los cambios de roles, de permisos de un rol y de estado de una
  cuenta deja uno con los valores anterior y nuevo.
- **SC-007**: Ninguna acción de escritura de la intranet queda sin permiso fuera de las tres
  excepciones de FR-015.
- **SC-008**: Una persona de TI asigna un rol a otra en menos de 1 minuto.
- **SC-009**: Con 2,000 empleados y 2,000 cuentas con roles, el inicio se muestra en menos de
  1 segundo.
- **SC-010**: Ejecutar por segunda vez `sync_permissions` o `seed_dev` deja el mismo número de
  permisos, roles, cuentas y asignaciones.

## Interfaz *(obligatoria: si la spec no tiene pantallas, escribir solo "Sin interfaz")*

Esta spec no agrega pantallas a la intranet. Cambia el contenido de la barra lateral y usa la página
403 que ya existe. La consola `/admin` conserva la apariencia nativa de Django y no se mide, como en
la 002 y la 003.

**Referencia visual**: sin boceto propio. La barra lateral se mide contra el layout base aprobado:
- Boceto: `design/mockups/005-empleados/empleados.html`, según la sección "001-fundacion / layout
  base" de `design/mockups/README.md`.
- Captura aprobada: `specs/001-fundacion/capturas/inicio-lateral-visible.png`. No se usa
  `specs/002-autenticacion/capturas/sidebar-inicio.png`: se tomó con colores de alto contraste y no
  muestra los del tema.

**Mapa de elementos**: el del layout base en `design/mockups/README.md`, sin elementos nuevos
(`user-role`, `nav` y `nav-item`). Al cerrar la historia 5 se actualiza ahí la nota que llama
"marcadores fijos" al rol y los módulos, y se anota como diferencia intencional que "Ítem normal" no
existe hasta la 005. Las capturas nuevas van en `specs/004-autorizacion/capturas/`.

**Criterios visuales**:
1. Bajo el nombre se lee el rol real (con `ti`, "TI"; con `empleado`, "Empleado") y no aparece "Rol
   del usuario" en ninguna pantalla.
2. El rol conserva tamaño, color y posición de la captura de la 001 (12 px, centrado bajo el
   nombre), con tolerancia de ±2 px.
3. Con varios roles se separan con " · " ("Jefe · RH"). Si no caben en una línea, continúan centrados
   en la siguiente, sin cortarse ni ensanchar la barra.
4. Con `ti` y con `empleado`, el menú muestra solo "Home", con el ícono, el tamaño y la posición de
   la captura de la 001, sin hueco ni separador donde estaba "Empleados/Usuarios".
5. "Cambiar contraseña" y "Cerrar sesión" siguen al pie de la barra, sin cambios.
6. En el inicio, "Home" aparece como activo; en "Cambiar contraseña" ningún módulo aparece activo.
7. La página 403 conserva su aspecto: código, "Acceso denegado", "No tienes permiso para ver esta
   página." y el botón "Ir al inicio".
8. Consola (revisión funcional, sin medir): textos en español; los roles se ven y se editan en la
   edición de otro usuario; en la propia se ven sin controles para cambiarlos; no aparecen "Grupos",
   "Permisos de usuario", las casillas de personal y superusuario ni la opción de borrar cuentas.

## Permisos *(obligatoria si la spec muestra o modifica datos)*

- **Permisos que usa**: esta spec crea el catálogo con los seis permisos de FR-001. Ninguna
  pantalla los usa todavía: las que protegen llegan con la 005, la 006 y la 007.
- **Permisos o recursos nuevos**: ninguno fuera de `docs/PERMISOS.md` §3. `employees.view_sensitive`
  (P5) no se agrega: los datos sensibles se deciden en la 007.
- **Recurso protegido**: Empleado, con su dueño (la cuenta vinculada) y su departamento, según
  `docs/PERMISOS.md` §4. Documento se declara en la 007, cuando exista.
- **Consola**: asignar roles y editar sus permisos se hace en `/admin`, fuera del catálogo
  (`docs/PERMISOS.md` §3). Ahí aplican la regla de dominio B2 y el límite de
  no desactivar la propia cuenta (FR-034).
- **Revisión**: por el art. IV de la constitución, los cambios de permisos llevan revisión
  independiente.

## Assumptions

- La spec 003 está integrada en `main`: existen el empleado con departamento y jefe directo, su
  vínculo con la cuenta y la auditoría.
- **Riesgo alto**: esta spec define la seguridad de toda la intranet y migra las cuentas existentes.
  `plan.md` la trata así, con verificación independiente y un respaldo antes de migrar.
- Las únicas escrituras que hoy existen en la intranet son las tres excepciones de FR-015. La
  auditoría de denegaciones y el control de escrituras se prueban con acciones de prueba; la primera
  escritura real protegida llega con la 005.
- Los empleados inactivos se tratan igual que los activos al decidir: las bajas y su efecto en la
  cuenta (P14) son de la 005.
- Cada módulo futuro (vacaciones, tickets, contenidos) agrega en su propia spec sus permisos, roles,
  recursos, reglas y filas de prueba, con el checklist de `docs/PERMISOS.md` §11.2.
- El menú de módulos especializados (`module.rh.access` y similares) no muestra entradas mientras no
  exista la pantalla del módulo.
- Al desplegar se aplica la migración y se ejecuta `sync_permissions`, en ese orden, como indica
  `docs/ARQUITECTURA.md` §10.
- Al cerrar la spec, los fragmentos de código de `docs/PERMISOS.md` §9 y `docs/ARQUITECTURA.md` §11.3
  se sustituyen por la ruta de los archivos reales.
- Fuera de alcance: pantalla de empleados y bajas (005), catálogo de usuarios (006), expedientes y
  datos sensibles (007), los módulos de tickets, vacaciones y contenidos, las audiencias
  (`docs/PERMISOS.md` §8) y las extensiones previstas (§14).
