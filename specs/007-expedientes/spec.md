# Feature Specification: Expedientes

**Feature Branch**: `007-expedientes`

**Created**: 2026-12-31

**Status**: Aprobada (2026-12-31)

**Input**: User description: "para el 007 se tendra la pantalla ubicada en […] asi como para unas modificaciones de nuevo empleado […]" y "continuemos con la spec 007". Los bocetos están en `design/mockups/007-expedientes/`; las respuestas del usuario, en "Clarifications".

> **Nota sobre el nivel técnico.** Como las anteriores, esta spec nombra algunas piezas de
> `docs/PERMISOS.md` (`documents.view`, `documents.manage`, alcances) porque son el contrato que protege
> estas pantallas. Las rutas y la implementación van en `plan.md`.

> **Cambia la 005.** El alta y la edición de empleados pasan de una ventana a tres pasos (FR-011 y FR-012
> de la 005), "Ver expediente" deja de estar deshabilitado (FR-026 de la 005) y la foto sustituye a la
> silueta. Los campos, las reglas y los mensajes de la 005 se conservan.

## Clarifications

### Session 2026-12-31

- Q: ¿Qué contiene el expediente? → A: Dos listas independientes, "Personales" y "Responsivas", cada una con su propio catálogo, que crece sin cambiar el sistema.
- Q: ¿NSS, CURP, RFC y domicilio se guardan como datos? → A: No, solo van dentro de los documentos.
- Q: ¿Qué archivos se aceptan? → A: PDF, JPG y PNG de hasta 10 MB; la foto, JPG o PNG de hasta 2 MB.
- Q: ¿Cómo se ve un documento? → A: El PDF, con el visor del navegador; el zoom del boceto solo se usa con imágenes.
- Q: ¿Qué pasa al reemplazar o eliminar? → A: Se guarda una sola versión anterior; la más vieja se borra. Un documento eliminado vuelve a "Pendiente de subir".
- Q: ¿La versión anterior se consulta en pantalla? → A: No en la 007; recuperarla es una petición a TI.
- Q: ¿Quién ve los expedientes? → A: RH y TI, también el suyo. Los demás no ven ninguno, tampoco el propio.
- Q: ¿Cómo queda el alta? → A: En tres pasos: datos, documentación requerida y equipos. Se guarda todo al final; "Cancelar" descarta todo.
- Q: Al editar, ¿desde qué paso se guarda? → A: Solo en el tercero, igual que en el alta.
- Q: ¿De qué tamaño son los pasos? → A: Los tres, del tamaño del primero.
- Q: ¿Qué pasa al desmarcar un documento que ya tenía archivo? → A: Deja de verse en el expediente, pero se conserva; al marcarlo otra vez, reaparece con su archivo. Igual con las responsivas.
- Q: ¿"Foto personal" y "Foto de perfil" son lo mismo? → A: Sí, es una sola foto. Sustituye a la silueta en el directorio y en la barra lateral.
- Q: ¿Qué responsivas hay? → A: Una por tipo de equipo: "FO-RSC-18 - celulares", "FO-RSC-18 - laptop" y "FO-RSC-18 - monitor". El nombre del formato es el mismo, pero su contenido cambia un poco según el equipo: cada tipo tiene su plantilla.
- Q: ¿Cómo se llenan? → A: La plantilla es un PDF con campos. El sistema llena los datos que ya tiene (nombre, fecha…) y deja en blanco lo demás; se imprime, se firma con tinta, se escanea y se sube. Marca, modelo y serie se llenarán solos con la spec del inventario.
- Q: ¿Cuándo deja de estar pendiente una responsiva? → A: Al subir la copia firmada.
- Q: ¿Dónde se ve quién tiene documentos pendientes? → A: Con un filtro en el directorio; no hay una pantalla nueva.
- Q: ¿Qué documentos reciben los empleados ya registrados? → A: Los que vienen marcados de inicio, al ponerse en marcha la 007.
- Q: Si TI agrega después un documento al catálogo, ¿se pide a quienes ya están registrados? → A: No por sí solo. TI decide cada vez, con una acción en la consola para solicitarlo a todos los activos.
- Q: ¿Qué pasa con el expediente de una baja? → A: Se conserva sin plazo, visible para RH y TI, y no cuenta como pendiente.
- Q: ¿Quién administra los catálogos? → A: TI, en `/admin`.
- Q: ¿Qué queda en la auditoría? → A: Cambios y descargas; no cada vez que se abre o se ve un documento.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - RH consulta el expediente (Priority: P1)

RH pulsa "Ver expediente" en la tarjeta de un empleado. Ve a la izquierda la lista de documentos que se le
solicitaron, con los que faltan señalados, y a la derecha el documento que elija. Lo descarga si lo
necesita y con "Salir" vuelve al directorio, donde lo dejó.

**Why this priority**: es la pantalla de la que dependen las demás historias y la razón de la spec: tener
los documentos de cada persona en un solo lugar, sin que los vea quien no debe.

