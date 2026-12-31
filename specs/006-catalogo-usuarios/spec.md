# Feature Specification: Usuarios en sistema

**Feature Branch**: `006-catalogo-usuarios`

**Created**: 2026-12-25

**Status**: Implementada (2026-12-31)

**Input**: User description: "para la 006. La rama nueva sale de main. realiza las preguntas necesarias para desarrollar a detalle la spec"

> **Nota sobre el nivel técnico.** Como las anteriores, esta spec nombra algunas piezas de
> `docs/PERMISOS.md` (`users.view`, `users.manage`, roles y reglas de bloqueo) porque son el contrato
> que protege estas pantallas. Las rutas y la implementación van en `plan.md`.

> **Cambia lo previsto para la 006.** Iba a ser un catálogo de solo lectura con enlaces a `/admin`
> (decisión 19). Ahora TI también crea y administra las cuentas desde la intranet, con ventanas como
> las de empleados. Sustituye a la decisión 19 y, en lo que toca a las cuentas, a la 6.

## Clarifications

### Session 2026-12-25

- Q: ¿Cómo se llega a una cuenta desactivada? → A: Con un filtro "Estado", igual que en empleados: empieza en "Activas" y ofrece "Desactivadas".
- Q: ¿Cómo se llaman la pestaña y el título de la lista? → A: Los dos dicen "Usuarios en sistema", sin la palabra "Activos", con cualquier estado elegido.
- Q: El boceto pone el teléfono en la tarjeta. ¿Qué va en ese renglón? → A: El último acceso, con la fecha o "Nunca ha entrado".
- Q: El boceto termina la tarjeta con "ID: USR-0000". ¿Qué va al pie? → A: El número de empleado, el mismo del directorio; sin empleado, "Sin empleado".
- Q: ¿Qué filtros lleva además de la búsqueda, el rol y el estado? → A: Sucursal y departamento.
- Q: ¿La 006 avisa a TI qué empleados no tienen cuenta? → A: No, queda fuera.
- Q: ¿Dónde se crean y modifican las cuentas? → A: En la intranet, en una sola ventana para el alta y la edición, como la de empleados. Pide un permiso nuevo, `users.manage`.
- Q: ¿Qué pide la ventana? → A: Usuario, empleado y roles. El nombre sale del empleado; solo se escribe en las cuentas sin empleado. La barra lateral pasa a mostrar el nombre del empleado.
- Q: ¿Dónde se activa o desactiva una cuenta? → A: En el menú ⋮, con confirmación, como "Dar de baja" y "Reactivar" en empleados.
- Q: ¿Qué hace "Restablecer contraseña"? → A: Pide confirmar y genera una contraseña nueva, que se muestra una sola vez.
- Q: ¿Qué pasa con la pantalla de usuarios de `/admin`? → A: Se conserva igual, como respaldo.
- Q: TI corrige el empleado de una cuenta y la persona anterior ya conoce la contraseña. ¿Qué hace el sistema al guardar? → A: Genera una contraseña nueva, que se muestra una sola vez, y cierra las sesiones: la persona anterior ya no puede entrar.
- Q: ¿La búsqueda encuentra también por número de empleado? → A: No: solo por nombre de usuario, nombre de la persona y correo.
- Q: Si TI cambia solo el nombre de una cuenta sin empleado, ¿queda en la auditoría? → A: Sí, con el nombre anterior y el nuevo, en la intranet y también en `/admin`, que hoy no lo registra.
- Q: Otra persona de TI cambió el empleado, el usuario o el nombre de la cuenta mientras yo la tenía abierta. ¿Qué pasa al guardar? → A: No se guarda nada y se avisa, igual que con los roles y el estado. Vale en la intranet; `/admin` sigue comparando solo roles y estado.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - TI encuentra una cuenta (Priority: P1)

Una persona de TI abre "Empleados/Usuarios" en el menú y pasa a la pestaña "Usuarios en sistema". Ve
las cuentas en tarjetas, con sus roles, su empleado y su último acceso. Busca por usuario, nombre o
correo, y filtra por rol, sucursal, departamento o estado. Quien no es de TI no ve la pestaña.

**Why this priority**: es la pantalla de la que parten todas las demás historias, y por sí sola
responde quién tiene acceso, con qué roles y si lo usa.

**Independent Test**: con la cuenta `ti`, abrir la pestaña, buscar la cuenta de una persona por su
apellido, filtrar por un rol y ver las desactivadas; con `rh`, `jefe` y `empleado`, comprobar que la
pestaña no aparece y que su dirección se niega.

**Acceptance Scenarios**:

