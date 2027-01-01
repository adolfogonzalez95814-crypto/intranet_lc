# Feature Specification: Directorio de empleados

**Feature Branch**: `005-empleados`

**Created**: 2026-12-24

**Status**: Implementada (2026-12-25)

**Input**: User description: "005-empleados: directorio de empleados visible para todos, con alta, edición y baja solo para RH y TI. Antes de escribir, comprueba que la rama es 005-empleados, lee la memoria handoff/spec-005-empleados, la decisión 30 de CONTEXTO_PROYECTO.md y la sección 005 de design/mockups/README.md. aparte la pantalla de edicion de un empleado para RH y TI tambien puede ser la misma que se uso para registrarlos, lo comento por si no estaba definido"

> **Nota sobre el nivel técnico.** Como las anteriores, esta spec nombra algunas piezas de
> `docs/PERMISOS.md` (`employees.view`, `employees.manage`, `documents.view`, roles y alcances)
> porque son el contrato que protege estas pantallas. Las rutas, los códigos exactos de auditoría y
> la implementación van en `plan.md`.

> **Cambia comportamiento de la 004.** El rol `Empleado` pasa de ver solo su propio registro a ver a
> todos, y deja de tener `documents.view` (decisión 30, FR-028 a FR-031).

## Clarifications

### Session 2026-12-24

- Q: ¿Quién ve el directorio y qué ve? → A: Todos ven a todos, con los datos de la tarjeta del boceto: nombre, puesto, fecha de nacimiento y edad, correo y teléfono empresariales, departamento, sucursal y número de empleado. Las opciones de alta, edición y baja y el botón "Ver expediente" no se muestran a quien no puede usarlos: solo a RH y TI (decisión 30).
- Q: ¿La edición tiene pantalla propia? → A: No. Es la misma ventana con la que se registra al empleado, con sus datos ya cargados.
- Q: P14 — ¿Dar de baja a un empleado desactiva su cuenta? → A: Sí, en la misma operación. Nadie se da de baja a sí mismo, y a una persona con rol TI solo la da de baja otra persona de TI.
- Q: ¿Quién ve a los empleados dados de baja, y se puede deshacer la baja? → A: RH y TI, con un filtro, y pueden reactivarlos. El resto solo ve a los activos. Al reactivar, la cuenta sigue desactivada hasta que TI la active en `/admin`.
- Q: P23 — ¿La foto del boceto entra en esta spec? → A: No, entra en la 007 con el expediente. En la 005 todas las tarjetas muestran la silueta del boceto y el formulario no pide foto.
- Q: Ana es jefa de tres personas y se da de baja. ¿Qué pasa con ellas? → A: RH recibe un aviso con cuántas son; siguen con Ana como jefa hasta que RH las reasigne una por una.
- Q: ¿La baja guarda fecha de salida o motivo? → A: No. Solo queda quién la hizo y cuándo.
- Q: ¿Se puede registrar a alguien sin departamento o sin sucursal? → A: En la intranet no: ambos son obligatorios, como en el boceto.
- Q: ¿Se construye el selector "Mostrar" del boceto? → A: Sí, con 6, 12, 24 o 48 tarjetas por página; empieza en 12.
- Q: ¿Se puede editar a un empleado dado de baja? → A: Sí. RH y TI ven "Editar" y "Reactivar"; editarlo no lo reactiva.
- Q: ¿Puede TI activar la cuenta de alguien dado de baja? → A: No: primero se reactiva al empleado en el directorio.
- Q: ¿Se puede registrar a alguien antes de su primer día? → A: Sí, y aparece en el directorio desde que se registra.
- Q: P11 — ¿Cuánto tiempo se guardan los datos de las bajas? → A: Por ahora no se borran. El plazo se decide en la 007, junto con los documentos del expediente.
- Q: ¿Cómo se capturan las fechas, si hay navegadores en inglés, Mac y iPhone, y confundir día y mes es crítico? → A: Con tres listas: día, mes con su nombre y año. Se elige o se teclea. Se descartaron el calendario del navegador (en inglés muestra mes/día) y una librería de calendario (al teclear 31/02/1990 guardaba 03/03/1990 sin avisar). Vale para todas las fechas de la intranet.
- Q: ¿Cómo se acomodan en la ventana los campos que no están en el boceto? → A: Por filas: número de empleado y puesto; nombre y apellidos; correo y teléfono; nacimiento e ingreso; departamento y sucursal; jefe directo, a todo el ancho. Al elegir al jefe se lee "Ana López (E-0001)". Los números reales son solo dígitos (p. ej., 1024): el campo lo muestra como ejemplo, pero no valida el formato.
- Q: ¿Qué límites tienen las fechas? → A: Nacimiento, no más de 100 años atrás; ingreso, con 18 años cumplidos ese día y no más de un año en el futuro.

### Session 2026-12-25

