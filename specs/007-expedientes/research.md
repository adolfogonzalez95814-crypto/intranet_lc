# Research: Expedientes (007)

Decisiones técnicas del plan. Lo heredado de la 005 y la 006 no se repite: búsqueda sin acentos por la
intercalación de MySQL, una vista con un parcial, ventanas y sesión vencida
([005](../005-empleados/research.md), [006](../006-catalogo-usuarios/research.md)).

## R1. Una app nueva, `apps/documents`

- **Decisión**: catálogos, solicitudes, archivos, pantalla y servicios viven en `apps/documents`, que
  `docs/ARQUITECTURA.md` §3 ya prevé. Depende de `employees`, `authz` y `audit`. `employees/views.py` y
  `employees/admin.py` llaman a sus servicios; `employees/services.py` y `employees/models.py` no la conocen. `authz/resources.py` importa sus
  modelos, como ya hace con los de `employees`; `documents/models.py` no importa nada de `authz`.
- **Razón**: el módulo del empleado no carga con archivos ni PDF, y no hay importaciones en círculo.
- **Descartado**: ponerlo en `apps/employees`; un campo de foto en `Employee` (la foto sería dos cosas, contra
  FR-029).

## R2. El permiso se decide sobre el empleado

- **Hecho comprobado**: `describe()` y `scope_filter()` solo leen campos directos. Un recurso "documento" cuyo
  dueño está en `employee.user_id` obligaría a cambiar la función que decide todos los permisos.
- **Decisión**: un documento no es un recurso aparte. Toda comprobación usa `documents.view` o
  `documents.manage` **con el empleado como registro**: `require(user, "documents.view", employee)` y
  `scope_filter(user, "documents.view", "employee")`. Su dueño y su departamento son, por definición, los del
  empleado, así que el resultado es idéntico. "Ver expediente" ya lo hace así desde la 005.
- **Consecuencia**: cambia la sección "Permisos" de la spec y `docs/PERMISOS.md` §4, que anunciaban un recurso
  nuevo. Una negación queda en la auditoría como `entity="employee"`, con el permiso y la dirección.
- **Descartado**: declarar `document` con rutas `__`: más código en la puerta única sin dar más protección.

## R3. Las plantillas exigen el alcance "todos"

- **Hecho comprobado**: `authorize()` sin registro dice sí con cualquier alcance. `documents.manage` admite
  "departamento", y una plantilla vale para todos los empleados (FR-025).
- **Decisión**: se declara el recurso `equipment_type` sin dueño ni departamento. `Resource.owner_field` pasa a
  admitir `None`, como ya hace `department_field`; `describe()` devuelve `None` y `scope_filter()` omite el
  filtro. Con eso, solo el alcance `all` llega a una plantilla, por la puerta única.
- **Razón**: comparar el alcance a mano en la vista rompería el art. IV.
- **Descartado**: un permiso nuevo para plantillas: hoy los dos roles que lo tendrían son los mismos.
- **Riesgo**: toca `apps/authz`. Va en su propio commit, con la equivalencia `authorize` ↔ `scope_filter`
  probada para los recursos actuales y el nuevo, y con revisión independiente.

## R4. Actual y anterior son dos punteros

- **Decisión**: la solicitud (`DocumentRequest`) tiene `current_file` y `previous_file`, cada uno uno a uno con
  `StoredFile`. Un pendiente es "solicitado, vigente y `current_file` vacío".
- **Razón**: que haya a lo sumo un archivo actual y uno anterior (FR-011, SC-007) lo garantiza la estructura,
  no el código. El filtro "Con pendientes" es un `EXISTS` simple con índice.
- **Descartado**: una tabla de versiones con número (hay que recortarla y contarla); una columna "pendiente"
  (se desincroniza, contra FR-022).

| Operación | `current_file` | `previous_file` | Se borra |
|---|---|---|---|
| Subir el primero (A) | A | — | — |
| Reemplazar por B | B | A | — |
| Reemplazar por C | C | B | A |
| Eliminar | — | C | B |
| Subir D después de eliminar | D | C | — |

En la última fila, el actual está vacío: la versión anterior se conserva.

## R5. El archivo y la base de datos cambian juntos