1. **Given** la cuenta `ti`, **When** abre "Empleados/Usuarios" y pulsa la pestaña "Usuarios en
   sistema", **Then** ve las cuentas activas en tarjetas, 12 por página, ordenadas por nombre de
   usuario, y la pestaña indica cuántas cuentas activas hay.
2. **Given** Ana López, número 1024, con la cuenta `ana.lopez` y los roles Empleado, Jefe y RH,
   **When** TI ve su tarjeta, **Then** lee "ana.lopez", "Jefe · RH", su nombre, su correo, su último
   acceso, su departamento, su sucursal y "ID: 1024".
3. **Given** una cuenta que solo tiene el rol Empleado y nunca ha entrado, **When** TI ve su tarjeta,
   **Then** lee "Empleado" y "Nunca ha entrado".
4. **Given** una cuenta técnica sin empleado, **When** TI ve su tarjeta, **Then** lee "Sin correo",
   "Sin departamento" y "Sin sucursal", y al pie, "Sin empleado".
5. **Given** la pestaña abierta, **When** TI escribe "lopez", **Then** la lista se actualiza sin
   recargar la página y muestra las cuentas con "lopez" en el usuario, en el correo o en el nombre
   del empleado, con o sin acento.
6. **Given** cuentas de varias sucursales y roles, **When** elige "Monterrey" y "Jefe", **Then** solo
   ve las que cumplen ambos filtros y el contador indica cuántas son; al pasar de página se conservan,
   y "Limpiar filtros" vuelve a todas las activas.
7. **Given** cuentas desactivadas, **When** elige "Desactivadas" en "Estado", **Then** ve solo esas,
   con la etiqueta "Desactivada", y el título sigue siendo "Usuarios en sistema".
8. **Given** las cuentas `rh`, `jefe` y `empleado`, **When** abren "Empleados/Usuarios", **Then** ven
   el directorio como en la 005, sin la pestaña; **When** escriben la dirección de los usuarios,
   **Then** se les niega el acceso.

---

### User Story 2 - TI crea una cuenta (Priority: P1)

RH registró a una persona y TI le crea su acceso sin salir de la intranet: pulsa "+ Nuevo Usuario",
escribe el nombre de usuario, elige a su empleado, marca sus roles y guarda. La ventana muestra la
contraseña inicial una sola vez para entregársela.

**Why this priority**: sin cuenta, la persona no entra. Es la tarea más frecuente de TI con las
cuentas y hoy exige pasar por la consola y dar los roles en un segundo paso.

**Independent Test**: con `ti`, crear la cuenta de un empleado de prueba con el rol Jefe, copiar la
contraseña, entrar con ella en otra sesión y comprobar el rol en la barra lateral.

**Acceptance Scenarios**:

1. **Given** Ana López, empleada activa sin cuenta, **When** TI abre "+ Nuevo Usuario", escribe
   "ana.lopez", elige "Ana López (1024)", marca "Jefe" y guarda, **Then** la cuenta queda creada con
   los roles Empleado y Jefe, y la ventana muestra el usuario y su contraseña inicial con el aviso
   "Se muestra una sola vez; entréguela a la persona de forma segura.".
2. **Given** la contraseña a la vista, **When** TI pulsa "Listo", **Then** la ventana se cierra, la
   lista se actualiza y la contraseña no puede volver a verse en ningún lado.
3. **Given** la cuenta recién creada, **When** Ana entra con "ana.lopez" o con su correo y esa
   contraseña, **Then** entra, y la barra lateral dice "Ana López" y "Jefe".
4. **Given** el nombre de usuario "ANA.LOPEZ" y otra cuenta "ana.lopez", **When** TI guarda, **Then**
   la ventana sigue abierta con lo escrito y el error bajo el campo; no se crea nada.
5. **Given** la ventana de alta, **When** TI abre la lista de empleados, **Then** solo aparecen
   empleados activos y sin cuenta, y la opción "Sin empleado".
6. **Given** TI elige "Sin empleado", **When** completa el alta, **Then** puede escribir nombre y
   apellidos, y la cuenta creada entra solo con su nombre de usuario.
7. **Given** la cuenta `rh`, **When** envía directamente la petición de alta, **Then** se le niega, no
   se crea nada y el intento queda en la auditoría.

---

### User Story 3 - TI modifica una cuenta y sus roles (Priority: P2)

Una persona cambia de puesto. TI abre ⋮ → "Editar" en su tarjeta: es la misma ventana del alta, con los
datos ya cargados. Cambia sus roles y guarda; la persona los tiene desde su siguiente clic.