- Q: Si alguien dado de baja regresa y TI activa su cuenta, ¿sirve una sesión que dejó abierta antes de la baja? → A: No. La baja cierra sus sesiones, y lo mismo pasa cuando TI desactiva una cuenta en `/admin` (decisión 34, FR-037).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Cualquier persona encuentra a un compañero (Priority: P1)

Cualquier persona con sesión abre "Empleados/Usuarios" en el menú y ve a todos los empleados activos
de la empresa en tarjetas. Busca por nombre, puesto o correo, filtra por sucursal o departamento y
encuentra el teléfono o el correo que necesita, por ejemplo en una urgencia.

**Why this priority**: es la razón de ser del directorio y da valor a toda la empresa por sí sola;
las demás historias parten de esta pantalla.

**Independent Test**: con la cuenta `empleado`, abrir el directorio, buscar a una persona de otro
departamento y otra sucursal, leer su teléfono y su correo, y comprobar que no aparece ninguna opción
de alta, edición, baja ni "Ver expediente".

**Acceptance Scenarios**:

1. **Given** la cuenta `empleado`, **When** abre "Empleados/Usuarios" en el menú, **Then** ve las
   tarjetas de todos los empleados activos, también de otros departamentos y sucursales, 12 por
   página y ordenadas por nombre.
2. **Given** Ana López, analista en "Sistemas" y "Matriz", **When** cualquier persona ve su tarjeta,
   **Then** lee nombre, puesto, fecha de nacimiento con su edad, correo y teléfono empresariales,
   departamento, sucursal y número de empleado.
3. **Given** el directorio abierto, **When** la persona escribe "lopez" en la búsqueda, **Then** la
   lista se actualiza sin recargar la página y muestra a quienes tienen "López" en el nombre o
   "lopez" en el puesto o el correo.
4. **Given** empleados en varias sucursales y departamentos, **When** elige "Monterrey" y "Recursos
   Humanos", **Then** solo ve a quienes cumplen ambos filtros, y el contador indica cuántos son.
5. **Given** una búsqueda y filtros puestos, **When** pasa a la página 2, **Then** se conservan; y
   **When** pulsa "Limpiar filtros", **Then** vuelve a la primera página con todos los activos.
   **When** elige 24 en "Mostrar", **Then** ve hasta 24 tarjetas por página, desde la primera, con la
   misma búsqueda y los mismos filtros.
6. **Given** una búsqueda sin coincidencias, **When** termina de escribir, **Then** ve el mensaje "No
   se encontraron empleados con esos filtros." y ninguna tarjeta.
7. **Given** una cuenta sin rol RH ni TI (también la de un jefe directo), **When** abre el directorio,
   **Then** no ve "+ Nuevo Empleado", el menú ⋮, "Ver expediente" ni el filtro de estado.
8. **Given** un empleado dado de baja, **When** una cuenta sin rol RH ni TI lo busca por su nombre,
   **Then** no aparece, aunque manipule la dirección de la página.
9. **Given** una persona sin sesión, **When** abre la dirección del directorio, **Then** llega a la
   pantalla de acceso y, tras entrar, al directorio.
10. **Given** una cuenta de RH o de TI, **When** ve una tarjeta, **Then** "Ver expediente" aparece
    deshabilitado y no lleva a ninguna parte.
11. **Given** una instalación con los permisos iniciales de la 004, **When** se actualiza a esta
    versión, **Then** el rol `Empleado` ve a todos los empleados y ya no tiene `documents.view`; y
    **Given** otra donde TI ya había ajustado a mano esos permisos, **When** se actualiza, **Then** los
    ajustes siguen igual.
12. **Given** una base de desarrollo, **When** se ejecuta `seed_dev` dos veces, **Then** hay al menos
    tres páginas de 12 empleados activos y uno dado de baja, sin duplicados.

---

### User Story 2 - RH o TI registra a un empleado (Priority: P1)

RH o TI pulsa "+ Nuevo Empleado", llena el formulario en una ventana sobre el directorio y guarda. La
persona aparece en el directorio para todos. Registrarla no le crea una cuenta: eso lo hace TI en
`/admin`.

**Why this priority**: con esta historia RH empieza a trabajar con empleados sin pedírselo a TI; sin
ella, el directorio depende de la captura en la consola.

**Independent Test**: con la cuenta `rh`, registrar a una persona con todos sus datos, verla en el
directorio con la cuenta `empleado`, e intentar registrar a otra con el mismo número y el mismo
correo.

**Acceptance Scenarios**:

1. **Given** una cuenta de RH o de TI, **When** pulsa "+ Nuevo Empleado", **Then** se abre sobre el
   directorio la ventana "Nuevo Empleado" con los campos vacíos: número de empleado, nombre,
   apellidos, puesto, correo empresarial, teléfono empresarial, fecha de nacimiento, fecha de
   ingreso, departamento, sucursal y jefe directo.
2. **Given** la ventana con todos los datos válidos, **When** pulsa "Registrar Empleado", **Then** la
   ventana se cierra, aparece la confirmación "Empleado registrado." y la lista y el contador se
   actualizan sin recargar la página.