**Independent Test**: con documentos de prueba, abrir con `rh` el expediente de un empleado, ver un PDF y
una imagen, descargar uno y salir; con `jefe` y `empleado`, comprobar que no hay botón y que la dirección
del expediente y la de un archivo se niegan.

**Acceptance Scenarios**:

1. **Given** la cuenta `rh` en la página 2 del directorio con un filtro, **When** pulsa "Ver expediente" de
   Ana López, número 1024, **Then** ve "Expediente del Empleado", "Ana López • ID: 1024", la pestaña
   "Personales" activa con sus documentos solicitados y el visor con "Seleccione un documento de la
   lista."; **When** pulsa "Salir", **Then** vuelve a la página 2 con el mismo filtro.
2. **Given** un documento con archivo PDF, **When** lo elige, **Then** el renglón queda resaltado, el visor
   muestra su nombre, "PDF • 05/01/2027" y el documento, y "Descargar", "Eliminar" y "Subir nuevo" quedan
   disponibles.
3. **Given** un documento con una imagen, **When** lo elige, **Then** la ve completa en el visor y puede
   acercarla y alejarla sin que cambie de tamaño el resto de la pantalla.
4. **Given** un documento abierto, **When** cambia a "Responsivas", busca o filtra, **Then** el visor lo
   conserva hasta que elija otro.
5. **Given** la lista, **When** escribe "acta" o elige "Pendiente de subir", **Then** solo ve los que
   coinciden, sin recargar la página; "Limpiar filtros" vuelve a mostrarlos todos.
6. **Given** un documento sin archivo, **When** lo elige, **Then** el visor dice que está pendiente y solo
   "Subir nuevo" está disponible.
7. **Given** un documento abierto, **When** pulsa "Descargar", **Then** recibe el archivo con el nombre del
   documento y el número de empleado, y la descarga queda en la auditoría.
8. **Given** las cuentas `jefe` y `empleado`, **When** ven el directorio, **Then** no aparece "Ver
   expediente" en ninguna tarjeta, tampoco en la suya; **When** escriben la dirección de un expediente o
   de un archivo, **Then** se les niega.
9. **Given** la cuenta `rh`, **When** abre su propio expediente, **Then** lo ve como cualquier otro.

---

### User Story 2 - RH sube, reemplaza y elimina documentos (Priority: P1)

Con el expediente abierto, RH sube el archivo de un documento pendiente. Si más adelante llega uno más
reciente, lo reemplaza; si se subió por error, lo elimina. El sistema guarda la versión anterior.

**Why this priority**: sin archivos, el expediente está vacío. Junto con la historia 1 forma el producto
mínimo.

**Independent Test**: con `rh`, subir un PDF a un pendiente, reemplazarlo dos veces y eliminarlo;
comprobar que solo queda una versión anterior y que el documento vuelve a estar pendiente.

**Acceptance Scenarios**:

1. **Given** "Copia INE" pendiente, **When** RH pulsa "Subir nuevo", elige un PDF y confirma, **Then** el
   visor lo muestra, el renglón cambia la etiqueta "Pendiente de subir" por "PDF" y la fecha de hoy, y
   aparece una confirmación.
2. **Given** "Copia INE" con el archivo A, **When** sube el B, **Then** se ve el B y el A queda como versión
   anterior; **When** sube el C, **Then** se ve el C, el B es la versión anterior y el A se borra.
3. **Given** "Copia INE" con archivo, **When** pulsa "Eliminar", **Then** una ventana pide confirmar y
   explica las consecuencias; **When** confirma, **Then** el documento vuelve a "Pendiente de subir" y su
   archivo queda como versión anterior.
4. **Given** un archivo de más de 10 MB, de otro formato, vacío o que no es lo que dice su extensión,
   **When** intenta subirlo, **Then** la ventana sigue abierta con el motivo y no cambia nada.
5. **Given** otra persona reemplazó el documento mientras la ventana estaba abierta, **When** RH confirma,
   **Then** no se guarda nada y se le avisa para que lo revise.
6. **Given** la cuenta `empleado`, **When** envía una subida o una eliminación sin usar la pantalla,
   **Then** se niega, no cambia nada y queda en la auditoría.

---

### User Story 3 - RH registra a un empleado en tres pasos (Priority: P2)

RH pulsa "+ Nuevo Empleado", captura los datos como hasta ahora, pulsa "Siguiente", revisa qué documentos se
le pedirán y elige qué equipos recibirá. Al registrarlo, su expediente ya tiene la lista de lo que falta.
En la edición recorre los mismos pasos.

**Why this priority**: define qué se pide a cada persona. Va después de las dos primeras porque los
empleados ya registrados reciben su lista al ponerse en marcha la 007.

**Independent Test**: con `rh`, registrar a un empleado con dos documentos desmarcados y una laptop, y
comprobar su expediente; después, desmarcar y volver a marcar un documento con archivo.