**Why this priority**: los cambios de rol son la siguiente tarea en frecuencia, y la consola sirve
de respaldo mientras tanto.

**Independent Test**: con `ti`, agregar el rol RH a `empleado`, comprobar en otra sesión que ve las
opciones de RH, quitárselo y comprobar que las pierde.

**Acceptance Scenarios**:

1. **Given** la cuenta `empleado`, **When** TI abre "Editar", **Then** ve la misma ventana del alta,
   con el título "Editar Usuario", el botón "Guardar Cambios" y sus datos cargados.
2. **Given** la edición abierta, **When** TI marca "RH" y guarda, **Then** la tarjeta muestra "RH", la
   lista conserva la búsqueda, los filtros y la página, y la persona ve las opciones de RH en su
   siguiente clic, sin volver a entrar.
3. **Given** la cuenta `ana.lopez`, vinculada por error a la Ana López 1024, que ya conoce la contraseña y
   tiene la sesión abierta, **When** TI elige a la Ana López 1301 y guarda, **Then** la ventana muestra una
   contraseña nueva para la 1301, y la 1024 pierde su sesión y no entra ni con la contraseña anterior ni
   con su correo.
4. **Given** la cuenta propia de quien edita, **When** abre "Editar", **Then** ve sus roles sin poder
   cambiarlos, y un envío manipulado se rechaza y no guarda nada.
5. **Given** dos personas de TI con la misma cuenta abierta, **When** la segunda guarda después de que
   la primera cambió el usuario, el empleado, el nombre, los roles o el estado, **Then** no se guarda
   nada y se le avisa que los datos cambiaron; la cuenta sigue como la dejó la primera.
6. **Given** la edición abierta, **When** TI guarda sin cambiar nada, **Then** la ventana se cierra y
   no queda registro de auditoría.

---

### User Story 4 - TI restablece una contraseña (Priority: P2)

Alguien olvidó su contraseña y llama a TI. TI busca su tarjeta, elige ⋮ → "Restablecer contraseña",
confirma y le dicta la nueva.

**Why this priority**: es la petición de soporte más urgente: la persona no puede trabajar. Va después
del alta porque ya existe en la consola.

**Independent Test**: con `ti`, restablecer la contraseña de `empleado` con su sesión abierta en otro
navegador; comprobar que esa sesión deja de servir, que la contraseña anterior no entra y la nueva sí.

**Acceptance Scenarios**:

1. **Given** la cuenta activa de Ana, **When** TI elige "Restablecer contraseña", **Then** una ventana
   pide confirmar con el nombre de usuario y el de la persona, y avisa que la contraseña actual dejará
   de servir y que se cerrarán sus sesiones.
2. **Given** la confirmación, **When** TI confirma, **Then** la misma ventana muestra la contraseña
   nueva una sola vez, con el mismo aviso del alta.
3. **Given** la confirmación, **When** TI pulsa "Cancelar", **Then** la contraseña de Ana sigue siendo
   la de siempre.
4. **Given** la tarjeta propia de quien usa la pantalla, **When** abre ⋮, **Then** no ve "Restablecer
   contraseña": para la suya usa "Cambiar contraseña", que pide la actual.

---

### User Story 5 - TI desactiva y activa una cuenta (Priority: P2)

Una persona se va de permiso largo, o hay sospecha de que alguien más usa su cuenta. TI la desactiva
desde ⋮ y el acceso se corta en el momento. Cuando regresa, la activa. También activa la cuenta de
quien RH reactivó en el directorio.

**Why this priority**: corta un acceso con urgencia y completa el regreso de una baja, que hoy termina
en la consola.

**Independent Test**: con `ti`, desactivar `empleado` con su sesión abierta, comprobar que la pierde y
que no entra; activarla y comprobar que entra con su contraseña de siempre.

**Acceptance Scenarios**:

1. **Given** la cuenta activa de Ana y su sesión abierta, **When** TI elige "Desactivar" y confirma,
   **Then** Ana pierde el acceso en su siguiente clic, la tarjeta sale de "Activas" y Ana sigue en el
   directorio de empleados.
2. **Given** la cuenta desactivada de Ana y Ana activa como empleada, **When** TI elige "Activar" y
   confirma, **Then** Ana entra con su contraseña de siempre, y una sesión anterior ya no sirve.
3. **Given** una cuenta cuyo empleado está dado de baja, **When** TI elige "Activar", **Then** la
   ventana no lo permite y dice "El empleado de esta cuenta está dado de baja; reactívalo primero en
   el directorio.".
4. **Given** la tarjeta propia, **When** la persona abre ⋮, **Then** no ve "Desactivar", y un envío
   directo se rechaza.