3. **Given** la ventana con el correo mal escrito y sin departamento, **When** guarda, **Then** la
   ventana sigue abierta, conserva lo escrito y muestra bajo cada campo su error, y no se registra
   nada.
4. **Given** existe un empleado con el número "E-0001" y el correo `ana.lopez@lopezcastro.com`,
   **When** RH registra a otro con ese número o ese correo (con otras mayúsculas o espacios), **Then**
   se rechaza con "Ya existe un empleado con ese número." o "Ese correo ya pertenece a otro
   empleado." bajo el campo.
5. **Given** la ventana con datos escritos, **When** la persona pulsa "Cancelar", la X o Escape,
   **Then** se cierra y no se guarda nada.
6. **Given** una cuenta sin rol RH ni TI, **When** intenta abrir el formulario o enviar un alta
   directamente, sin el botón, **Then** se le niega, no se crea nada y el intento de alta queda en la
   auditoría.
7. **Given** hoy es 24 de diciembre, **When** RH registra a Luis con fecha de ingreso del 5 de enero,
   **Then** se guarda y Luis aparece en el directorio desde ese momento.
8. **Given** la ventana de alta en un navegador en inglés, **When** RH captura la fecha de nacimiento,
   **Then** ve las listas día, mes y año, en ese orden y con los meses en español, y puede elegir o
   teclear "5", "mar" y "1990" para obtener 5 de Marzo de 1990.
9. **Given** la ventana de alta, **When** guarda con 31 de Febrero, **Then** ve un error bajo el campo,
   con lo elegido todavía a la vista, y nunca se guarda otra fecha en su lugar.
10. **Given** una persona que el día de su ingreso tendrá 17 años, **When** RH la registra, **Then** se
    rechaza con "La persona debe tener al menos 18 años en su fecha de ingreso." y no se guarda nada.
11. **Given** un alta correcta, **When** se consulta la auditoría, **Then** hay un registro con quién,
   cuándo, qué empleado y sus datos iniciales.

---

### User Story 3 - RH o TI corrige los datos de un empleado (Priority: P2)

RH o TI elige "Editar" en el menú ⋮ de una tarjeta. Se abre la misma ventana del alta con los datos
del empleado, cambia lo necesario (por ejemplo, su departamento o su jefe) y guarda.

**Why this priority**: mantiene al día el directorio y los datos de los que dependen los permisos,
pero necesita que ya haya empleados registrados.

**Independent Test**: con la cuenta `rh`, editar a una persona, cambiarle teléfono, departamento y
jefe, y comprobar la tarjeta y el registro de auditoría con los valores anteriores y nuevos.

**Acceptance Scenarios**:

1. **Given** una cuenta de RH o de TI, **When** elige "Editar" en la tarjeta de Ana, **Then** se abre
   la misma ventana del alta con los mismos campos en el mismo orden, los datos de Ana cargados, el
   título "Editar Empleado" y el botón "Guardar Cambios".
2. **Given** Ana en "Sistemas" con jefe Tomás, **When** RH la cambia a "Finanzas" con jefa Rosa y
   guarda, **Then** la tarjeta muestra "Finanzas" sin recargar la página, conservando la búsqueda, los
   filtros y la página en la que estaba, y la auditoría registra ambos cambios con su valor anterior y
   el nuevo.
3. **Given** Ana entra a la intranet con su correo, **When** RH le cambia el correo empresarial,
   **Then** entra con el nuevo y ya no con el anterior; el formulario lo avisa junto al campo.
4. **Given** Ana es jefa de Luis, **When** RH pone a Luis como jefe de Ana, o a Ana como su propia
   jefa, **Then** se rechaza con el error bajo el campo y no cambia nada.
5. **Given** la ventana de edición, **When** guarda sin cambiar nada, **Then** se cierra y no queda un
   registro de auditoría vacío.
6. **Given** una cuenta sin rol RH ni TI, **When** intenta abrir la edición de un empleado o enviarla
   directamente, **Then** se le niega, no cambia nada y el intento de cambio queda en la auditoría.

---

### User Story 4 - RH o TI da de baja a un empleado (Priority: P2)

RH o TI elige "Dar de baja" en el menú ⋮. Una ventana explica qué va a pasar y pide confirmar. Al
hacerlo, la persona desaparece del directorio general y su cuenta, si la tiene, deja de entrar en ese
momento. Sus datos no se borran.

**Why this priority**: cierra el acceso de quien deja la empresa en el momento en que RH lo registra,
sin depender de avisar a TI.

**Independent Test**: con la cuenta `rh`, dar de baja a una persona que tiene sesión abierta en otro
navegador, y comprobar que pierde el acceso en su siguiente clic, que ya no aparece para la cuenta
`empleado` y que la auditoría registra la baja y la desactivación de la cuenta.

**Acceptance Scenarios**:

1. **Given** Ana activa y con cuenta, **When** RH elige "Dar de baja", **Then** ve una ventana con el
   nombre de Ana y el aviso de que dejará de aparecer en el directorio y su cuenta se desactivará, con
   "Cancelar" y "Dar de baja"; nada cambia hasta confirmar.