**Acceptance Scenarios**:

1. **Given** el paso 1 con errores, **When** pulsa "Siguiente", **Then** no avanza y ve cada mensaje bajo su
   campo; sin errores, pasa a "Documentación requerida".
2. **Given** el paso 2 de un alta, **When** lo abre, **Then** ve los 27 documentos del catálogo en dos
   columnas, 23 marcados y 4 sin marcar, y "23 de 27 seleccionados"; al desmarcar uno, dice "22 de 27
   seleccionados".
3. **Given** el paso 3 de un alta, **When** lo abre, **Then** ve "Equipos a asignar" con los tipos de equipo
   sin marcar y el botón "Registrar Empleado".
4. **Given** el paso 2 o 3, **When** pulsa "Anterior" y después "Siguiente", **Then** todo lo capturado
   sigue ahí.
5. **Given** los tres pasos completos con una laptop marcada, **When** pulsa "Registrar Empleado", **Then**
   el empleado aparece en el directorio y su expediente muestra, pendientes, los documentos marcados y
   "FO-RSC-18 - laptop".
6. **Given** cualquier paso de un alta, **When** pulsa "Cancelar" o la X, **Then** no se guarda nada: ni el
   empleado, ni su foto, ni sus listas.
7. **Given** Ana con "Copia CURP" subida, **When** RH la edita, desmarca "Copia CURP", llega al tercer paso
   y pulsa "Guardar Cambios", **Then** el documento desaparece de su expediente; **When** la vuelve a
   marcar, **Then** reaparece con el mismo archivo.
8. **Given** el número de empleado lo tomó otra alta mientras se recorrían los pasos, **When** pulsa
   "Registrar Empleado", **Then** no se guarda nada y vuelve al paso 1 con el error bajo su campo.

---

### User Story 4 - RH encuentra a quién le faltan documentos (Priority: P2)

RH elige "Con pendientes" en el filtro "Documentación" del directorio y ve solo a las personas activas a las
que les falta algo. Abre el expediente de una, sube lo que falta y, al salir, esa persona ya no está en la
lista si no le queda nada pendiente.

**Why this priority**: convierte los pendientes en trabajo que se puede terminar. Depende de las historias
anteriores.

**Independent Test**: con dos empleados activos, uno completo y otro con un pendiente, aplicar el filtro,
subir lo que falta y comprobar que la lista queda vacía.

**Acceptance Scenarios**:

1. **Given** la cuenta `rh`, **When** elige "Con pendientes", **Then** ve solo a los empleados activos con
   al menos un documento o una responsiva solicitados sin archivo, y el contador indica cuántos son.
2. **Given** "Con pendientes" y la sucursal "Monterrey", **When** aplica los dos, **Then** solo ve a quienes
   cumplen ambos; al pasar de página se conservan y "Limpiar filtros" los quita.
3. **Given** una persona en la lista con un solo pendiente, **When** RH lo sube y pulsa "Salir", **Then**
   vuelve a la lista filtrada y esa persona ya no aparece.
4. **Given** un empleado dado de baja con pendientes, **When** se usa el filtro, **Then** no aparece.
5. **Given** las cuentas `jefe` y `empleado`, **When** ven el directorio, **Then** no tienen el filtro; si
   lo escriben en la dirección, se ignora.

---

### User Story 5 - RH genera y guarda responsivas (Priority: P2)

Por cada equipo asignado, el expediente tiene una responsiva. RH sube una vez la plantilla de cada tipo de
equipo. Después, por cada empleado, genera el PDF con sus datos ya escritos, lo imprime, completa lo que
falta, lo firma la persona y sube la copia escaneada.

**Why this priority**: evita volver a escribir los datos de cada persona en cada formato. La lista de
responsivas y la subida de la copia firmada ya funcionan con las historias 1 a 3.

**Independent Test**: con una plantilla de prueba, subirla en "FO-RSC-18 - laptop", generar la responsiva
de dos empleados y comprobar que cada una lleva sus datos y que los campos del equipo están en blanco.

**Acceptance Scenarios**:

1. **Given** "FO-RSC-18 - laptop" sin plantilla, **When** RH la elige, **Then** "Generar responsiva" está
   deshabilitado e indica que falta la plantilla, y "Subir plantilla" está disponible.
2. **Given** la ventana de "Subir plantilla", **When** la abre, **Then** lee que se usará para todos los
   empleados con ese equipo; **When** sube un PDF con campos reconocidos, **Then** queda guardada para
   todos.
3. **Given** una plantilla con los campos de nombre, número, puesto, fecha, marca y serie, **When** genera la
   responsiva de Ana López, **Then** recibe un PDF con su nombre, su número, su puesto y la fecha de hoy, y
   con marca y serie en blanco para llenarlos.
4. **Given** una plantilla que no tiene el campo de la sucursal, **When** la genera, **Then** se llenan los
   demás sin error.