- **Decisión**: en los servicios, dentro de `transaction.atomic()`: se bloquea la cuenta de quien actúa, luego
  la solicitud (`select_for_update`), se comprueban permiso y versión, se escribe el archivo nuevo, se mueven
  los punteros y se registra la auditoría. Si algo falla, el `except` borra el archivo recién escrito. Los
  archivos viejos se borran con `transaction.on_commit`, nunca antes.
- **Pruebas**: dentro de una prueba normal esos borrados no se ejecutan solos; se usa
  `django_capture_on_commit_callbacks(execute=True)`, sin recurrir a `transaction=True`.
- **Razón**: un fallo no puede dejar un registro sin archivo. Lo peor posible, si se corta la luz en el
  instante justo, es un archivo sin registro: ocupa espacio, pero nadie lo ve.
- **Versión a la vista (FR-014)**: el visor pasa a la ventana el `id` del archivo que está mostrando, y la ventana
  lo envía. Si al abrirla o al guardar ya es otro, no se guarda y se avisa. No basta con el actual al abrir la
  ventana: con el visor atrasado se eliminaría uno que la persona no vio, y el que sí veía se borraría
  definitivamente (T722).
- **Descartado**: `django-cleanup` y similares (dependencia); borrar primero y guardar después.

## R6. Dónde se guardan

- **Decisión**: `STORAGES` se escribe completo, porque definirlo sustituye los valores de Django: `default` y
  `staticfiles` como hoy, y uno propio, `private`, un `FileSystemStorage` sin `base_url` en
  `PRIVATE_MEDIA_ROOT`. La carpeta es `private_media/` del proyecto, ya ignorada por git y por Docker; se cambia
  con la variable de entorno del mismo nombre. El nombre en disco es `documents/<uuid>.<ext>` o
  `templates/<uuid>.pdf`: no lleva el nombre de la persona ni el original.
- **Pruebas**: un fixture automático apunta el almacenamiento a una carpeta temporal. La verificación visual y
  `seed_dev` en manos del agente usan `PRIVATE_MEDIA_ROOT` en la carpeta temporal del sistema.
- **Despliegue**: fuera de esta spec (plan, "Antes de usar datos reales").
- **Descartado**: guardar los archivos en MySQL: crecen la base y sus respaldos.

## R7. Comprobar los archivos

- **Decisión**, en este orden y en un solo lugar (`files.py`):
  1. Tamaño: 10 MB, o 2 MB en la foto. Vacío se rechaza.
  2. Contenido: un PDF empieza con `%PDF-`; JPG y PNG los abre y comprueba Pillow, restringido a esos dos
     formatos. El formato que se guarda sale del contenido, y la extensión debe corresponder.
  3. Imágenes de más de 50 megapíxeles se rechazan antes de decodificarlas, para no agotar la memoria del
     contenedor (512 MB).
- **PDF como documento**: solo se mira el encabezado. Abrirlo entero rechazaría escaneos con defectos menores
  que los navegadores sí muestran, y los protegidos con contraseña.
- **PDF como plantilla**: se abre con `pypdf`; dañado o con contraseña se rechaza.
- **Al servirlos**: tipo de contenido según el formato guardado, `nosniff` (ya activo en Django),
  `Cache-Control: private, no-store` y nombre puesto por el sistema, con `Content-Disposition: inline` en el
  visor y `attachment` en las descargas. No se agrega `sandbox`: impide que Chrome muestre el PDF, y el visor ya
  ejecuta aislado lo que el PDF traiga.

## R8. Visor

- **Decisión**: el PDF va en `<object type="application/pdf">`, cuyo contenido alterno es el aviso con el enlace
  para descargar: el navegador lo muestra solo cuando no sabe mostrar PDF. La imagen va en `<img>`.
- **Hecho comprobado**: Django manda `X-Frame-Options: DENY` en todo, y con eso el PDF no se vería. Solo la
  vista que entrega el archivo usa `xframe_options_sameorigin`; las demás siguen en `DENY`.
- **Zoom**: con imágenes, botones que cambian el ancho entre 50 % y 200 % en pasos de 25. Son unas 12 líneas de
  JavaScript.
- **Límite**: el botón de guardar del visor del navegador no deja registro (spec, Assumptions).
- **Descartado**: PDF.js (dependencia y peso); convertir páginas en imágenes en el NAS.

## R9. Lista y visor con HTMX, sin JavaScript