2. **Given** esa ventana, **When** RH confirma, **Then** Ana queda dada de baja, su cuenta desactivada,
   aparece "Empleado dado de baja." y la lista y el contador se actualizan.
3. **Given** Ana tiene una sesión abierta, **When** se confirma su baja, **Then** en su siguiente
   acción llega a la pantalla de acceso, y no puede volver a entrar ni con su usuario ni con su
   correo.
4. **Given** Luis activo y sin cuenta, **When** RH lo da de baja, **Then** la ventana no menciona
   ninguna cuenta y solo cambia su estado.
5. **Given** Ana es jefa directa de tres personas activas, **When** RH elige "Dar de baja", **Then** la
   ventana avisa "3 personas tienen a este empleado como jefe directo." (o "1 persona tiene…"); si
   confirma, esas personas conservan el vínculo hasta que RH o TI les asigne otro jefe.
6. **Given** la propia tarjeta de quien actúa, **When** elige "Dar de baja", **Then** la ventana dice
   "No puedes darte de baja a ti mismo." y solo permite cerrar.
7. **Given** una persona cuya cuenta tiene el rol TI, **When** RH elige "Dar de baja", **Then** la
   ventana dice "Solo una persona de TI puede dar de baja a otra persona de TI." y solo permite
   cerrar; **When** lo hace otra persona de TI, **Then** la baja procede.
8. **Given** los casos 6 y 7, **When** la petición de baja se envía directamente, sin la ventana,
   **Then** se rechaza y no cambia ni el empleado ni la cuenta.

---

### User Story 5 - RH o TI consulta, corrige y reactiva a un empleado dado de baja (Priority: P3)

RH o TI cambia el filtro de estado a "Dados de baja" para consultar a quienes ya no están y corregir
sus datos. Si alguien regresa o la baja fue un error, lo reactiva. La cuenta no se reactiva sola: la
activa TI en `/admin`.

**Why this priority**: corrige errores y cubre reingresos, pero ocurre con poca frecuencia.

**Independent Test**: con la cuenta `rh`, filtrar "Dados de baja", reactivar a una persona, comprobar
que vuelve al directorio para todos, y que su cuenta sigue sin entrar hasta que TI la activa.

**Acceptance Scenarios**:

1. **Given** una cuenta de RH o de TI, **When** elige "Dados de baja" en el filtro de estado, **Then**
   ve solo a los dados de baja, con el título "Colaboradores Dados de Baja", y puede buscarlos y
   filtrarlos igual que a los activos.
2. **Given** Ana dada de baja, **When** RH abre su menú ⋮, **Then** las opciones son "Editar" y
   "Reactivar"; **When** le corrige el teléfono y guarda, **Then** el cambio queda en la auditoría y Ana
   sigue dada de baja.
3. **Given** Ana dada de baja y con cuenta, **When** RH la reactiva y confirma, **Then** vuelve al
   directorio de todos con los datos que tenía, y la ventana avisó que su cuenta sigue desactivada
   hasta que TI la active.
4. **Given** Ana reactivada, **When** intenta entrar antes de que TI active su cuenta, **Then** no
   entra; **When** TI la activa en `/admin`, **Then** entra con su contraseña de siempre, y una sesión
   que dejó abierta antes de la baja ya no sirve.
5. **Given** Ana sigue dada de baja, **When** TI intenta activar su cuenta en `/admin`, **Then** se
   rechaza con el mensaje "El empleado de esta cuenta está dado de baja; reactívalo primero en el
   directorio."

---

### Edge Cases

- **Empleado sin departamento o sin sucursal** (posible si TI lo capturó en la consola): su tarjeta
  dice "Sin departamento" o "Sin sucursal", aparece con "Todos los departamentos" y "Todas las
  sucursales", y al editarlo en la intranet hay que elegirlos.
- **Búsqueda con mayúsculas, acentos o espacios de más**: "LOPEZ", "lópez" y " López " dan el mismo
  resultado. "Ana López" encuentra a quien tiene "Ana" en el nombre y "López" en los apellidos.
- **Página que no existe** (se dieron de baja personas o se escribió a mano en la dirección): se
  muestra la última página con resultados, no un error.
- **Valor inválido en la dirección** (una sucursal que no existe, o 500 tarjetas por página): se ignora;
  el tamaño de página vuelve a 12.
- **Sucursal inactiva**: sigue en el filtro, porque puede tener empleados; no se ofrece en el alta. Al
  editar a alguien que ya la tiene, la conserva.
- **Jefe directo dado de baja**: el vínculo se conserva; al editar, ese jefe aparece como actual,
  marcado como dado de baja, y no se ofrece a los demás.
- **Cumpleaños**: la edad cambia el mismo día del cumpleaños. Quien nació un 29 de febrero cumple el 1
  de marzo en los años no bisiestos.