5. **Given** un PDF sin ningún campo reconocido, **When** lo sube como plantilla, **Then** se guarda y se
   avisa que se descargará sin llenar.
6. **Given** la responsiva generada, **When** vuelve al expediente, **Then** sigue pendiente; **When** sube
   la copia firmada, **Then** deja de estarlo.
7. **Given** una plantilla ya reemplazada, **When** se genera una responsiva, **Then** usa la nueva; las
   copias firmadas que ya se subieron no cambian.

---

### User Story 6 - La foto identifica al empleado (Priority: P3)

RH carga la foto en el primer paso del alta o de la edición, o como "Foto personal" en el expediente. Todos
la ven en la tarjeta del directorio, y la persona, en su barra lateral.

**Why this priority**: ayuda a reconocer a las personas, pero ningún trabajo depende de ella.

**Independent Test**: cargar una foto en el alta, verla con `empleado` en el directorio y comprobar que la
misma está en el expediente como "Foto personal"; eliminarla y ver que regresa la silueta.

**Acceptance Scenarios**:

1. **Given** el paso 1, **When** carga un JPG de 1 MB, **Then** lo ve en el círculo de la ventana; **When**
   registra al empleado, **Then** la foto aparece en su tarjeta y "Foto personal" ya no está pendiente.
2. **Given** un archivo de 3 MB o un PDF, **When** intenta usarlo como foto, **Then** ve el motivo y se
   conserva lo que había.
3. **Given** un empleado con foto, **When** cualquier persona con sesión ve el directorio, **Then** ve la
   foto; **When** el empleado entra, **Then** la ve en su barra lateral.
4. **Given** un empleado con foto, **When** RH la elimina en la edición o en el expediente, **Then** regresa
   la silueta y "Foto personal" queda pendiente.

---

### User Story 7 - TI administra los catálogos (Priority: P3)

TI agrega, renombra, ordena y retira documentos personales y tipos de equipo en la consola. Si un documento
nuevo debe pedirse también a quienes ya están registrados, lo solicita a todos con una acción.

**Why this priority**: los catálogos llegan cargados; solo hace falta cuando cambian.

**Independent Test**: con `ti`, agregar "Constancia de vacunación" marcada de inicio, comprobar que aparece
en un alta nueva y no en los expedientes actuales, y luego solicitarla a todos.

**Acceptance Scenarios**:

1. **Given** un documento nuevo marcado de inicio, **When** RH abre un alta, **Then** aparece marcado; los
   expedientes actuales no cambian.
2. **Given** ese documento, **When** TI usa "Solicitar a todos los activos", **Then** queda pendiente en
   cada empleado activo que no lo tenía solicitado, se informa a cuántos y los demás no cambian.
3. **Given** un documento con archivos subidos, **When** TI lo retira del catálogo, **Then** deja de verse y
   de ofrecerse, sin borrar ningún archivo; **When** lo reactiva, **Then** todo reaparece.
4. **Given** un documento o equipo que alguna persona tiene o tuvo solicitado, **When** TI intenta
   borrarlo, **Then** no se permite: solo se puede retirar.

### Edge Cases

- **Alta con foto y "Foto personal" desmarcada**: vale la misma regla que con los demás: la foto se guarda,
  pero no se ve en el expediente ni en el directorio hasta que se marque.
- **Alta sin ningún documento ni equipo marcado**: se permite; el expediente dice que no hay documentos
  solicitados y la persona no aparece en "Con pendientes".
- **Error al final del alta después de elegir una foto**: se conserva lo capturado. Si el navegador obliga a
  elegir la foto otra vez, la ventana lo indica.
- **Documento desmarcado mientras otra persona le sube un archivo**: el archivo no se pierde; queda guardado
  y reaparece si se vuelve a marcar.
- **Eliminar después de haber reemplazado**: el archivo actual pasa a ser la versión anterior y la que
  estaba guardada se borra. La ventana de confirmación lo advierte.
- **PDF con contraseña**: como documento se acepta y el navegador pide la contraseña; como plantilla se
  rechaza con el motivo.
- **Plantilla dañada o que no se puede leer**: se rechaza y se conserva la anterior.
- **Textos largos o con acentos en la plantilla** ("Muñoz Peña"): se escriben completos y se leen; si no
  caben, se reduce la letra antes que cortarlos.
- **Empleado sin puesto, departamento o sucursal**: ese campo queda en blanco en la responsiva.
- **Tipo de equipo retirado después de asignarlo**: su responsiva deja de verse y no cuenta como pendiente.
- **Navegador que no muestra PDF dentro de la página** (algunos teléfonos): el visor lo indica y ofrece
  descargarlo.
- **Nombre de archivo raro o con rutas**: no se usa; el sistema le pone el suyo.
- **El archivo no está donde debería** (falla del almacenamiento): se informa que no está disponible; la
  pantalla sigue funcionando.