- **Decisión**: el expediente es una página con dos zonas, `#record-list` y `#viewer`.
  - Cambiar de pestaña, buscar o filtrar pide la misma dirección y reemplaza solo la lista. El visor no se toca
    (FR-005). La petición incluye el documento abierto, que vive en un campo oculto del visor, para que su
    renglón siga resaltado.
  - Elegir un documento reemplaza el visor y, de paso (`hx-swap-oob`), el contenido de la lista. Como el
    contenedor con la barra de desplazamiento no se reemplaza, la lista no salta.
  - Al guardar en una ventana, el evento `documents-changed` vuelve a pedir el visor, con el mismo mecanismo.
- **"Salir"**: la tarjeta abre el expediente con `?volver=` y los filtros del directorio. Al volver se
  reconstruyen con `DirectoryFilterForm`, así que solo pasan filtros válidos y nunca otra dirección.

## R10. Tres pasos en un solo formulario

- **Hecho comprobado**: la ventana de la 005 reemplaza todo el formulario cuando hay errores. Un archivo elegido
  se perdería, porque el navegador no permite volver a ponerlo.
- **Decisión**: un solo `<form>` con tres secciones, de las que se ve una.
  - "Siguiente" en el paso 1 envía el formulario con `paso=1`. El servidor solo valida, sin escribir, y devuelve
    los campos de datos y el error de la foto. Un evento (`employee-step`) indica a qué paso ir.
  - Lo que se reemplaza es la zona de los datos (`#employee-data`, con `hx-target` en el formulario), no la foto ni
    las casillas: se conserva todo. El error de la foto llega aparte (`hx-swap-oob`).
  - El evento viaja en `HX-Trigger-After-Settle: {"employee-step": {"step": 2}}`. `app.js` solo atiende lo que
    llega a `#modal-content`, así que el foco de los pasos lo pone `records.js`.
  - El formulario lleva `hx-encoding="multipart/form-data"`, igual que la ventana de subir: sin eso, htmx no envía
    los archivos y no avisa.
  - "Registrar Empleado" envía lo mismo sin `paso`. Si un dato dejó de ser válido, responde igual que el paso 1
    y regresa a él. Nada se guarda en el servidor ni en la sesión entre pasos.
- **JavaScript** (`static/js/records.js`, unas 70 líneas con el zoom): mostrar el paso, actualizar "N de M
  seleccionados", ver la foto elegida antes de guardar y llevar el foco al primer error. Lo piden FR-016,
  FR-017 y FR-019.
- **Descartado**: guardar cada paso en la sesión o en una tabla de borradores (deja archivos sueltos y hay que
  limpiarlos); tres ventanas distintas.

## R11. El alta y la edición pasan por un servicio que envuelve

- **Decisión**: `documents.services.save_employee_record(actor, employee, requested=None, photo=None, …)` llama a
  `save_employee`, que no cambia, y en la misma transacción escribe las solicitudes y la foto. Con
  `requested=None`, un alta recibe los documentos marcados de inicio y una edición no cambia nada. Lo usan la
  ventana y `EmployeeAdmin.save_model`, los dos únicos lugares que guardan empleados (FR-037).
- **Hecho comprobado**: Django abre las conexiones de MySQL en `READ COMMITTED` si no se le indica otra cosa, así que el mensaje de número o correo repetido
  que da `save_employee` sigue funcionando dentro de una transacción mayor.
- **Cuándo existe una solicitud**: se crea la primera vez que se pide ese documento o equipo; desmarcar solo cambia
  `is_requested`. Lo que nunca se ha pedido no tiene renglón.
- **Edición**: se compara lo recibido con lo guardado y solo se escriben las diferencias. Lo retirado del
  catálogo no se ofrece ni se toca.
- **Descartado**: una señal `post_save` (oculta la escritura y su auditoría); cambiar `save_employee`.

## R12. Foto

- **Decisión**: al subir "Foto personal", Pillow genera una copia cuadrada de 256 px en JPG, recortada
  al centro sin deformar, con fondo blanco si el PNG es transparente, girada según la
  cámara y sin metadatos, que se guarda junto al original. Comprobado: una foto de 12 megapíxeles tarda unos
  4 ms y el resultado no lleva datos de la cámara.
- **Dirección**: `/expedientes/<id>/foto/?v=<archivo>` con `employees.view` y solo sobre quien la persona puede
  ver (`visible_employees`). Nunca entrega el original. El navegador la guarda una hora
  (`private, max-age=3600`); al cambiar la foto cambia `v`.