- **Fecha incompleta** (solo día y año): se rechaza con un error bajo el campo; no se completa sola.
- **Cumple 18 años el mismo día de su ingreso**: se acepta.
- **Empleado ya guardado con una fecha fuera de los límites**: al editarlo se ve su fecha real, no un
  campo vacío, y hay que corregirla para guardar.
- **Doble envío** (doble clic en "Registrar Empleado" o en "Dar de baja"): no crea dos empleados ni dos
  registros de auditoría; si la persona ya estaba dada de baja, se informa.
- **Dos personas editan al mismo empleado a la vez**: queda lo que guardó la última, y la auditoría
  conserva los dos cambios con sus valores.
- **Dos personas de TI se dan de baja mutuamente al mismo tiempo**: solo procede una; siempre queda al
  menos una persona de TI activa.
- **La persona pierde su permiso con la ventana abierta**: al guardar se le niega y no cambia nada.
- **La sesión vence con la ventana abierta**: se la lleva a la pantalla de acceso completa; nunca se ve
  el acceso dentro de la ventana o de la lista.
- **No se puede escribir la auditoría**: el alta, la edición, la baja o la reactivación no se guarda.
- **Cuenta que ya estaba desactivada**: la baja solo cambia al empleado; no hay registro de cambio de
  cuenta.

## Requirements *(mandatory)*

### Functional Requirements

**Directorio**

- **FR-001**: El menú lateral DEBE mostrar "Empleados/Usuarios" a quien tenga `employees.view`. Lleva
  al directorio y aparece como activo cuando se está en él.
- **FR-002**: El directorio DEBE mostrar los empleados que el permiso `employees.view` de la persona
  alcance; con los roles iniciales, todos ven a todos los activos.
- **FR-003**: Cada tarjeta DEBE mostrar nombre y apellidos, puesto, fecha de nacimiento con la edad
  cumplida ("05 marzo 1990 (36 años)"), correo empresarial (como enlace para escribirle), teléfono
  empresarial, departamento, sucursal y número de empleado, con la silueta del boceto en lugar de
  foto. NO DEBE mostrar la fecha de ingreso, el jefe directo ni el estado de la cuenta.
- **FR-004**: La lista DEBE ir ordenada por nombre y después por apellidos, en páginas con controles
  para ir a la anterior, a la siguiente y a una página concreta. La persona DEBE poder elegir cuántas
  tarjetas ve por página: 6, 12 (valor inicial), 24 o 48; al cambiarlo se vuelve a la primera página.
- **FR-005**: La persona DEBE poder buscar por nombre y apellidos, puesto o correo, por cualquier parte
  del texto, sin distinguir mayúsculas ni acentos.
- **FR-006**: La persona DEBE poder filtrar por sucursal y por departamento. La búsqueda y los filtros
  se combinan (se cumplen todos), y al cambiarlos se vuelve a la primera página.
- **FR-007**: La búsqueda, los filtros, el tamaño de página y el cambio de página DEBEN actualizar la
  lista y los contadores sin recargar la pantalla, y DEBEN conservarse al cambiar de página, al
  recargar y al volver atrás en el navegador. "Limpiar filtros" quita la búsqueda y los filtros, no el
  tamaño de página. *Inferido:* al entrar de nuevo desde el menú, todo vuelve a su valor inicial.
  Al cambiar de página, la vista DEBE volver al inicio de la lista (decidido el 2026-12-25).
- **FR-008**: La pantalla DEBE indicar el total de empleados activos y cuántos se muestran de los que
  cumplen los filtros ("Mostrando 12 de 142"). Sin resultados, DEBE mostrar "No se encontraron
  empleados con esos filtros."
- **FR-009**: Quien no tenga `employees.manage` DEBE ver solo empleados activos, sin filtro de estado,
  aunque manipule la dirección.

**Alta y edición**

- **FR-010**: Solo quien tenga `employees.manage` (RH y TI) DEBE ver y poder usar "+ Nuevo Empleado",
  "Editar", "Dar de baja", "Reactivar" y el filtro de estado. A los demás no se les muestran, y si
  envían la petición directamente DEBE negarse sin cambiar nada.
- **FR-011**: El alta y la edición DEBEN usar la misma ventana, con los mismos campos y en el mismo
  orden. Solo cambian el título ("Nuevo Empleado" o "Editar Empleado"), la descripción, el botón
  ("Registrar Empleado" o "Guardar Cambios") y que en la edición los datos ya están cargados.
- **FR-012**: El formulario DEBE pedir número de empleado, nombre, apellidos, puesto, correo
  empresarial, teléfono empresarial, fecha de nacimiento, fecha de ingreso, departamento y sucursal,
  todos obligatorios, y jefe directo, opcional. Los obligatorios se marcan con asterisco.
- **FR-013**: DEBEN aplicarse las reglas de la 003: número y correo únicos (el correo, sin distinguir
  mayúsculas ni espacios de los extremos), sucursal activa, nadie es su propio jefe y los jefes no
  forman ciclos. Solo se ofrecen como jefe directo empleados activos y el jefe actual, si lo hay.