---

### Edge Cases

- **Búsqueda con mayúsculas, acentos o espacios de más**: "LOPEZ", "lópez" y " López " dan el mismo
  resultado. "Ana López" encuentra a quien tiene "Ana" en el nombre y "López" en los apellidos.
- **Cuenta sin empleado**: se encuentra por su usuario o por su propio nombre, y solo aparece con
  "Todas las sucursales" y "Todos los departamentos".
- **Empleado sin departamento o sin sucursal**: la tarjeta dice "Sin departamento" o "Sin sucursal",
  como en el directorio.
- **Filtro por rol "Empleado"**: todas las cuentas lo tienen; muestra solo las que no tienen otro, que
  son las que dicen "Empleado" en su tarjeta.
- **Página que no existe o valor inválido en la dirección**: se muestra la última página con
  resultados y se ignora el valor, como en el directorio.
- **Cambio de empleado en dos pasos** (primero "Sin empleado" y después otra persona): la contraseña se
  restablece en el primero, así que quien tenía la cuenta no conserva el acceso.
- **Cuenta sin empleado que se vincula por primera vez**: conserva su contraseña y sus sesiones; no deja de
  ser de nadie.
- **Muchos roles o textos largos**: la etiqueta se recorta sin deformar la tarjeta; el texto completo
  se puede leer al pasar el cursor y en la edición.
- **Contraseña a la vista y clic fuera de la ventana o tecla Escape**: la ventana no se cierra; solo
  con "Listo". Si se pierde (se cerró el navegador o falló la red), TI restablece la contraseña.
- **Doble envío** (doble clic en "Registrar Usuario" o al confirmar el restablecimiento): no crea dos
  cuentas ni deja a la vista una contraseña que ya no sirve.
- **El empleado elegido recibió otra cuenta, o RH lo dio de baja, con la ventana abierta**: no se guarda
  y el error aparece bajo "Empleado".
- **La cuenta cambió de estado con la confirmación abierta**: al confirmar se informa que ya estaba
  activa o desactivada; no queda un segundo registro.
- **Dos personas de TI se quitan el rol TI o se desactivan mutuamente a la vez**: solo procede una;
  siempre queda al menos una persona de TI activa.
- **Quien usa la pantalla pierde el rol TI con una ventana abierta**: al guardar se le niega y no cambia
  nada.
- **TI le da `users.manage` a otro rol en la consola**: no surte efecto en quien no tenga el rol TI
  (FR-026); no ve las opciones y sus envíos se niegan.
- **TI le da `users.view` a otro rol**: esa persona ve la pestaña y las tarjetas, sin "+ Nuevo Usuario"
  ni ⋮.
- **La sesión vence con una ventana abierta**: se la lleva a la pantalla de acceso completa, como en la
  005.
- **No se puede escribir la auditoría**: el cambio no se guarda y no se muestra ninguna contraseña.
- **Cuenta con empleado que tenía otro nombre guardado**: se ve el del empleado. Si después se le quita
  el empleado, la ventana ofrece el nombre que la cuenta tenía, para corregirlo.

## Requirements *(mandatory)*

### Functional Requirements

**Pestaña y lista**

- **FR-001**: La pantalla "Empleados/Usuarios" DEBE tener dos pestañas para quien tenga `users.view`:
  "Directorio de Empleados" y "Usuarios en sistema", cada una con su contador (empleados activos y
  cuentas activas). Quien no lo tenga DEBE ver solo el directorio, como en la 005, y si escribe la
  dirección de los usuarios DEBE negársele el acceso.
- **FR-002**: Cada pestaña DEBE tener su propia dirección, para guardarla o volver a ella con "Atrás". El
  menú lateral marca "Empleados/Usuarios" como activo en las dos. *Inferido:* al pasar de una pestaña
  a otra, la búsqueda y los filtros empiezan en su valor inicial.
- **FR-003**: Cada tarjeta DEBE mostrar, en este orden: nombre de usuario; roles; nombre y apellidos del
  empleado; correo del empleado (como enlace para escribirle); último acceso; departamento; sucursal;
  y al pie, el número de empleado ("ID: 1024"). Lleva la silueta del directorio.
- **FR-004**: Los roles DEBEN mostrarse con la regla de la barra lateral (004, FR-025): si tiene otros
  además de Empleado, solo los otros, en orden alfabético y separados por " · "; si no, "Empleado".
- **FR-005**: El último acceso es la última vez que la persona entró con su contraseña, no su última
  actividad. DEBE mostrarse como "Último acceso: 24 diciembre 2026", o "Nunca ha entrado".