- **Falla al guardar el archivo o la auditoría**: no cambia nada y no quedan archivos sueltos.
- **Doble clic en "Subir" o "Registrar Empleado"**: no crea dos versiones ni dos empleados.
- **RH pierde el permiso con una ventana abierta**: al confirmar se le niega y no cambia nada.
- **La sesión vence con una ventana abierta**: se la lleva a la pantalla de acceso completa, como en la 005.
- **Expediente de un dado de baja**: RH y TI lo abren desde el filtro "Dados de baja" y pueden subir,
  reemplazar y descargar, por ejemplo, documentos de la salida.
- **Dirección directa al expediente, sin pasar por el directorio**: "Salir" lleva al directorio.

## Requirements *(mandatory)*

### Functional Requirements

**Expediente y visor**

- **FR-001**: "Ver expediente" DEBE mostrarse en la tarjeta solo a quien tenga `documents.view` sobre ese
  empleado y DEBE abrir su expediente. Un expediente no existe sin empleado.
- **FR-002**: La pantalla DEBE mostrar "Expediente del Empleado", el nombre y el número del empleado, las
  pestañas "Personales" y "Responsivas", el visor y "Salir".
- **FR-003**: Cada pestaña DEBE listar solo lo solicitado a ese empleado y vigente en su catálogo, en el
  orden del catálogo, con nombre y, si hay archivo, su formato y la fecha en que se subió; si no, la
  etiqueta "Pendiente de subir". Los nombres no se numeran.
- **FR-004**: La búsqueda DEBE encontrar por nombre del documento sin distinguir mayúsculas ni acentos. El
  filtro de estado DEBE ofrecer "Todos los estados", "Subido" y "Pendiente de subir". Ambos actúan sin
  recargar la página sobre la pestaña activa, y "Limpiar filtros" los quita.
- **FR-005**: El visor DEBE conservar el documento abierto al cambiar de pestaña, buscar o filtrar, hasta
  que se elija otro.
- **FR-006**: El visor DEBE mostrar los PDF con el visor del navegador, y las imágenes ajustadas al área con
  botones para acercar y alejar de 50 % a 200 %. El zoom DEBE afectar solo al documento.
- **FR-007**: "Descargar" DEBE entregar el archivo actual con un nombre formado por el del documento y el
  número de empleado.
- **FR-008**: "Salir" DEBE volver al directorio con la búsqueda, los filtros y la página que tenía.

**Subir, reemplazar y eliminar**

- **FR-009**: "Subir nuevo", "Eliminar", "Subir plantilla" y la selección de documentos y equipos DEBEN
  mostrarse solo a quien tenga `documents.manage`; si otra persona envía la petición, DEBE negarse sin
  cambiar nada.
- **FR-010**: Un documento DEBE aceptar un solo archivo PDF, JPG o PNG de hasta 10 MB; "Foto personal", JPG
  o PNG de hasta 2 MB. El sistema DEBE comprobar el contenido, no solo la extensión, y rechazar lo que no
  corresponda con un mensaje que diga el motivo y el límite.
- **FR-011**: Subir un archivo a un documento que ya tiene uno DEBE reemplazarlo. El sistema DEBE conservar,
  además del actual, a lo sumo una versión anterior: al guardarse una nueva, la más vieja se borra
  definitivamente.
- **FR-012**: "Eliminar" DEBE pedir confirmación con el nombre del documento, el del empleado y las
  consecuencias; el archivo pasa a ser la versión anterior y el documento vuelve a "Pendiente de subir".
- **FR-013**: La versión anterior NO DEBE mostrarse ni descargarse en la intranet.
- **FR-014**: Reemplazar y eliminar DEBEN actuar sobre el archivo que la persona tenía a la vista. Si cambió
  mientras tanto, no se guarda nada y se avisa.

**Alta y edición en tres pasos**

- **FR-015**: El alta y la edición DEBEN tener tres pasos en la misma ventana y con el mismo ancho: datos,
  "Documentación requerida" y "Equipos a asignar". Conservan los campos, el orden, las reglas y los
  mensajes de la 005.
- **FR-016**: Los botones DEBEN ser "Cancelar" y "Siguiente" en el paso 1; "Cancelar", "Anterior" y
  "Siguiente" en el 2; y "Cancelar", "Anterior" y "Registrar Empleado" (o "Guardar Cambios") en el 3. Solo
  se guarda en el tercero, también en la edición.
- **FR-017**: "Siguiente" en el paso 1 DEBE comprobar los datos y no avanzar si hay errores. Al ir y volver
  entre los pasos se conserva lo capturado. Si al guardar un dato ya no es válido, DEBE volver al paso 1 con
  el error.
- **FR-018**: El empleado, su foto y sus listas DEBEN guardarse juntos o no guardarse. "Cancelar", la X y
  cerrar la ventana descartan todo.
