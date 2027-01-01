---

description: "Tareas de la spec 007: expediente, archivos, alta en tres pasos, pendientes, responsivas, foto y catálogos"
---

# Tasks: Expedientes

**Input**: `specs/007-expedientes/` (spec.md, plan.md, research.md, data-model.md, quickstart.md)

**Prerequisites**: plan.md (tabla "Rutas nuevas" en lugar de `contracts/`), spec.md, research.md, data-model.md

**Tests**: OBLIGATORIOS (constitución art. II). Cada tarea de código empieza con sus tests en rojo, por la
interfaz pública (cliente de pruebas, consola, comandos, servicios, selectores), luego la implementación, la suite
completa en verde y **un commit por tarea** (`feat(documents): T711 …`). Ninguna tarea deja la suite en rojo: si una
regla de la 005 cambia, sus tests cambian en la misma tarea. Toda tarea que toca `apps/authz` termina además con su
cobertura al 100 % (comando en quickstart §1).

**Riesgo alto** (plan, "Verificación y riesgo"): T702 (b), T703 y T705 (c), T704 (a), T706 (d), T712 (f), T718 y
T719 (e), T724 a T727 (g), T739 y T741 (h). Cada una va en su propio commit. Las revisiones independientes son
tareas: T708, T716, T722, T729, T743 y T749. No se empieza la fase siguiente con un hallazgo grave abierto.

**Archivos**: ninguna prueba ni recorrido del agente escribe en la carpeta real de archivos; siempre en una temporal
(research R6). Todo archivo de prueba es ficticio y se genera con `samples.py`.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: se puede hacer en paralelo (archivos distintos, sin dependencias pendientes)
- **[Story]**: historia de la spec (US1…US7)

## Path Conventions