- **FR-006**: Una cuenta sin empleado DEBE mostrar su propio nombre, si lo tiene, o "Sin nombre"; "Sin
  correo", "Sin departamento" y "Sin sucursal"; y al pie, "Sin empleado".
- **FR-007**: Una cuenta desactivada DEBE llevar al pie la etiqueta "Desactivada". *Inferido:* si además
  su empleado está dado de baja, su nombre va seguido de "(dado de baja)", para distinguirla de las que
  TI sí puede activar.
- **FR-008**: La persona DEBE poder buscar por nombre de usuario, nombre y apellidos del empleado (o de
  la cuenta, si no tiene empleado) y correo, por cualquier parte del texto, sin distinguir mayúsculas ni
  acentos. El número de empleado se ve en la tarjeta, pero no se busca por él.
- **FR-009**: La persona DEBE poder filtrar por rol, sucursal, departamento y estado ("Activas", valor
  inicial, o "Desactivadas"). La búsqueda y los filtros se combinan, y al cambiarlos se vuelve a la
  primera página.
- **FR-010**: La lista DEBE ir ordenada por nombre de usuario y comportarse como el directorio (005,
  FR-004, FR-007 y FR-008): 6, 12 (inicial), 24 o 48 tarjetas por página; actualización sin recargar;
  "Mostrando 12 de 48"; búsqueda y filtros que se conservan al cambiar de página, recargar o volver
  atrás; regreso al inicio de la lista al cambiar de página; y "Limpiar filtros", que no cambia el
  tamaño de página. Sin resultados, DEBE decir "No se encontraron usuarios con esos filtros."
- **FR-011**: Ver las cuentas NO DEBE mostrar contraseñas ni ningún dato derivado de ellas.

**Alta y edición**

- **FR-012**: Quien tenga `users.manage` DEBE ver "+ Nuevo Usuario" y el menú ⋮ de cada tarjeta. En una
  cuenta activa, el menú ofrece "Editar", "Restablecer contraseña" y "Desactivar"; en una desactivada,
  "Editar" y "Activar". A los demás no se les muestra nada de esto, y si envían la petición
  directamente DEBE negarse sin cambiar nada.