- **FR-019**: En el alta, el paso 2 DEBE traer marcados los documentos que el catálogo indica, y el paso 3,
  ningún equipo. En la edición, lo que el empleado tiene solicitado. Cada paso muestra "N de M
  seleccionados", que se actualiza al marcar.
- **FR-020**: Desmarcar un documento o un equipo DEBE quitarlo del expediente y de los pendientes sin borrar
  sus archivos; volver a marcarlo DEBE devolverlo con el archivo que tenía.
- **FR-021**: A quien tenga `employees.manage` sin `documents.manage` NO DEBEN mostrársele la foto ni los
  pasos 2 y 3: guarda desde el primero, y en un alta se solicitan los documentos marcados de inicio.

**Pendientes**

- **FR-022**: Un pendiente DEBE ser todo documento o responsiva solicitado, vigente en su catálogo y sin
  archivo actual. Se calcula siempre con el estado del momento; nadie lo marca a mano.
- **FR-023**: El directorio DEBE ofrecer a quien tenga `documents.view` el filtro "Documentación", con
  "Toda" (valor inicial) y "Con pendientes", que se combina con los demás. "Con pendientes" DEBE mostrar
  solo a empleados activos.

**Responsivas**

- **FR-024**: Cada tipo de equipo DEBE tener el nombre con el que se elige en el alta, el de su responsiva y,
  a lo sumo, una plantilla, que sirve para todos los empleados.
- **FR-025**: "Subir plantilla" DEBE aceptar solo un PDF de hasta 10 MB, sin contraseña, y avisar antes de
  confirmar que se usará para todos. Requiere `documents.manage` con alcance a todos. La plantilla nueva
  sustituye a la anterior, que no se conserva.
- **FR-026**: "Generar responsiva" DEBE entregar la plantilla con estos campos llenos, si los tiene: nombre
  completo, número de empleado, puesto, departamento, sucursal, tipo de equipo y fecha del día. Los demás
  campos DEBEN quedar intactos y poder llenarse. Requiere `documents.view`.
- **FR-027**: La responsiva generada NO DEBE guardarse ni quitar el pendiente: eso lo hace la copia firmada
  que se sube. Se genera cada vez con los datos del momento.
- **FR-028**: Una plantilla sin campos reconocidos DEBE aceptarse con un aviso y entregarse sin llenar.

**Foto**

- **FR-029**: La foto del paso 1 y el documento "Foto personal" DEBEN ser la misma: cambiarla o eliminarla en
  un lugar se refleja en el otro.
- **FR-030**: Con foto vigente, la tarjeta del directorio y la barra lateral de la persona DEBEN mostrarla en
  lugar de la silueta. La foto la ve quien pueda ver al empleado en el directorio; ningún otro documento se
  ve sin `documents.view`.
- **FR-031**: La foto que se muestra en el directorio DEBE ser una versión reducida y sin los datos que
  agregan las cámaras, como la ubicación, para que la lista abra con rapidez y no exponga dónde se tomó.

**Catálogos y puesta en marcha**

- **FR-032**: TI DEBE poder agregar, renombrar, ordenar, marcar de inicio, retirar y reactivar documentos
  personales y tipos de equipo en la consola. Retirar no borra nada. Solo DEBE poder borrarse lo que nunca
  se ha solicitado.
- **FR-033**: Cambiar el catálogo NO DEBE modificar lo solicitado a quienes ya están registrados. TI DEBE
  contar con la acción "Solicitar a todos los activos", que informa a cuántos empleados se agregó.
- **FR-034**: "Foto personal" NO DEBE poder borrarse ni retirarse, porque alimenta la foto del directorio.
- **FR-035**: El sistema DEBE llegar con estos documentos, en este orden. Marcados de inicio: Solicitud de
  reclutamiento, Alta IMSS, Contrato Laboral, Acta de nacimiento original, Acta de nacimiento copia, Copia
  INE, Copia CURP, Copia de comprobante de domicilio, Constancia de último grado de estudios, Número de
  Seguridad Social, Foto personal, Copias de cartas de recomendación, Formato de Datos Generales, Evaluación
  Integritest, Reporte Psicotest, Carta de Aceptación Código de Conducta y Ética, Convenio de
  Confidencialidad, Programa de Entrenamiento, Examen médico, CV o Solicitud de empleo, CSF (Constancia de
  Situación Fiscal), Antecedentes NO PENALES y Referencias Laborales. Sin marcar: Carta Laboral, Carta NO
  INFONAVIT, Manual UPS y Contrato Crítico.
- **FR-036**: El sistema DEBE llegar con estos tipos de equipo y responsivas: "Computadora / laptop" con
  "FO-RSC-18 - laptop", "Celular" con "FO-RSC-18 - celulares" y "Monitor" con "FO-RSC-18 - monitor". Las
  plantillas las sube RH o TI; no se incluyen en el repositorio.
- **FR-037**: Al ponerse en marcha, todos los empleados ya registrados DEBEN recibir los documentos marcados
  de inicio y ningún equipo. Quien se registre en la consola DEBE recibir lo mismo.