- **FR-014**: La fecha de nacimiento NO DEBE ser de hace más de 100 años. En su fecha de ingreso, la
  persona DEBE tener al menos 18 años cumplidos. La fecha de ingreso puede ser futura, hasta un año,
  para registrar a alguien antes de su primer día; aparece en el directorio desde que se registra. Los
  límites valen también en la consola.
- **FR-036**: Las fechas DEBEN capturarse con tres listas, en este orden: día, mes con su nombre en
  español y año, sin importar el idioma del navegador ni el equipo. DEBEN poder elegirse o teclearse, y
  la lista de años solo ofrece los posibles. Una fecha imposible o incompleta se rechaza; el sistema NO
  DEBE corregirla por su cuenta. La consola conserva su campo de fecha actual.
- **FR-015**: El teléfono NO DEBE tener más validación que ser obligatorio: RH captura el número
  empresarial asignado (decisión 30).
- **FR-016**: Con errores, la ventana DEBE seguir abierta, conservar lo escrito y mostrar cada mensaje
  bajo su campo; no se guarda nada. Al guardar bien, se cierra, aparece una confirmación y la lista se
  actualiza conservando la búsqueda, los filtros y la página.
- **FR-017**: El formulario DEBE indicar que el correo empresarial es con el que la persona entra a la
  intranet. NO DEBE crear, vincular ni mostrar cuentas: eso sigue siendo de TI en `/admin`.

**Baja y reactivación**

- **FR-018**: La baja DEBE pedir confirmación en una ventana con el nombre del empleado y sus
  consecuencias: sale del directorio general; si tiene cuenta activa, se desactiva; y, si es jefe
  directo de personas activas, cuántas son.
- **FR-019**: La baja DEBE marcar al empleado como dado de baja y desactivar su cuenta en la misma
  operación: ocurren ambas cosas o ninguna. La persona pierde el acceso de inmediato, también con una
  sesión abierta.
- **FR-037**: Desactivar una cuenta DEBE cerrar sus sesiones abiertas, tanto en la baja como cuando la
  desactiva TI en `/admin`: si la cuenta se activa después, hay que volver a entrar con la contraseña.
- **FR-020**: Nadie DEBE poder darse de baja a sí mismo. A un empleado cuya cuenta tenga el rol TI solo
  DEBE poder darlo de baja otra persona con el rol TI. Así siempre queda al menos una persona de TI
  activa.
- **FR-021**: La baja NO DEBE borrar datos: se conservan los del empleado, su vínculo con la cuenta,
  los roles de la cuenta, sus subordinados y su historial. El número y el correo siguen ocupados.
- **FR-022**: Los subordinados de quien se da de baja DEBEN conservar el vínculo hasta que RH o TI les
  asigne otro jefe desde su edición. La baja NO DEBE pedir motivo ni fecha de salida.
- **FR-023**: Quien tenga `employees.manage` DEBE poder ver a los dados de baja con un filtro de estado
  ("Activos", valor inicial, o "Dados de baja"), editar sus datos y reactivarlos con confirmación.
  Editar a un dado de baja NO DEBE reactivarlo.
- **FR-024**: Reactivar DEBE devolver al empleado al directorio con los datos que tenía y NO DEBE
  activar su cuenta: la ventana lo avisa, y TI la activa en `/admin`.
- **FR-025**: Mientras el empleado esté dado de baja, TI NO DEBE poder activar su cuenta ni
  elegirlo como empleado de otra cuenta en `/admin`. Así una baja no se deshace por accidente.

**Ver expediente**

- **FR-026**: "Ver expediente" DEBE mostrarse solo a quien tenga `documents.view` (con los roles
  iniciales, RH y TI) y DEBE estar deshabilitado, con la indicación "Disponible próximamente", hasta la
  spec 007. Desde la 007 está activo y abre el expediente
  ([007 FR-001 y FR-008](../007-expedientes/spec.md)).

**Permisos y auditoría**

- **FR-027**: Toda consulta y toda escritura de esta spec DEBE decidirse con el sistema de permisos de
  la 004, no con lo que se muestre en pantalla. Cambiar los permisos de un rol en `/admin` DEBE
  reflejarse aquí sin tocar la pantalla.
- **FR-028**: El rol `Empleado` DEBE pasar de `employees.view` *propio* a *todos*.
- **FR-029**: El rol `Empleado` DEBE dejar de tener `documents.view`: nadie ve su propio expediente; se
  pide a RH.
- **FR-030**: Al aplicar FR-028 y FR-029 sobre una instalación existente, DEBE cambiarse solo el valor
  inicial de la 004. Si TI ya ajustó a mano esos permisos, su ajuste se respeta. No DEBE cambiar ningún
  otro rol ni permiso.
- **FR-031**: `docs/PERMISOS.md` DEBE quedar al día: la matriz de roles (§7), las dos reglas de FR-020
  (§6.1), las acciones de auditoría (§10) y las filas de prueba afectadas (§12: la 23 deja de ser DENY
  con el rol inicial; la 21 se revisa).