`apps/<modulo>/{models,selectors,services,forms,views,urls,admin}.py`, `apps/<modulo>/tests/test_<tema>.py`
(`docs/ARQUITECTURA.md` §3–§4). Las plantillas nuevas van en `apps/documents/templates/documents/`. Los `data-ui`,
los íconos y las diferencias con los bocetos salen de las secciones 007 de `design/mockups/README.md`; los mensajes,
de [data-model.md](data-model.md#validaciones-y-mensajes).

---

## Phase 1: Setup (dependencias y almacenamiento) ⚠️ riesgo (b)

- [X] T701 Dependencias aprobadas con `uv add pypdf pillow` (`pyproject.toml`, `uv.lock`) y app `apps/documents` vacía registrada en `config/settings/base.py`, con su espacio de nombres `documents` en `apps/documents/urls.py` y `config/urls.py`. Commit `build: T701 …`
  - Resultado (2027-01-01): `pypdf` 7.4.2 y `pillow` 13.0.0. Suite: 1852 pruebas en verde.
- [X] T702 Tests RED en `tests/test_settings_env.py` y `apps/documents/tests/test_storage.py` (nuevo), y almacenamiento privado según research R6: `PRIVATE_MEDIA_ROOT` y `STORAGES` en `config/settings/base.py` con `default` y `staticfiles` escritos como los de hoy y `private` sin `base_url`; fixture automático en `conftest.py` (raíz) que lo apunta a una carpeta temporal en toda la suite. Casos: las páginas siguen cargando sus estáticos; pedir la dirección de un archivo falla; ninguna ruta de la intranet entrega la carpeta; la variable de entorno cambia la ubicación (FR-039). El usuario agrega `PRIVATE_MEDIA_ROOT` a `.env.example`: el agente no toca `.env*`
  - Resultado (2027-01-01): almacenamiento `private` sin direcciones y fixture de toda la suite. Falta que el usuario agregue la variable a su archivo de ejemplo.

**Checkpoint**: hay dónde guardar archivos y nadie puede pedirlos todavía.

---

## Phase 2: Foundational (tablas, permiso y comprobación de archivos) ⚠️ riesgo (a), (c) y (d)

**⚠️ CRITICAL**: ninguna historia empieza antes de cerrar T708.

- [X] T703 Tests RED en `apps/documents/tests/test_models.py` (nuevo) y modelos en `apps/documents/models.py` con la migración `0001_initial`: [data-model.md](data-model.md) `DocumentType.name`, `DocumentType.position`, `DocumentType.checked_by_default`, `DocumentType.is_active`, `DocumentType.key`; `EquipmentType.name`, `EquipmentType.responsive_name`, `EquipmentType.position`, `EquipmentType.is_active`, `EquipmentType.template`, `EquipmentType.template_uploaded_at`, `EquipmentType.template_uploaded_by`; `DocumentRequest.employee`, `DocumentRequest.document_type`, `DocumentRequest.equipment_type`, `DocumentRequest.is_requested`, `DocumentRequest.current_file`, `DocumentRequest.previous_file`; `StoredFile.file`, `StoredFile.thumbnail`, `StoredFile.format`, `StoredFile.size`, `StoredFile.uploaded_by`, `StoredFile.uploaded_at`. Casos: exactamente un tipo por solicitud; una solicitud por empleado y tipo; un archivo no puede ser de dos solicitudes; el nombre en disco es un UUID y no lleva el original (FR-011, FR-034; SC-007)
  - Resultado (2027-01-01): cuatro modelos y `0001_initial`; los mensajes de nombres repetidos siguen el patrón de `apps/org`.
- [X] T704 Tests RED en `apps/authz/tests/test_scope_filter.py` (la equivalencia entre `authorize()` y `scope_filter()` se repite con el recurso nuevo), `apps/authz/tests/test_decision_table.py` (filas nuevas de `docs/PERMISOS.md` §12: `documents.view` y `documents.manage` sobre un empleado para Jefe, RH y TI, también el propio, y `documents.manage` de departamento sobre un tipo de equipo → DENY) y recurso `equipment_type` en `apps/authz/resources.py`, con `owner_field` que admite `None` en `describe()` y en `apps/authz/scope_filter.py` (research R3). Con alcance de departamento o propio, `require()`, `@require_perm` seguido de `require()`, `{% if_can %}` y `scope_filter()` niegan sin fallar. Ninguna decisión de hoy cambia. Mismo commit: `docs/PERMISOS.md` §4 (un recurso puede no tener dueño) y §12 (FR-025)
  - Resultado (2027-01-01): `equipment_type` sin dueño ni departamento: solo lo alcanza `all`. Filas 37 a 44 de `PERMISOS.md` §12. `apps/authz` al 100 %.
- [X] T705 Tests RED en `apps/documents/tests/test_migrations.py` (nuevo) y migraciones `0002_initial_catalogs` y `0003_request_defaults` en `apps/documents/migrations/` (research R15, data-model "Datos iniciales"). Casos: los 27 documentos, en orden y con 23 marcados, y los 3 equipos con el nombre exacto de su responsiva; empleados activos y de baja reciben 23 solicitudes y ningún equipo; repetir no duplica; la reversa de `0003` se detiene sin borrar nada si alguna solicitud tiene archivo (FR-035 a FR-037; SC-010)
  - Resultado (2027-01-01): `0002` y `0003` idempotentes. Las pruebas se escribieron junto con las migraciones; el rojo se comprobó vaciando sus operaciones. Ida, vuelta y repetición también en un MySQL vacío.
- [X] T706 Tests RED en `apps/documents/tests/test_files.py` (nuevo) y `apps/documents/files.py`: comprobar un archivo según research R7 y los mensajes de data-model, con formato según el contenido. Casos: PDF, JPG y PNG válidos; 10 MB exactos y un byte más; 2 MB en la foto; vacío; texto o HTML renombrado a `.pdf` y a `.jpg`; PNG con extensión `.jpg`; PDF con contraseña se acepta; imagen de más de 50 megapíxeles se rechaza sin decodificarla; extensión en mayúsculas y `.jpeg` (FR-010)
  - Resultado (2027-01-01): `check_file`. Acepta los JPG de teléfono (MPO). Un JPG progresivo de más de 12 megapíxeles no se decodifica: medido, gastaba 300 MB con 50.
- [X] T707 [P] Tests RED en `apps/documents/tests/test_samples.py` (nuevo) y `apps/documents/samples.py`: PDF de una o varias páginas, JPG con orientación y ubicación de cámara, PNG, y plantilla con campos elegibles (tamaño fijo o automático, campo repetido, con contraseña, sin campos), todo generado en memoria (research R17; FR-038)
  - Resultado (2027-01-01): PDF, JPG, PNG y plantilla con campos, en memoria y siempre iguales (salvo la plantilla con contraseña).
- [X] T708 Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de T702 a T706 contra FR-010, FR-011, FR-025, FR-035 a FR-037 y FR-039. Comprobar que ninguna decisión de permisos anterior cambió. Los hallazgos se corrigen antes de la fase 3 y se anotan aquí
  - Resultado (2027-01-01): sin hallazgos graves ni medios; ninguna decisión de permisos anterior cambió (45 mil pares comparados con la base). Corregido: un usuario sin guardar ya no es dueño de lo que no tiene dueño; los JPG de muchos barridos ya no agotan tiempo ni memoria, y se aceptan con datos tras el fin; el actual y el anterior no pueden ser el mismo archivo; en el disco solo lee la aplicación. Anotado en T735, T738 y T744 lo que les toca.
    Revisión nativa aprobada (lentes risk y reliability); de sus avisos se corrigió uno: una foto de teléfono con video se podía rechazar por azar, y ahora se recorre solo la imagen principal.

**Checkpoint**: cada empleado tiene su lista en la base de datos. Todavía no hay pantalla.

---

## Phase 3: User Story 1 - RH consulta el expediente (Priority: P1) 🎯 MVP

**Goal**: abrir el expediente, ver y descargar documentos, y volver al directorio donde se dejó.

**Independent Test**: con `rh`, ver un PDF y una imagen de un empleado de prueba, descargar uno y salir; con `jefe`
y `empleado`, no hay botón y las direcciones responden 403.

- [X] T709 [P] [US1] Tests RED en `apps/accounts/tests/test_commands.py` y expedientes ficticios en `apps/accounts/management/commands/seed_dev.py`: completos, a medias (con PDF, JPG y versión anterior), vacíos, uno con equipos asignados y uno dado de baja con archivos. Como el resto de `seed_dev`, escribe sin los servicios, con los archivos de `samples.py` (T707). Repetirlo no duplica solicitudes ni archivos. Mismo commit: `docs/ARQUITECTURA.md` §9.4 (FR-038)
  - Resultado (2027-01-01): `seed_dev` deja expedientes completos (Adriana Cantú, Alberto Garza), a medias (Ana María López), con equipos (Carlos Eduardo Ramírez), de baja con archivos (Ximena Alvarado), sin nada solicitado (Marcela Osuna) y pendientes (los demás). Repetirlo no duplica ni repone lo eliminado.
- [X] T710 [P] [US1] Tests RED en `apps/documents/tests/test_selectors.py` (nuevo) y lecturas en `apps/documents/selectors.py`: la lista de un empleado por pestaña, con búsqueda sin acentos y filtro de estado, en el orden del catálogo; y una solicitud por su `id`, solo si está vigente. Casos: desmarcada y de tipo retirado no salen; "acta" y "ACTA"; una consulta con 1 y con 27 renglones (FR-003, FR-004, FR-022)
  - Resultado (2027-01-01): lista por pestaña en una consulta y solicitud vigente de un empleado visible.
- [X] T711 [US1] Tests RED en `apps/documents/tests/test_record.py` (nuevo) y pantalla en `GET /expedientes/<empleado>/`: vista, `expediente.html` y `_lista.html`, con los parámetros de [data-model.md](data-model.md#parámetros-de-las-direcciones), pestañas, filtros con HTMX que solo reemplazan la lista, textos de lista vacía y sin resultados, y estilos en `static/css/app.css` (research R9). Casos: escenarios 1, 5 y 9; valores inválidos ignorados; un dado de baja se abre con `rh` y da 404 a quien no puede verlo; `jefe` y `empleado`, 403, también en el propio; consultas constantes (FR-001 a FR-004, FR-040)
  - Resultado (2027-01-01): pestañas, búsqueda y estado con HTMX, y también sin JavaScript. Las rutas se escribieron con sus pruebas; el rojo se comprobó vaciándolas.
- [X] T712 [US1] Tests RED en `apps/documents/tests/test_delivery.py` (nuevo) y entrega de archivos: rutas `ver` y `descargar`, y en `apps/documents/services.py` el registro de la descarga antes de entregar (research R7, R8 y R14). Mismo commit: `documents.download` en `docs/PERMISOS.md` §10. Casos: tipo de contenido, `inline` o `attachment`, `nosniff`, `no-store` y nombre "Copia INE - 1024.pdf"; `X-Frame-Options: SAMEORIGIN` solo en `ver`; `ver` no registra y `descargar` registra una vez; si falla la auditoría, no se entrega; archivo perdido en el disco, aviso y 404; solicitud desmarcada o retirada, 404; sin sesión, a la pantalla de acceso; `jefe` y `empleado`, 403 en las dos, también con lo propio; la versión anterior no tiene dirección (FR-007, FR-013, FR-039, FR-041, FR-042; SC-005, SC-006)
  - Resultado (2027-01-01): permiso, archivo, registro y entrega, en ese orden. `SAMEORIGIN` va solo en la entrega correcta de `ver`, no en sus errores. `descargar` solo admite GET, para que un HEAD no registre.
- [X] T713 [US1] Tests RED en `apps/documents/tests/test_viewer.py` (nuevo) y visor en `GET /expedientes/documentos/<id>/`: `_visor.html` con PDF en `<object>` y su texto alterno, imagen en `<img>`, pendiente y nada elegido; al elegir, el renglón queda con `aria-current="true"` sin perder la posición de la lista; al filtrar o cambiar de pestaña, el visor no se reemplaza y el renglón sigue marcado. Sin HTMX redirige al expediente con ese documento. Botones "Eliminar" y "Subir nuevo" todavía no aparecen: llegan en T720 y T721 (FR-005, FR-006; escenarios 2 a 4, 6 y 7)
  - Resultado (2027-01-01): PDF (ajustado al ancho), imagen, pendiente, nada elegido y archivo perdido en el disco. La lista no se mueve, el foco se queda en el renglón y recargar conserva lo que se veía.
- [X] T714 [US1] Zoom de imágenes en `static/js/records.js` (nuevo), cargado con un bloque de scripts en `templates/base.html` (research R8). Sin pruebas automáticas de JavaScript en el proyecto: guion de ego-browser que primero falla y luego pasa: de 50 % a 200 % en pasos de 25, el resto de la pantalla no cambia de tamaño y con un PDF no hay barra (FR-006)
  - Resultado (2027-01-01): guion de ego-browser: 5 comprobaciones en rojo sin el archivo y 19 en verde con él. En pantallas angostas, al elegir un documento se baja al visor.
- [X] T715 [US1] Tests RED en `apps/employees/tests/test_directory.py` y `apps/documents/tests/test_record.py`, y "Ver expediente" activo en `apps/employees/templates/employees/_tarjeta.html`, con `volver`; "Salir" reconstruye la dirección con `DirectoryFilterForm` (research R9) y `templates/partials/_sidebar.html` marca "Empleados/Usuarios" también en el expediente. Casos: vuelve con búsqueda, filtros, tamaño y página; `volver` con otra dirección o basura lleva al directorio sin filtros. Mismo commit: nota en FR-026 de `specs/005-empleados/spec.md` (FR-001, FR-008; escenarios 1 y 8)
  - Resultado (2027-01-01): `volver` se rehace con el formulario del directorio: solo pasan filtros válidos, nunca otra dirección, y no crece al arrastrarlo. Recorrido en el navegador con `rh`, `jefe` y `empleado`.
- [X] T716 [US1] Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de T711 a T715 contra FR-001, FR-007, FR-008, FR-013 y FR-039 a FR-042: quién puede llegar a un archivo y qué queda registrado. Los hallazgos se corrigen antes de la fase 4
  - Resultado (2027-01-01): sin hallazgos graves ni medios: 13 cuentas contra todas las rutas sin discrepancias, un registro exacto por descarga, y el directorio con las mismas consultas que antes. Corregido: la dirección ya no queda en la del visor si falla al elegir, y `seed_dev` ya no anuncia vacío un expediente que no lo está. Se acepta que, con un alcance de departamento dado a mano, 403 y 404 distingan qué solicitudes existen: no muestra de quién son.
- [X] T717 [US1] Verificación visual con `ui-verifier` contra `design/mockups/007-expedientes/expediente.html` (criterios 1 a 4, 6 y 7), a 1920×1080, 1366×768 y 390 px. Comprobar que el PDF se ve dentro de la página. Capturas `expediente-*.png` en `specs/007-expedientes/capturas/`. Con esto, `design/mockups/README.md` ("Pantallas sin boceto") apunta "Detalle" a esta pantalla
  - Resultado (2027-01-01): criterios 1 a 4, 6 y 7 cumplidos; medidas del boceto exactas a 1920×1080. Corregido: el visor quedaba en 128 px con ventanas de 992 a 1279 px (ahora ceden la lista y el visor en proporción), anchos de los filtros, flecha del filtro de estado, alto del encabezado en un pendiente y ancho del zoom. El PDF se ve dentro de la página.

**Checkpoint**: el expediente se consulta con seguridad. No escribe nada, salvo la auditoría.

---

## Phase 4: User Story 2 - RH sube, reemplaza y elimina documentos (Priority: P1) ⚠️ riesgo (e)

**Goal**: llenar el expediente, con una versión anterior guardada.

**Independent Test**: con `rh`, subir, reemplazar dos veces y eliminar un documento; queda pendiente y con una sola
versión anterior.

Vale para T718 y T719: `require(actor, "documents.manage", employee)` con la fila bloqueada, una sola transacción y
la comprobación de que los archivos en disco son exactamente los que señala la base, también tras cada fallo
provocado (permiso, auditoría, base de datos). Los borrados se ejecutan en la prueba con
`django_capture_on_commit_callbacks(execute=True)` (research R5). Cada una agrega sus acciones a `docs/PERMISOS.md`
§10 en el mismo commit.

- [X] T718 [US2] Tests RED en `apps/documents/tests/test_services.py` (nuevo) y `store_file` en `apps/documents/services.py`: subir y reemplazar según la tabla de research R4, con la versión a la vista. Casos: cadena A, B, C; después de eliminar; versión distinta, no guarda; desmarcada mientras tanto, guarda sin perder el archivo; registro exacto de data-model, sin el nombre original (FR-010, FR-011, FR-014, FR-041; SC-007; escenarios 1, 2, 4 y 5)
  - Resultado (2027-01-01): `store_file` y `files_discarded_on_failure`, que borra lo recién escrito si falla la operación o la transacción mayor que la envuelva (T724 y T741 deben usarlo). Probado con la cadena A, B, C, con cada fallo provocado y quitando cada protección: las pruebas lo detectan.
- [X] T719 [US2] Tests RED en `apps/documents/tests/test_services.py` y `apps/documents/tests/test_concurrency.py` (nuevo), y `delete_file` en `apps/documents/services.py`. Concurrencia contra MySQL: dos reemplazos a la vez, reemplazo y eliminación, y subida y desmarcado (FR-012, FR-014, FR-041; SC-007)
  - Resultado (2027-01-01): `delete_file` y nueve casos de concurrencia en MySQL con dos conexiones (dos reemplazos, doble envío, reemplazo con eliminación y subida con desmarcado), diez corridas seguidas sin interbloqueos. Si el documento se desmarcó o retiró mientras tanto, eliminar se niega con el aviso de que cambió: no se pierde nada.
- [X] T720 [US2] Tests RED en `apps/documents/tests/test_upload.py` (nuevo) y ventana de subir: `UploadForm` en `apps/documents/forms.py`, ruta `subir`, `_subir.html` (con `hx-encoding="multipart/form-data"`, que la prueba comprueba) y el botón "Subir nuevo" solo con `documents.manage`. Al guardar se cierra, avisa y el visor y la lista se actualizan con `documents-changed`. Casos: cada mensaje de error con la ventana abierta; GET sin HTMX; `jefe` y `empleado`, 403 con su `DENY`; con `documents.view` sin `documents.manage`, no hay botones; doble envío (FR-009, FR-010, FR-014; escenarios 1, 4, 5 y 6)
  - Resultado (2027-01-01): ventana de subir, con el aviso de lo que pasa con las versiones. Un envío con la ventana ya abierta se guarda aunque el documento se haya desmarcado. La dirección del archivo lleva `v`: sin él, al reemplazar una imagen se seguía viendo la anterior. Doble clic, conflicto entre dos pestañas y cancelar a medias, probados en el navegador.
- [X] T721 [US2] Tests RED en `apps/documents/tests/test_delete.py` (nuevo) y ventana de eliminar: ruta `eliminar` y `_eliminar.html`, con las consecuencias de data-model según haya o no versión anterior; "Descargar" y "Eliminar" deshabilitados en un pendiente. Casos: escenario 3; permiso como en T720; archivo cambiado con la ventana abierta (FR-009, FR-012, FR-014)
  - Resultado (2027-01-01): ventana de eliminar y botón entre "Descargar" y "Subir nuevo". En un pendiente se apaga con `aria-disabled`, para que el foco pueda volver a él después de eliminar. Si el archivo se perdió en el disco, se puede eliminar.
- [X] T722 [US2] Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de T718 a T721 contra FR-009 a FR-014 y FR-041: pérdida de archivos, archivos sueltos y carreras. Los hallazgos se corrigen antes de la fase 5
  - Resultado (2027-01-01): sin pérdidas de archivos ni interbloqueos en 6550 pasos al azar con fallos provocados y 120 repeticiones de cada par concurrente. Corregido un hallazgo medio: con el visor atrasado, la ventana actuaba sobre un archivo que la persona no había visto y borraba el que sí veía; ahora avisa. Corregido también un archivo suelto si MySQL deshace la transacción entera dentro de otra mayor.
- [X] T723 [US2] Verificación visual con `ui-verifier`: criterio 5 y las ventanas de subir y eliminar contra `specs/005-empleados/capturas/ventana-alta.png` y `ventana-baja.png`. Capturas `ventana-subir*.png` y `ventana-eliminar.png` en `specs/007-expedientes/capturas/`
  - Resultado (2027-01-01): criterio 5 cumplido; los tres botones y las dos ventanas miden lo mismo que el boceto y las de la 005, y nada se encima a 1920, 1366, 1024 ni 390 px. Corregido: el botón del campo de archivo usa el estilo del proyecto y la etiqueta lleva la marca de obligatorio. Capturas del expediente repetidas con los tres botones.

**Checkpoint**: producto mínimo completo: el expediente se consulta y se llena.

---

## Phase 5: User Story 3 - RH registra a un empleado en tres pasos (Priority: P2) ⚠️ riesgo (g)

**Goal**: elegir en el alta y en la edición qué documentos y equipos tiene cada persona.

**Independent Test**: con `rh`, registrar a alguien con dos documentos desmarcados y una laptop, y ver su expediente;
desmarcar y volver a marcar uno con archivo.

- [ ] T724 [US3] Tests RED en `apps/documents/tests/test_employee_record.py` (nuevo) y `save_employee_record` en `apps/documents/services.py`, que envuelve a `save_employee` sin cambiarlo (research R11). Casos: alta con selección y sin ella (marcados de inicio); edición que solo escribe diferencias; desmarcar y volver a marcar conserva el archivo; lo retirado del catálogo no se toca; sin `documents.manage`, una selección enviada se niega; número repetido da su error de campo y no deja solicitudes; si falla la auditoría, no queda nada; la transacción va dentro de `files_discarded_on_failure()` (T718); `documents.request` con agregados y quitados, también en `docs/PERMISOS.md` §10 (FR-018, FR-020, FR-021, FR-041)
- [ ] T725 [US3] Tests RED en `apps/employees/tests/test_admin.py` y `EmployeeAdmin.save_model` en `apps/employees/admin.py` con `save_employee_record`: quien se registra en la consola recibe los documentos marcados de inicio; editar ahí no cambia lo solicitado (FR-037)
- [ ] T726 [US3] Tests RED en `apps/employees/tests/test_steps.py` (nuevo) y ajuste de los tests de la ventana de la 005, y los tres pasos en el servidor: `RequestsForm` en `apps/documents/forms.py`, vistas `create` y `update` de `apps/employees/views.py` con `paso=1` que solo valida, y plantillas `_formulario.html` y `_datos.html` de `apps/employees/templates/employees/`, con el destino, la codificación y el evento de research R10. Casos: escenarios 1 a 3, 5, 7 y 8; `paso=1` no escribe nada; la respuesta con errores trae solo `#employee-data` y el paso 1, sin casillas ni campo de foto; la validación y la auditoría de la 005 siguen iguales; sin `documents.manage`, un solo paso que guarda. Mismo commit: notas en FR-011 y FR-012 de `specs/005-empleados/spec.md` (FR-015 a FR-019, FR-021)
- [ ] T727 [US3] Pasos en `static/js/records.js`: mostrar el paso que indica `employee-step`, "Anterior", contador "N de M seleccionados" y foco en el primer error o en el título del paso; el bloque de scripts se carga también en el directorio; estilos en `static/css/app.css`. Guion de ego-browser en rojo y luego en verde: escenarios 1 a 4, 6 y 8, con teclado y con la ventana cerrada a medias (FR-016, FR-017, FR-019)
- [ ] T728 [US3] Prueba de concurrencia contra MySQL en `apps/documents/tests/test_concurrency.py`: dos altas con el mismo número a la vez, y edición de lo solicitado mientras se sube un archivo; corregir lo que falle (FR-018, FR-020)
- [ ] T729 [US3] Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de T724 a T728 contra FR-015 a FR-021 y FR-037, y comprobación de que el alta y la edición de la 005 conservan reglas, mensajes y auditoría. Los hallazgos se corrigen antes de la fase 6
- [ ] T730 [US3] Verificación visual con `ui-verifier` contra `alta-2-documentos.html` y `alta-3-equipos.html`, y el paso 1 contra `specs/005-empleados/capturas/ventana-alta.png` (criterios 8, sin la foto, y 9). Los tres pasos miden 576 px; nombres largos en dos renglones; en 390 px, una columna. Capturas `alta-*.png` y `edicion-*.png` en `specs/007-expedientes/capturas/`

**Checkpoint**: cada alta deja su expediente listo para llenarse.

---

## Phase 6: User Story 4 - RH encuentra a quién le faltan documentos (Priority: P2)

**Goal**: el filtro "Con pendientes" del directorio.

**Independent Test**: con un empleado completo y otro con un pendiente, aplicar el filtro, subir lo que falta y ver
la lista vacía.

- [ ] T731 [US4] Tests RED en `apps/documents/tests/test_selectors.py` y `only_pending(user, employees)` en `apps/documents/selectors.py` (research R16). Casos: personal o responsiva pendiente; desmarcado y tipo retirado no cuentan; dado de baja no sale; con alcance de departamento, solo los suyos; coincide con lo que muestra cada expediente (FR-022, FR-023; SC-008)
- [ ] T732 [US4] Tests RED en `apps/employees/tests/test_directory_filters.py` y filtro "Documentación" en `apps/employees/forms.py`, `views.py` y `templates/employees/_filtros.html`. Casos: escenarios 1 a 5; se combina, se conserva al paginar y en `volver` (agregarlo también a `BACK_PARAMS` de `apps/employees/forms.py`), y "Limpiar filtros" lo quita; sin permiso no existe y escribirlo no cambia la lista; consultas constantes (FR-023)
- [ ] T733 [US4] Verificación visual con `ui-verifier` del directorio con el filtro nuevo contra `specs/005-empleados/capturas/directorio-rh.png`: la franja no se encima a 1920, 1366 y 390 px; con `empleado`, igual que en la 005. Captura `directorio-pendientes.png` en `specs/007-expedientes/capturas/`

**Checkpoint**: los pendientes se pueden trabajar hasta terminarlos.

---

## Phase 7: User Story 5 - RH genera y guarda responsivas (Priority: P2)

**Goal**: plantilla por tipo de equipo y PDF con los datos del empleado.

**Independent Test**: con una plantilla ficticia, generar la responsiva de dos empleados: cada una con sus datos y
con los campos del equipo en blanco.

- [ ] T734 [US5] Tests RED en `apps/documents/tests/test_responsives.py` (nuevo) y `apps/documents/responsives.py`: leer una plantilla y llenarla según research R13. Casos: los siete campos; faltan algunos; sin distinguir mayúsculas; "Muñoz Peña"; campo repetido; texto largo en tamaño fijo y automático, completo; marca y serie intactas y editables; sin puesto, departamento o sucursal, en blanco; XFA retirado; dañada y con contraseña, rechazadas; sin campos, avisa (FR-025, FR-026, FR-028)
- [ ] T735 [US5] Tests RED en `apps/documents/tests/test_templates.py` (nuevo), y `store_template` en `apps/documents/services.py` con su ventana: ruta `plantilla`, `_subir.html` con el aviso de que vale para todos y botón "Subir plantilla" en el visor de una responsiva. Casos: la nueva sustituye y la anterior se borra del disco; si falla, se conserva la anterior; `documents.manage` de departamento, 403 y sin botón; registro `documents.template`, también en `docs/PERMISOS.md` §10; revertir `0003` se detiene también si hay plantillas (T708) (FR-009, FR-024, FR-025, FR-028, FR-041; escenarios 1, 2, 5 y 7)
- [ ] T736 [US5] Tests RED en `apps/documents/tests/test_templates.py` y "Generar responsiva": ruta `responsiva` y botón, deshabilitado sin plantilla. Casos: escenarios 3, 4, 6 y 7; se entrega como descarga con su nombre; no se guarda ni quita el pendiente; registra una vez `documents.generate`, también en `docs/PERMISOS.md` §10; `jefe` y `empleado`, 403; en un documento personal, 404 (FR-026, FR-027, FR-041; SC-006)
- [ ] T737 [US5] Verificación visual con `ui-verifier` del visor de una responsiva (criterio 5: los cinco botones no se enciman a 1920, 1366 y 390 px) y de la ventana de la plantilla. Abrir en el navegador un PDF generado y comprobar los datos. Capturas `responsiva-*.png` en `specs/007-expedientes/capturas/`

**Checkpoint**: las responsivas salen llenas y se archivan firmadas.

---

## Phase 8: User Story 6 - La foto identifica al empleado (Priority: P3) ⚠️ riesgo (h)

**Goal**: la foto en el directorio, la barra lateral y el primer paso.

**Independent Test**: cargar una foto en el alta, verla con `empleado` en el directorio y en el expediente;
eliminarla y ver la silueta.

- [ ] T738 [US6] Tests RED en `apps/documents/tests/test_files.py` y `test_services.py`, y copia reducida en `apps/documents/files.py`, creada por `store_file` solo en "Foto personal" y guardada en `data-model.md` `StoredFile.thumbnail` (research R12). Casos: 256×256, recortada al centro, girada, sin ubicación ni otros metadatos; PNG con transparencia, sobre blanco; se borra junto con su original; los demás documentos no la tienen; un PNG con sumas correctas pero sin imagen dentro da "El archivo no es un JPG o PNG válido.", no un error 500 (T708) (FR-031)
- [ ] T739 [US6] Tests RED en `apps/documents/tests/test_photo.py` (nuevo) y `GET /expedientes/<empleado>/foto/`. Casos: entrega solo la copia reducida; cualquier persona con sesión la ve de un activo; de un dado de baja, solo RH y TI; pendiente, desmarcada o sin archivo, 404; caché privada de una hora; el original sigue pidiendo `documents.view` (FR-030, FR-031, FR-039; SC-005)
- [ ] T740 [US6] Tests RED en `apps/employees/tests/test_directory.py` y `apps/core/tests/test_layout_auth.py`, y foto en la tarjeta y la barra lateral: `templates/partials/_avatar.html`, `_tarjeta.html`, `_sidebar.html`, `apps/documents/selectors.py` y `apps/documents/context_processors.py`. Casos: una consulta más por página, igual con 6 y con 48 tarjetas; los parciales de HTMX no consultan la barra; cuenta sin empleado, silueta; las tarjetas de la 006 no cambian (FR-030; escenario 3)
- [ ] T741 [US6] Tests RED en `apps/employees/tests/test_steps.py` y `apps/documents/tests/test_employee_record.py`, y bloque "Foto de perfil" en el paso 1 (`_formulario.html`, `RequestsForm`, `save_employee_record`) con vista previa en `static/js/records.js`. Casos: escenarios 1, 2 y 4; la foto se valida en "Siguiente" y se conserva si hay errores; "Cancelar" no deja archivos; eliminarla en la edición actúa al guardar; con "Foto personal" desmarcada se guarda sin verse; foto cambiada por otra persona, avisa; sin `documents.manage` no aparece (FR-018, FR-021, FR-029)
- [ ] T742 [US6] Guion de ego-browser del paso 1 con foto: elegir, ver, provocar un error, corregir y registrar sin volver a elegirla; y verificación visual con `ui-verifier` contra `alta-1-datos.html` (criterios 8 y 10), y directorio y barra lateral con foto. Capturas `alta-foto.png` y `directorio-fotos.png` en `specs/007-expedientes/capturas/`
- [ ] T743 [US6] Revisión independiente (`gentle-ai-verify`, lentes risk y reliability) de T738 a T742 contra FR-018, FR-021 y FR-029 a FR-031: qué puede ver quien no tiene `documents.view`. Los hallazgos se corrigen antes de la fase 9

**Checkpoint**: las personas se reconocen por su foto, y nada más sale del expediente.

---

## Phase 9: User Story 7 - TI administra los catálogos (Priority: P3)

**Goal**: documentos y equipos en `/admin`, y solicitar uno nuevo a todos.

**Independent Test**: con `ti`, agregar "Constancia de vacunación", verla en un alta nueva y no en los expedientes, y
solicitarla a todos.

- [ ] T744 [US7] Tests RED en `apps/documents/tests/test_admin.py` (nuevo), y catálogos en `apps/documents/admin.py` con `save_document_type`, `save_equipment_type` y sus borrados en `apps/documents/services.py`, con el patrón de `apps/org`. Casos: agregar, renombrar, ordenar, retirar y reactivar, con auditoría; [data-model.md](data-model.md) `DocumentType.key` no se edita; "Foto personal" se renombra, pero no se retira ni se borra; lo solicitado alguna vez no se borra, tampoco desde la acción masiva; nombres repetidos; la plantilla no se cambia ahí (ni se ofrece su campo de archivo: falla, porque no tiene dirección; T708); acciones del catálogo en `docs/PERMISOS.md` §10; `rh` no entra (FR-032 a FR-034, FR-041; escenarios 1, 3 y 4)
- [ ] T745 [US7] Tests RED en `apps/documents/tests/test_admin.py` y acción "Solicitar a todos los activos": `request_from_everyone` en `apps/documents/services.py`. Casos: escenario 2; quien lo tenía desmarcado lo recupera con su archivo; los dados de baja no cambian; repetirla informa que ya lo tienen; un documento retirado no se puede solicitar; un registro por documento, `documents.request_all`, también en `docs/PERMISOS.md` §10; 2,000 empleados sin una consulta por cada uno (FR-033, FR-041)

**Checkpoint**: las siete historias funcionan.

---

## Phase 10: Polish & Cross-Cutting Concerns

- [ ] T746 Prueba de acceso de punta a punta en `apps/documents/tests/test_access.py` (nuevo): todas las rutas del plan, GET y POST, con cada cuenta y sin sesión (el recorrido general de `tests/test_routes_private.py` omite las rutas con parámetros), sobre lo propio y lo ajeno; `documents.view` y `documents.manage` de departamento dados desde la consola; los `DENY` exactos. Una ruta nueva de `documents` sin su fila hace fallar la prueba. Primero se corre en la copia de trabajo sin una de las guardas, sin commit, y debe fallar (FR-009, FR-039, FR-040, FR-042; SC-005)
- [ ] T747 [P] Documentos: comprobar que `docs/PERMISOS.md` §10 lista todas las acciones de research R14, y `docs/ARQUITECTURA.md` §5 (catálogos en la consola), §6 (entrega de archivos), §10 (lista "Antes de usar datos reales" del plan) y §11 (rutas del código real)
- [ ] T748 Rendimiento con 2,000 empleados y sus solicitudes según `quickstart.md` §6, en una BD descartable. Las medidas se anotan aquí; si falta un índice, se detiene y se consulta (SC-009)
- [ ] T749 Revisión independiente final (`gentle-ai-verify`, lentes risk y reliability) de lo no revisado (T731 a T736, T744 a T746) y de las correcciones de todas las fases, contra FR-022 a FR-028, FR-032 a FR-034 y FR-041. Los hallazgos se corrigen antes de T750
- [ ] T750 Recorrido completo de `specs/007-expedientes/quickstart.md`, con las migraciones sobre una BD con la 006 y los tiempos de SC-001 a SC-004; ruff y cobertura (`apps/authz` 100 %, resto ≥ 80 %); capturas completas y solo con datos ficticios; estado de la 007 en `CONTEXTO_PROYECTO.md` §4, "Status" de `spec.md` en "Implementada" con su fecha y casillas de este archivo

---

## Dependencies & Execution Order

```text
Fase 1 (T701 → T702) → Fase 2 (T703 → T704 → T705 → T706 → T707 → T708) → US1 (T709 a T717)
  → US2 (T718 a T723) → US3 (T724 a T730) → US4 → US5 → US6 → US7 → Fase 10
```

- **US1** depende de las fases 1 y 2. Se entrega sola: solo lee.
- **US2** depende de US1 (visor y lista). **US4** depende de US2 para completar un pendiente.
- **US3** depende de la fase 2; sus escenarios con archivo necesitan US2.
- **US5** necesita US2 (copia firmada) y US3 (asignar el equipo). **US6** necesita US2 (subir) y US3 (paso 1).
- **US7** depende solo de la fase 2; comprobar el alta nueva necesita US3.
- Dentro de cada historia: tests → selector o servicio → formulario → vista → estilos → revisión → verificación
  visual.

### Parallel Opportunities

- T707 con T704 a T706; T709 y T710 entre sí, después de T708.
- T747 con T746 y T748.
- Las demás comparten `services.py`, `views.py` o `_visor.html`: van en orden.

```text
# Ejemplo, historia 1:
T709  apps/accounts/management/commands/seed_dev.py + test_commands.py
T710  apps/documents/selectors.py + test_selectors.py
```

---

## Implementation Strategy

- **MVP**: fases 1 a 4. RH consulta y llena expedientes con la lista inicial.
- **Entrega incremental**: + US3 (elegir qué se pide) → + US4 (pendientes) → + US5 (responsivas) → + US6 (foto) →
  + US7 (catálogos).
- **Sesiones**: una por fase; al cerrar cada una, casillas marcadas y `engram sync` en el último commit.
- **PR**: dos, con capturas (decisión del usuario, 2026-12-31): el primero, con las fases 1 a 7; el segundo, con las
  fases 8 a 10, en una rama nueva desde `main`. El push y el merge los hace el usuario.

## Notes

- **Todo es local** (decisión del usuario, 2026-12-31): ninguna tarea toca `deploy/`, el `Dockerfile` ni el NAS.
- **Plantillas reales**: las prepara el usuario con los campos de research R13 y se suben desde la intranet; nunca
  al repositorio. El desarrollo no las espera.
- **JavaScript**: sin pruebas automáticas en el proyecto; lo cubren los guiones de T714, T727 y T742.
- Las pruebas de concurrencia (T719 y T728) necesitan MySQL.
- **Límite aceptado**: lo que se guarde con el botón del visor de PDF del navegador no queda registrado (spec,
  Assumptions).