- **FR-038**: Los datos de prueba DEBEN incluir expedientes ficticios completos, incompletos y vacíos, con
  archivos generados, sin datos reales.

**Protección y auditoría**

- **FR-039**: Ningún archivo DEBE tener una dirección pública: cada vez que se ve o se descarga se comprueba
  la sesión y el permiso. Conocer la dirección no da acceso.
- **FR-040**: Dar de baja a un empleado NO DEBE cambiar ni borrar su expediente. Solo lo ven RH y TI, sin
  plazo de conservación.
- **FR-041**: DEBEN quedar en la auditoría: subir, reemplazar, eliminar y descargar un documento; generar una
  responsiva; subir una plantilla; los cambios en lo solicitado a un empleado; "Solicitar a todos los
  activos", y los cambios del catálogo. Cada registro indica quién, qué documento y de qué empleado, y NO
  DEBE contener el archivo ni su contenido. El cambio y su registro se guardan juntos o ninguno.
- **FR-042**: Abrir un expediente o ver un documento en el visor NO DEBE registrarse. Las escrituras negadas
  sí se registran, como en las demás pantallas.

### Key Entities

- **Empleado (ya existe, 003 y 005)**: dueño del expediente. Su foto sale de su documento "Foto personal".
- **Documento del catálogo (nuevo)**: un tipo de documento personal: nombre, orden, si viene marcado de
  inicio y si está vigente.
- **Tipo de equipo (nuevo)**: computadora o laptop, celular, monitor…: nombre, nombre de su responsiva,
  orden, si está vigente y su plantilla. No describe un equipo concreto: marcas y series son del inventario.
- **Solicitud (nueva)**: indica que a un empleado se le pide un documento o una responsiva, y si sigue
  vigente. A lo sumo una por empleado y documento o equipo.
- **Archivo del expediente (nuevo)**: lo que se subió para una solicitud: formato, tamaño, quién y cuándo.
  Cada solicitud tiene a lo sumo uno **actual** y uno **anterior**.
- **Registro de auditoría (ya existe, 002)**: evento inmutable con quién, qué, sobre quién y resultado.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: RH encuentra y ve un documento concreto de una persona en menos de 30 segundos desde que abre
  el directorio.
- **SC-002**: RH sube un documento pendiente en menos de 30 segundos con el expediente abierto.
- **SC-003**: RH registra a un empleado en los tres pasos, con las casillas de inicio, en menos de 3 minutos.
- **SC-004**: RH obtiene una responsiva con los datos del empleado en menos de 15 segundos, sin volver a
  escribir ninguno.
- **SC-005**: El 100 % de las personas sin `documents.view` no ve ningún expediente ni documento, tampoco
  los propios ni con la dirección directa; solo ven fotos.
- **SC-006**: El 100 % de las subidas, reemplazos, eliminaciones, descargas con "Descargar" y responsivas
  generadas deja exactamente un registro de auditoría.
- **SC-007**: Después de cualquier secuencia de subidas y eliminaciones, cada documento conserva a lo sumo
  un archivo actual y uno anterior.
- **SC-008**: El filtro "Con pendientes" coincide en el 100 % de los casos con los expedientes que muestran
  alguna etiqueta "Pendiente de subir" de empleados activos.
- **SC-009**: Con 2,000 empleados y sus listas, abrir el directorio, aplicar "Con pendientes" o abrir un
  expediente muestra resultados en menos de 1 segundo, también con fotos y 48 tarjetas por página.
- **SC-010**: Al ponerse en marcha, el 100 % de los empleados registrados tiene su lista inicial sin que
  nadie la capture.

## Interfaz *(obligatoria: si la spec no tiene pantallas, escribir solo "Sin interfaz")*

**Referencia visual**: con las notas de las secciones 007 de `design/mockups/README.md`, que mandan sobre
los bocetos:
- Expediente: boceto `design/mockups/007-expedientes/expediente.html` (vista previa `expediente.png`).
- Alta y edición: bocetos `alta-1-datos`, `alta-2-documentos` y `alta-3-equipos`, en la misma carpeta; el
  paso 1, además, con `specs/005-empleados/capturas/ventana-alta.png`.
- Ventanas de subir un archivo y de eliminar: sin boceto. Patrón: `ventana-alta.png` y `ventana-baja.png`
  de `specs/005-empleados/capturas/`.
- Directorio con el filtro nuevo y fotos: sin boceto. Patrón: `directorio-rh.png` de la misma carpeta.

**Mapa de elementos**: en `007-expedientes / expediente` y `007-expedientes / alta` de
`design/mockups/README.md`.

**Criterios visuales** (a 1920×1080, con tolerancia de ±2 px en las medidas del mapa):
1. Expediente: título y nombre a la izquierda y "Salir" a la derecha; debajo, la lista (552 px) y el visor
   (1024 px), con la misma altura y hasta el final de la pantalla. Solo se desplazan la lista y el
   documento, no la página.