- **FR-032**: Cada alta, edición, baja y reactivación DEBE dejar exactamente un registro de auditoría
  del empleado con quién, cuándo y los valores (en los cambios, anterior y nuevo). Si la baja desactiva
  una cuenta, DEBE quedar además el registro del cambio de estado de esa cuenta. El cambio y sus
  registros se guardan juntos o ninguno; guardar sin cambios no registra nada.
- **FR-033**: Cada escritura negada por falta de permiso DEBE quedar en la auditoría, como define la
  004. Las consultas negadas no se registran.

**Consola y datos de prueba**

- **FR-034**: TI DEBE conservar la administración de empleados en `/admin` (alta, edición y consulta).
  El estado del empleado sigue ahí en solo lectura: las bajas y reactivaciones se hacen en el
  directorio.
- **FR-035**: `seed_dev` DEBE agregar empleados de prueba sin cuenta, suficientes para llenar al menos
  tres páginas de 12 en el directorio, y al menos uno dado de baja, sin duplicar al repetirse.

### Key Entities

- **Empleado (ya existe, 003)**: registro de una persona de la empresa. Esta spec no le agrega datos;
  empieza a usar su estado: **activo** (en el directorio de todos) o **dado de baja** (solo lo ven RH y
  TI). Puede tener una cuenta, un jefe directo y subordinados.
- **Cuenta (ya existe, 002 a 004)**: acceso a la intranet. La baja de su empleado la desactiva;
  reactivar al empleado no la activa.
- **Rol `Empleado` (ya existe, 004; cambia)**: lo recibe toda cuenta al crearse. Pasa a ver a todos los
  empleados y deja de ver expedientes.
- **Registro de auditoría (ya existe, 002)**: evento inmutable con quién, qué, sobre quién, resultado y
  valores.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Una persona encuentra el teléfono de un compañero de otra sucursal en menos de 15 segundos
  desde que abre el directorio.
- **SC-002**: El 100 % de las cuentas con los roles iniciales ve a todos los empleados activos; ninguna
  sin rol RH ni TI ve a uno dado de baja ni una opción de alta, edición, baja, reactivación o
  expediente.
- **SC-003**: El 100 % de los intentos de alta, edición, baja o reactivación sin permiso, también los
  enviados sin usar la pantalla, se niegan, no cambian ningún dato y quedan en la auditoría.
- **SC-004**: RH registra a un empleado con todos sus datos en menos de 2 minutos, y el 100 % de los
  envíos con errores conserva lo escrito.
- **SC-005**: El 100 % de las personas dadas de baja pierde el acceso en su siguiente acción, y ninguna
  lo recupera sin que TI active su cuenta.
- **SC-006**: El 100 % de las altas, ediciones, bajas y reactivaciones deja exactamente un registro de
  auditoría del empleado, más uno de la cuenta cuando su estado cambió.
- **SC-007**: Con 2,000 empleados, abrir el directorio, buscar, filtrar o cambiar de página muestra
  resultados en menos de 1 segundo, también con 48 tarjetas por página.
- **SC-008**: Después de cualquier secuencia de bajas queda al menos una persona de TI activa que puede
  entrar a la consola.
- **SC-009**: Tras actualizar una instalación existente, solo cambian los dos permisos iniciales del rol
  `Empleado`; el 100 % de los ajustes hechos a mano por TI sigue igual.

## Interfaz *(obligatoria: si la spec no tiene pantallas, escribir solo "Sin interfaz")*

**Referencia visual**: bocetos, con las notas de su sección en `design/mockups/README.md`, que mandan
sobre el boceto:
- Directorio: `design/mockups/005-empleados/empleados.html` (vista previa `empleados.png`).
- Ventana de alta y edición: `design/mockups/005-empleados/empleados-modal.html` (vista previa
  `empleados-modal.png`).
- Ventanas de baja y reactivación: sin boceto. Usan el patrón de la ventana de alta (encabezado con
  ícono, título y X; botones al pie), con `design/tokens.md`.

**Mapa de elementos**: en las secciones `005-empleados / empleados` y `005-empleados /
empleados-modal` de `design/mockups/README.md`.

**Criterios visuales** (a 1920×1080, con tolerancia de ±2 px en las medidas del mapa):
1. De arriba abajo: barra "Directorio de Empleados" con el contador "N empleados", franja de filtros,
   línea "Colaboradores Activos" con "Mostrando X de Y" y "Ordenar por: Nombre (A-Z)", rejilla de
   tarjetas y paginación, con "Mostrar: 12" a la izquierda. No aparece "Cuentas de Usuarios de Sistema".
2. Rejilla de 4 tarjetas por fila; con menos ancho pasa a 3, 2 y 1 sin desplazamiento horizontal.
3. Tarjeta: silueta circular, nombre, puesto en etiqueta redondeada, y cinco líneas con ícono en este
   orden: nacimiento y edad, correo, teléfono, departamento y sucursal. Al pie, el número de empleado
   ("ID: E-0001"). Los textos largos se recortan sin deformar la tarjeta.