- **FR-013**: El alta y la edición DEBEN usar la misma ventana, con los mismos campos y en el mismo
  orden: nombre de usuario, empleado y roles. Solo cambian el título ("Nuevo Usuario" o "Editar
  Usuario"), la descripción, el botón ("Registrar Usuario" o "Guardar Cambios") y que en la edición los
  datos ya están cargados.
- **FR-014**: El nombre de usuario es obligatorio y DEBE cumplir las reglas de la 003 (FR-014): único
  sin distinguir mayúsculas, guardado en minúsculas y sin espacios en los extremos.
- **FR-015**: "Empleado" DEBE ofrecer solo empleados activos y sin cuenta, el actual al editar y "Sin
  empleado". Cada opción se lee "Ana López (1024)". En el alta, la persona DEBE elegir una opción: no
  se guarda una cuenta sin empleado por olvido.
- **FR-016**: "Nombre" y "Apellidos" DEBEN aparecer solo con "Sin empleado", y son opcionales. Con
  empleado, el nombre de la persona es el del empleado, y lo que se envíe en esos campos se ignora.
- **FR-017**: Los roles DEBEN elegirse con casillas, desde el alta. El rol Empleado no aparece: lo tienen
  todas las cuentas y no se quita. *Inferido:* junto al rol TI se avisa que da acceso total, también a
  la consola.
- **FR-018**: Nadie DEBE poder cambiar sus propios roles (B2): en la cuenta propia se ven sin poder
  editarse, y un envío manipulado se rechaza sin guardar nada y queda en la auditoría (FR-030). Su
  propio nombre de usuario sí puede cambiarlo.
- **FR-019**: Con errores, la ventana DEBE seguir abierta, conservar lo escrito y mostrar cada mensaje
  bajo su campo; no se guarda nada. Al guardar bien, la lista se actualiza conservando la búsqueda,
  los filtros y la página; si la cuenta guardada no los cumple, no aparece en ella.
- **FR-020**: Si el nombre de usuario, el empleado, el nombre propio, los roles o el estado de la cuenta
  cambiaron mientras la edición estaba abierta, NO DEBE guardarse nada y DEBE avisarse: "Los datos de esta
  cuenta cambiaron mientras la editaba. No se guardó nada: revise los datos actuales y vuelva a
  intentarlo.". Para seguir, se vuelve a abrir la edición. La consola conserva su regla, que solo compara
  roles y estado (004).
- **FR-037**: Cuando una cuenta deja de ser de su empleado, porque TI elige a otro, guardar DEBE además
  generar una contraseña nueva, mostrarla como en FR-021 y cerrar las sesiones de la cuenta: ocurre todo o
  nada. La ventana DEBE advertirlo junto al campo "Empleado" antes de guardar. *Inferido:* también al
  elegir "Sin empleado"; y en la cuenta propia, el empleado que ya tiene se ve sin poder cambiarse: lo
  cambia otra persona de TI.
- **FR-021**: El alta DEBE generar una contraseña inicial y mostrarla una sola vez en la ventana, junto
  al nombre de usuario y al aviso "Se muestra una sola vez; entréguela a la persona de forma segura.".
  Esa ventana solo se cierra con "Listo". La contraseña NO DEBE guardarse legible, ni quedar en la
  auditoría, en los registros del servidor ni en la memoria del navegador.

**Contraseña y estado**

- **FR-022**: "Restablecer contraseña" DEBE pedir confirmación con el nombre de usuario, el de la persona
  y las consecuencias: la contraseña actual deja de servir y se cierran sus sesiones. Al confirmar,
  genera otra y la muestra como en FR-021. No se ofrece en cuentas desactivadas.
- **FR-023**: "Desactivar" DEBE pedir confirmación con sus consecuencias: la persona ya no podrá entrar,
  se cerrarán sus sesiones y, si su empleado está activo, seguirá en el directorio. El acceso se corta de
  inmediato. No borra la cuenta, sus roles ni su vínculo.
- **FR-024**: "Activar" DEBE pedir confirmación y avisar que la persona entrará con su contraseña de
  siempre. Si su empleado está dado de baja, NO DEBE permitirse, con el mensaje de la 005 ("El empleado
  de esta cuenta está dado de baja; reactívalo primero en el directorio.").
- **FR-025**: En la cuenta propia, el menú ⋮ DEBE ofrecer solo "Editar", y desactivarla o restablecer su
  contraseña DEBE rechazarse también con un envío directo. *Inferido, para la contraseña:* "Cambiar
  contraseña" pide la actual; restablecerla sin pedirla dejaría a cualquiera quedarse con la cuenta en
  un equipo con la sesión abierta.

**Permisos y auditoría**

- **FR-026**: DEBE existir el permiso `users.manage` (crear cuentas, editarlas, restablecer su contraseña,
  activarlas y desactivarlas), con el alcance "todos" y, de inicio, solo en el rol TI. Una regla de
  bloqueo nueva DEBE negarlo a quien no tenga el rol TI, aunque otro rol lo reciba: quien administra
  cuentas puede dar el rol TI, así que delegarlo equivaldría a dar acceso total.
- **FR-027**: Toda consulta y toda escritura de esta spec DEBE decidirse con el sistema de permisos de la
  004, no con lo que se muestre en pantalla.
- **FR-028**: Aplicar esta spec a una instalación existente DEBE dar `users.manage` al rol TI y no DEBE
  cambiar ningún otro rol, permiso, cuenta ni vínculo.
- **FR-029**: Cada alta, edición, activación, desactivación y restablecimiento DEBE dejar exactamente un
  registro de auditoría de la cuenta, con las mismas acciones y valores que en la consola (quién,
  cuándo, valor anterior y nuevo; los roles elegidos van en el registro del alta). Cambiar el
  nombre o los apellidos propios de la cuenta también se registra, aunque no cambie nada más. El cambio y su
  registro se guardan juntos o ninguno; guardar sin cambios no registra nada. Si un cambio de empleado
  restableció la contraseña (FR-037), queda además el registro de ese restablecimiento.
- **FR-030**: Cada escritura negada DEBE quedar en la auditoría, como define la 004. Las consultas no se
  registran, tampoco las negadas.
- **FR-031**: Después de cualquier secuencia de cambios DEBE quedar al menos una persona de TI activa.

**Nombre de la persona, consola y datos de prueba**

- **FR-032**: En las cuentas con empleado, la barra lateral DEBE mostrar el nombre y apellidos del
  empleado; sin empleado, el nombre de la cuenta o, si no tiene, el nombre de usuario. Si RH corrige el
  nombre del empleado, se ve en el siguiente clic. Sustituye el supuesto de la 003 de que ambos nombres
  no se relacionan.
- **FR-033**: La administración de usuarios en `/admin` DEBE conservarse como está, con sus mismas reglas y
  auditoría, incluida la pantalla donde TI escribe una contraseña. Solo cambia que modificar el
  nombre o los apellidos de una cuenta también queda en la auditoría (FR-029). Ahí, cambiar el empleado no restablece la
  contraseña (FR-037 vale solo en la intranet).
- **FR-034**: El enlace "Ver el sitio" de `/admin` DEBE llevar a la pestaña "Usuarios en sistema".
- **FR-035**: `seed_dev` DEBE agregar cuentas de prueba suficientes para llenar al menos dos páginas de
  12, con al menos una desactivada, una sin empleado, una con varios roles y una que nunca ha entrado,
  sin duplicar al repetirse.
- **FR-036**: Los documentos vinculantes DEBEN corregirse en el mismo commit que esta spec:
  `docs/PERMISOS.md` (§3, §6.1, §7, §10, §11 y §12), `docs/ARQUITECTURA.md` (§5 y §7),
  `design/mockups/README.md` (sección 006) y `CONTEXTO_PROYECTO.md` (§4 y §6).

### Key Entities

- **Cuenta (ya existe, 002 a 004)**: acceso a la intranet. Tiene nombre de usuario, roles, estado
  (**activa** o **desactivada**), último acceso y, a lo sumo, un empleado. No se borra. Esta spec no le
  agrega datos; su nombre propio pasa a usarse solo si no tiene empleado.
- **Empleado (ya existe, 003 y 005)**: da a la cuenta su nombre, correo, departamento, sucursal y número.
  Esta spec no lo modifica.
- **Rol (ya existe, 004)**: paquete de permisos. El rol TI recibe `users.manage`.
- **Permiso `users.manage` (nuevo)**: administrar cuentas desde la intranet; solo surte efecto con el rol
  TI.
- **Registro de auditoría (ya existe, 002)**: evento inmutable con quién, qué, sobre quién, resultado y
  valores.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: TI encuentra la cuenta de una persona y lee sus roles y su último acceso en menos de 15
  segundos desde que abre la pestaña.
- **SC-002**: TI crea una cuenta con empleado y roles, y tiene a la vista su contraseña, en menos de 1
  minuto y sin entrar a la consola.
- **SC-003**: TI restablece una contraseña en menos de 30 segundos desde que abre la pestaña.
- **SC-004**: El 100 % de las personas sin el rol TI, con los roles iniciales, no ve la pestaña ni ningún
  dato de las cuentas.
- **SC-005**: El 100 % de los intentos de administrar cuentas de quien no tiene el rol TI, también los
  enviados sin usar la pantalla, se niega, no cambia ningún dato y queda en la auditoría.
- **SC-006**: El 100 % de las altas, ediciones, activaciones, desactivaciones y restablecimientos deja
  exactamente un registro de auditoría, más uno del restablecimiento si cambió de empleado, y ninguno
  contiene una contraseña.
- **SC-007**: El 100 % de las cuentas desactivadas, de las contraseñas restablecidas y de los cambios de
  empleado corta las sesiones abiertas de la persona anterior en su siguiente acción.
- **SC-008**: Con 2,000 cuentas, abrir la pestaña, buscar, filtrar o cambiar de página muestra resultados
  en menos de 1 segundo, también con 48 tarjetas por página.
- **SC-009**: En el 100 % de las cuentas con empleado, el nombre de la barra lateral y el del directorio
  coinciden.

## Interfaz *(obligatoria: si la spec no tiene pantallas, escribir solo "Sin interfaz")*

**Referencia visual**: con las notas de la sección 006 de `design/mockups/README.md`, que mandan sobre
el boceto:
- Pestaña y lista: boceto `design/mockups/006-catalogo-usuarios/usuarios.html` (vista previa
  `usuarios.png`).
- Ventana de alta y edición: sin boceto. Patrón: la ventana de empleados,
  `specs/005-empleados/capturas/ventana-alta.png` y `ventana-edicion.png`.
- Ventanas de restablecer contraseña, desactivar y activar: sin boceto. Patrón: las de baja y
  reactivación, `specs/005-empleados/capturas/ventana-baja.png` y `ventana-reactivar.png`.

**Mapa de elementos**: en la sección `006-catalogo-usuarios / usuarios` de `design/mockups/README.md`.

**Criterios visuales** (a 1920×1080, con tolerancia de ±2 px en las medidas del mapa):
1. Barra con dos pestañas del mismo ancho: "Directorio de Empleados" con "N empleados" y "Usuarios en
   sistema" con "N usuarios". La activa va sobre fondo blanco con sombra; la otra, sin fondo. Con `rh`,
   `jefe` y `empleado` solo existe la primera, a todo el ancho, igual que en la 005.
2. De arriba abajo: pestañas, franja de filtros, línea "Usuarios en sistema" con "Mostrando X de Y" y
   "Ordenar por: Nombre de usuario (A-Z)", rejilla y paginación con "Mostrar: 12". Ningún texto dice
   "Activos".
3. Franja de filtros en una sola fila: búsqueda, rol, sucursal, departamento, estado, "Limpiar filtros" y,
   a la derecha, "+ Nuevo Usuario" en `--color-primary`. Con menos ancho pasa a más filas sin
   desplazamiento horizontal.
4. Rejilla de 4 tarjetas por fila; con menos ancho pasa a 3, 2 y 1, como el directorio.
5. Tarjeta: silueta circular, nombre de usuario, roles en etiqueta redondeada y cinco líneas con ícono:
   empleado, correo, último acceso, departamento y sucursal. Al pie, tras una línea divisoria, "ID: 1024".
   Todas miden lo mismo, también las de cuentas sin empleado.
6. Una cuenta desactivada lleva al pie la etiqueta "Desactivada" en `--color-danger-soft` con
   `--color-danger`, igual que "Dado de baja" en el directorio: se distingue por el texto, no solo por el
   color.
7. Menú ⋮ en la esquina superior derecha, con la medida y el estilo del directorio: "Editar",
   "Restablecer contraseña" y "Desactivar", en ese orden y con ícono; en la tarjeta propia, solo "Editar".
8. Ventana de alta y edición: encabezado, campos, pie y ancho de la ventana de empleados. "Empleado" ocupa
   todo el ancho; "Nombre" y "Apellidos" aparecen debajo, en dos columnas, solo con "Sin empleado"; los
   roles van en casillas. Los errores van en `--color-danger` con ícono bajo su campo.
9. Contraseña a la vista: nombre de usuario y contraseña en texto grande que se puede seleccionar, el
   aviso de que se muestra una sola vez y un único botón, "Listo". Sin X.
10. Ventanas de confirmación: con el nombre de usuario, el de la persona y la lista de consecuencias. El
    botón "Desactivar" va en `--color-danger`; "Restablecer" y "Activar", en `--color-primary`; "Cancelar",
    en el estilo secundario y con el foco inicial.

## Permisos *(obligatoria si la spec muestra o modifica datos)*

- **Permisos que usa**: `users.view` (pestaña y lista) y `users.manage` (alta, edición, contraseña,
  activar y desactivar).
- **Permiso nuevo**: `users.manage`, solo con alcance `all`. Se sigue el checklist de `docs/PERMISOS.md`
  §11.2.
- **Matriz de roles**:

  | Rol | `users.view` | `users.manage` |
  |---|---|---|
  | `Empleado`, `Jefe`, `RH` | — | — |
  | `TI` | todos (sin cambio) | **todos (nuevo)** |

- **Reglas de bloqueo** (`docs/PERMISOS.md` §6.1):
  - **B6 (nueva)**: `users.manage` se niega a quien no tenga el rol `TI`, reconocido por la clave del rol.
    Se evalúa en la puerta única, así que también oculta las opciones.
  - **B7 (nueva)**: nadie desactiva su propia cuenta (vigente en la consola desde la 004, FR-034) ni
    restablece su propia contraseña desde la intranet.
  - **B2** (nadie cambia sus propios roles) se extiende a la intranet.
- **Revisión**: el cambio toca permisos y accesos; por el art. IV de la constitución lleva revisión
  independiente.

## Assumptions

- La 005 está integrada en `main`: directorio, ventanas, menú y cierre de sesiones al desactivar.
- **Riesgo alto**: quien use estas ventanas puede dar acceso total. `plan.md` lo trata así, con
  verificación independiente.
- Se reutilizan las reglas de cuentas de la 002 a la 005; esta spec no inventa otras para la consola ni
  para la intranet.
- Las cuentas siguen siendo tarea exclusiva de TI. Si algún día otra área debe crear cuentas, se revisa
  la regla B6 en una spec propia.
- El orden es siempre por nombre de usuario: "Ordenar por" es un texto, no un control, como en la 005.
- La carpeta y la rama conservan el nombre `006-catalogo-usuarios`, que ya usan el boceto y los
  documentos.
- Siguen solo en `/admin`: roles y sus permisos, departamentos, sucursales y la bitácora.
- Fuera de alcance: aviso o lista de empleados sin cuenta, creación de cuentas desde la tarjeta del
  empleado, historial de accesos, bloqueo por intentos, cambio obligatorio de contraseña, botón para
  copiar la contraseña, exportación y cambios masivos.