2. Pestaña activa en `--color-primary` con texto blanco; la otra, sin fondo. Búsqueda, filtro de estado y
   "Limpiar filtros" quedan fijos sobre la lista.
3. Renglones con ícono, nombre y "PDF • 05/01/2027"; los pendientes llevan "Pendiente de subir" en una
   etiqueta redondeada con los colores de aviso de los tokens. Se distingue por el texto, no solo por el
   color.
4. Renglón elegido con fondo suave, borde y el ícono en `--color-primary`.
5. Encabezado del visor: nombre y formato a la izquierda; "Descargar" (contorno), "Eliminar" en
   `--color-danger` (contorno) y "Subir nuevo" en `--color-primary`. En una responsiva aparecen además
   "Generar responsiva" y "Subir plantilla", sin encimarse.
6. La barra de zoom aparece solo con imágenes, a la derecha: alejar, porcentaje y acercar.
7. Estados: nada elegido, pendiente, PDF, imagen, lista vacía y sin resultados, cada uno con su texto.
8. Los tres pasos del alta miden 576 px de ancho, con el mismo encabezado. Paso 1: "Foto de perfil" arriba,
   con círculo de 64 px, "Opcional", "Cargar foto" y "Eliminar".
9. Pasos 2 y 3: título y contador en una línea, y casillas en dos columnas con borde y esquinas redondeadas.
   La lista de documentos se desplaza dentro de la ventana y los botones siempre están a la vista.
10. Foto recortada en círculo, sin deformarse, con la medida de la silueta que sustituye. En el teléfono, el
    visor va debajo de la lista y no hay desplazamiento horizontal.

## Permisos *(obligatoria si la spec muestra o modifica datos)*

- **Permisos que usa**:
  - `documents.view`: abrir el expediente, ver y descargar documentos, generar responsivas y usar el filtro
    "Documentación".
  - `documents.manage`: subir, reemplazar y eliminar documentos, subir plantillas y elegir lo solicitado.
  - `employees.manage`: alta y edición (sin cambios). `employees.view`: ver la foto en el directorio.
- **Permisos nuevos**: ninguno. No se crea `employees.view_sensitive`: esos datos solo van dentro de los
  documentos.
- **Sobre qué se decide**: un documento no es un recurso aparte: el permiso se comprueba sobre su empleado, que
  le da dueño y departamento, aunque no tenga cuenta (precisado en `plan.md`).
- **Recurso nuevo**: el tipo de equipo, por su plantilla. No tiene dueño ni departamento, así que solo lo
  alcanza el alcance a todos (FR-025).
- **Matriz de roles**: sin cambios.

  | Rol | `documents.view` | `documents.manage` |
  |---|---|---|
  | `Empleado`, `Jefe` | — | — |
  | `RH`, `TI` | todos | todos |

- **Reglas de bloqueo**: ninguna nueva. RH y TI ven y administran también su propio expediente.
- **Catálogos**: en la consola de TI, como departamentos y sucursales.
- **Revisión**: la spec abre el acceso a documentos personales y borra archivos; por el art. IV de la
  constitución lleva revisión independiente.

## Assumptions

- La 005 y la 006 están integradas en `main`.
- **Riesgo alto**: los documentos contienen datos personales sensibles. `plan.md` lo trata así, con
  verificación independiente.
- **Límite de la auditoría**: el visor de PDF del navegador tiene su propio botón para guardar. Lo que se
  guarde o imprima desde ahí no se registra; solo "Descargar". Se acepta a cambio de no agregar un visor
  propio.
- La única dependencia nueva aprobada es `pypdf`, para llenar las plantillas. Si reducir la foto (FR-031)
  necesitara otra, `plan.md` lo justifica y el usuario la aprueba antes.
- Las plantillas son PDF con campos de formulario. `plan.md` fija los nombres de los campos reconocidos; el
  usuario prepara los tres formatos con ellos. El desarrollo usa plantillas ficticias.
- Cada empleado tiene a lo sumo una responsiva por tipo de equipo. Dos monitores o dos celulares se
  distinguirán con el inventario.
- Antes de usarla con datos reales, el almacenamiento de archivos y su respaldo, junto con el de la base de
  datos, deben estar listos en el servidor. El despliegue se decide aparte.
- Recuperar una versión anterior es una operación de TI fuera de la intranet.
- Los archivos no pasan por un antivirus: solo se aceptan de RH y TI, y en tres formatos.
- Fuera de alcance, para specs posteriores: firma electrónica (y la marca de qué plantillas la permiten),
  inventario de equipos con marca, modelo y serie, tareas en el Inicio, avisos por correo, vencimiento de
  documentos, documentos de la empresa (políticas y manuales), plantillas en Word o Excel, consultar o
  restaurar versiones anteriores, descarga del expediente completo y que el empleado vea o suba los suyos.