- **Directorio**: una consulta por página trae qué empleados tienen foto; las imágenes se piden conforme se ven
  (`loading="lazy"`). **Barra lateral**: un procesador de contexto perezoso, que solo consulta cuando se dibuja
  la barra, no en los parciales.
- **Dependencia**: `pillow`, aprobada por el usuario el 2026-12-31 por privacidad, peso y validación.
- **Descartado**: reducirla en el navegador (el servidor no puede garantizar que se quitó la ubicación);
  entregar el original.

## R13. Llenar la plantilla

- **Dependencia**: `pypdf`, aprobada por el usuario el 2026-12-31. Es Python puro.
- **Campos reconocidos**: `nombre`, `numero_empleado`, `puesto`, `departamento`, `sucursal`, `equipo` y `fecha`,
  de texto, sin distinguir mayúsculas. Los demás no se tocan y siguen siendo editables.
- **Hechos comprobados** con `pypdf` 7.4:
  - Acentos y eñes se escriben bien.
  - Un campo repetido en varios lugares se llena en todos.
  - Con tamaño de letra automático, el texto largo se achica hasta caber. Con tamaño fijo se corta: en ese caso,
    si el texto no cabe, se cambia a automático el tamaño del campo antes de llenarlo.
  - Se quita el formulario XFA si existe: algunos visores lo prefieren e ignorarían lo llenado.
- **Salida**: se genera en memoria y se entrega como descarga; no se guarda (FR-027).
- **Descartado**: marcas de texto dentro del PDF (no se pueden reemplazar de forma confiable); Word (obliga a
  convertir en el NAS).

## R14. Descargas y auditoría

- **Decisión**: "Descargar" y "Generar responsiva" son enlaces GET. Primero `require`, después `log_event` y al
  final el archivo, como dice `docs/ARQUITECTURA.md` §6. Si no se puede registrar, no se entrega.
- **Acciones**: `documents.upload`, `documents.replace`, `documents.delete`, `documents.download`,
  `documents.generate`, `documents.template`, `documents.request` (cambios en lo solicitado),
  `documents.request_all`, y `create`, `update` y `delete` de `document_types` y `equipment_types`.
- **Qué guarda**: empleado, documento, formato y tamaño. Nunca el contenido ni el nombre original del archivo,
  que puede traer datos personales.
- Cada tarea que estrena una acción la agrega a `docs/PERMISOS.md` §10 en el mismo commit.
- Un GET negado no se registra, como en toda la intranet (FR-042).

## R15. Catálogos y datos iniciales

- **Decisión**: dos migraciones de datos: `0002` carga los 27 documentos y los 3 equipos; `0003` solicita los
  documentos marcados de inicio a todos los empleados. Ambas son idempotentes. Son migraciones y no un comando
  para que no dependan de recordar un paso.
- **"Foto personal"** se reconoce por una clave interna (`key="photo"`), no por su nombre: TI puede renombrarla.
- **Consola**: patrón de `apps/org` (servicio con auditoría y borrado bloqueado si se usó), más un campo de
  orden. "Solicitar a todos los activos" es una acción sobre los documentos elegidos.
- **Pruebas**: las que vacían la base (`transaction=True`) borran también los catálogos; crean los suyos, como
  ya se hace con los roles.

## R16. Filtro "Con pendientes" y rendimiento

- **Decisión**: `documents.selectors.only_pending(user, employees)` recibe la consulta del directorio y agrega
  `scope_filter(user, "documents.view", "employee")`, `is_active=True` y el `EXISTS`. El campo del filtro solo
  existe para quien tiene el permiso, así que escribirlo a mano no surte efecto.
- **Volumen**: 2,000 empleados × 23 documentos de inicio son 46,000 solicitudes; con equipos y extras, unas 54,000. Índice `(employee, is_requested)`.

## R17. Datos de prueba

- **Decisión**: `apps/documents/samples.py` genera PDF, imágenes y una plantilla con campos, todo ficticio. Lo
  usan `seed_dev` y los tests: no hay archivos binarios en el repositorio. Las plantillas reales no se suben,
  porque el repositorio es público.
- `seed_dev` deja expedientes completos, a medias y vacíos, y no duplica al repetirse.