4. Con `empleado` y con `jefe`: sin "+ Nuevo Empleado", sin ⋮, sin "Ver expediente" y sin filtro de
   estado, y sin huecos donde irían.
5. Con `rh` y con `ti`: "+ Nuevo Empleado" a la derecha de los filtros en `--color-primary`, ⋮ en la
   esquina superior derecha de cada tarjeta, "Ver expediente" atenuado al pie y el filtro de estado en
   la misma franja que los demás.
6. Ventana de alta: centrada sobre el directorio oscurecido, con ícono, título "Nuevo Empleado",
   descripción y X; campos en dos columnas, en el orden anotado en `design/mockups/README.md` y con
   jefe directo a todo el ancho, con ícono y asterisco en los obligatorios, sin bloque de foto; cada fecha
   es una fila de tres listas (día, mes, año) que ocupa el ancho de una columna;
   "Cancelar" y "Registrar Empleado" al pie, a la derecha. Si no cabe en la pantalla, se desplaza su
   contenido y los botones siguen a la vista.
7. Ventana de edición: idéntica a la de alta en medidas y campos; solo cambian los textos y los datos
   cargados.
8. Errores: borde y mensaje en `--color-danger` con ícono bajo el campo, sin mover la otra columna.
9. Baja: el botón que confirma va en `--color-danger`; "Cancelar", en el estilo secundario. Los dados de
   baja se distinguen con la etiqueta "Dado de baja", no solo por el color.
10. Lista vacía: mensaje centrado en el lugar de la rejilla, sin paginación. En el menú lateral,
    "Empleados/Usuarios" aparece como activo y "Home" como normal, según el mapa del layout base.

## Permisos *(obligatoria si la spec muestra o modifica datos)*

- **Permisos que usa**: `employees.view` (directorio), `employees.manage` (alta, edición, baja,
  reactivación y ver a los dados de baja) y `documents.view` (mostrar "Ver expediente").
- **Permisos o recursos nuevos**: ninguno. La baja y la reactivación entran en `employees.manage`.
- **Cambios en los roles iniciales** (FR-028 a FR-030):

  | Rol | `employees.view` | `employees.manage` | `documents.view` |
  |---|---|---|---|
  | `Empleado` | propio → **todos** | — | propio → **se retira** |
  | `Jefe` | departamento (sin cambio) | — | — |
  | `RH` | todos (sin cambio) | todos (sin cambio) | todos (sin cambio) |
  | `TI` | todos (sin cambio) | todos (sin cambio) | todos (sin cambio) |

- **Reglas de dominio nuevas** (`docs/PERMISOS.md` §6.1): nadie se da de baja a sí mismo; a una persona
  con el rol TI solo la da de baja otra persona con el rol TI. Como la B2, protegen una operación
  concreta: no impiden editar los datos propios ni los de una persona de TI.
- La regla C4 (el jefe directo ve a sus subordinados) y el alcance del rol `Jefe` se conservan. Dejan de
  notarse en esta pantalla porque toda cuenta tiene además el rol `Empleado`.
- **Excepción acotada a la 004**: hasta ahora solo TI cambiaba el estado de una cuenta. Con la baja, RH
  puede **desactivar** la cuenta del empleado que da de baja, y nada más: no activa cuentas, no cambia
  roles y no desactiva cuentas por otra vía.
- **Revisión**: por el art. IV de la constitución, los cambios de permisos llevan revisión
  independiente.

## Assumptions

- La spec 004 está integrada en `main`: roles, permisos, auditoría de negaciones y menú con permisos.
- **Riesgo alto**: cambia permisos de una instalación existente, abre los datos del directorio a toda la
  empresa y permite a RH cortar accesos. `plan.md` la trata así, con verificación independiente.
- Las "cuentas de RH" y "de TI" son las que tienen esos roles; no hay rol nuevo ("administradores" es el
  rol TI, decisión 30).
- Departamento y sucursal son obligatorios en el formulario de la intranet, como en el boceto, y siguen
  siendo opcionales en la consola, como en la 003.
- No se conoce ningún empleado que haya entrado a la empresa antes de los 18 años (confirmado por el
  usuario, 2026-12-24). Si aparece uno, se revisa el límite de FR-014.
- El orden es siempre por nombre: "Ordenar por: Nombre (A-Z)" es un texto, no un control. La diferencia
  está anotada en `design/mockups/README.md`.
- Retención de datos de bajas (P11): en esta spec no se borra nada, como en la 003. Los plazos se deciden
  en la 007, junto con los documentos.
- Fuera de alcance: cuentas de usuario en la intranet (006), expediente, foto y datos personales (007),
  importación o exportación del directorio, cambios masivos y un calendario visual. Si una spec futura
  lo necesita (p. ej., vacaciones, con rangos de días), se evalúa ahí.
