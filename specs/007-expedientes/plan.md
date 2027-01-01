# Implementation Plan: Expedientes

**Branch**: `007-expedientes` | **Date**: 2026-12-31 | **Spec**: [spec.md](spec.md)

**Input**: `specs/007-expedientes/spec.md`

## Summary

Una app nueva, `apps/documents`, con cuatro tablas: dos catálogos, lo que se solicita a cada empleado y los
archivos. Cada solicitud apunta a lo sumo a un archivo actual y a uno anterior. Los archivos se guardan fuera de
git y sin dirección pública; cada entrega pasa por el permiso. El alta de empleados pasa a tres pasos en un solo
formulario que no guarda nada hasta el final. Las responsivas se llenan con `pypdf` y la foto se reduce con
Pillow. Decisiones en [research.md](research.md); tablas, mensajes y auditoría en
[data-model.md](data-model.md).

**Riesgo alto**: son documentos personales y las guardas que los protegen (ítem 2); se borran archivos que no se
pueden reconstruir (ítem 1); cambia el alta de la 005 (ítem 3); dos personas pueden reemplazar lo mismo a la vez
(ítem 4); hay dependencias y migraciones nuevas (ítem 5). Ver "Verificación y riesgo".

## Technical Context

**Language/Version**: Python 3.13 · Django 5.2 LTS (fijo)
**Primary Dependencies**: Django, HTMX, Bootstrap 5.3 (fijo). Nuevas: **`pypdf`** y **`pillow`**, aprobadas por el usuario el 2026-12-31 (Complexity Tracking)
**Storage**: MySQL 8.4 (fijo). Modelos nuevos: `DocumentType`, `EquipmentType`, `DocumentRequest`, `StoredFile` (→ [data-model.md](data-model.md)); archivos en `private_media/`: **sí**, por primera vez ([R6](research.md))
**Testing**: pytest-django con almacenamiento temporal; `apps/authz` al 100 %, resto ≥ 80 %; concurrencia contra MySQL con dos conexiones; `ui-verifier` al cerrar cada historia con pantalla
**Target Platform**: Docker Compose en NAS (~4 GB RAM) + MySQL en Windows Server (fijo)
**Project Type**: Monolito web Django con plantillas en servidor (fijo)
**Apps afectadas**: `apps/documents` (nueva), `apps/employees`, `apps/authz` (un recurso), `apps/accounts` (`seed_dev`); `templates/`, `static/`, `config/`
**Permisos**: `documents.view`, `documents.manage`, `employees.view` y `employees.manage`, que ya existen. Sin códigos ni roles nuevos
**Constraints**: menos de 1 s con 2,000 empleados y 48 tarjetas (SC-009); las consultas no crecen con las tarjetas ni con los renglones; un archivo nunca se carga entero en memoria al descargarlo; unas 70 líneas de JavaScript propio ([R8, R10](research.md))

**Rutas nuevas** (bajo `/expedientes/`, espacio de nombres `documents`). "Registro" es sobre qué se decide:

| URL | Método | Permiso · registro | Respuesta |
|---|---|---|---|
| `/expedientes/<empleado>/` | GET | `documents.view` · empleado | `expediente.html`; con HTMX, `_lista.html` |
| `/expedientes/<empleado>/foto/` | GET | `employees.view` · empleado visible | copia reducida de la foto; 404 si no hay |
| `/expedientes/documentos/<id>/` | GET | `documents.view` · su empleado | `_visor.html` y la lista |
| `/expedientes/documentos/<id>/ver/` | GET | `documents.view` · su empleado | archivo, para el visor |
| `/expedientes/documentos/<id>/descargar/` | GET | `documents.view` · su empleado | archivo adjunto; registra |
| `/expedientes/documentos/<id>/responsiva/` | GET | `documents.view` · su empleado | PDF lleno adjunto; registra |
| `/expedientes/documentos/<id>/subir/` | GET, POST | `documents.manage` · su empleado | ventana `_subir.html` |
| `/expedientes/documentos/<id>/eliminar/` | GET, POST | `documents.manage` · su empleado | ventana `_eliminar.html` |
| `/expedientes/equipos/<id>/plantilla/` | GET, POST | `documents.manage` · equipo (solo alcance a todos) | ventana `_subir.html` |

Cambian, con la misma dirección y permiso: `/empleados/nuevo/` y `/empleados/<id>/editar/` (tres pasos;
`paso=1` solo valida) y `/empleados/` (filtro "Documentación", fotos y "Ver expediente" activo).

Como en la 005 y la 006: un GET sin HTMX a una ventana o al visor redirige a su pantalla; sin permiso, 403. Una
solicitud desmarcada o de un tipo retirado responde 404, también en sus archivos. Única excepción: el envío de
una ventana de subir que ya estaba abierta se guarda, para no perder el archivo (spec, casos límite). Solo
llega ahí quien tiene `documents.manage` sobre ese empleado, y queda registrado.

## Constitution Check

| Artículo | Resultado |
|---|---|
| I Spec primero | Cumple: spec 007 aprobada. El plan precisa su sección "Permisos" ([R2](research.md)) en el mismo commit. |
| II TDD | Cumple: cada tarea pone su test en rojo antes, por la interfaz pública. Los tests de la 005 que cambian de regla se ajustan primero. Lo que el servidor decide (qué paso, qué errores, qué casillas) se prueba en pytest; el JavaScript, que solo muestra, con un guion de ego-browser en rojo y luego en verde, como en la 006 (T614). |
| III Stack y simplicidad | Cumple con dos dependencias justificadas y aprobadas. JavaScript propio de unas 70 líneas, pedido por FR-006, FR-016, FR-017 y FR-019. |
| IV Permisos | Cumple: `@require_perm` en cada vista, `require()` con el empleado en vistas y servicios, `scope_filter()` en el filtro. La plantilla exige alcance a todos por la puerta única ([R3](research.md)). Revisión independiente obligatoria. |
| V Capas | Cumple: vistas sin `Model.objects`; lecturas en `selectors.py`, escrituras en `services.py`; comprobar archivos y llenar PDF, en módulos propios sin acceso a la petición. |
| VI Interfaz | Cumple: solo `var(--…)`; HTMX según `ARQUITECTURA.md` §9.1; `{% if_can %}` solo oculta. |
| VII Seguridad | Cumple: sin dirección pública, permiso en cada entrega y `X-Frame-Options` relajado solo para el mismo sitio y solo en `/ver/`. El agente no toca la carpeta de archivos: sus pruebas usan una temporal. |
| VIII Auditoría | Cumple: `log_event()` en los servicios; cambio y registro juntos o ninguno; sin registro no hay descarga ([R14](research.md)). Se agregan las acciones a `PERMISOS.md` §10. |
| IX Convenciones | Cumple. |
| X Terminado | Planeado: ruff, cobertura, `ui-verifier` por historia y capturas en `specs/007-expedientes/capturas/`, con archivos ficticios. |

Re-evaluación tras el diseño (fase 1): sin violaciones. Lo añadido se justifica en Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/007-expedientes/
├── spec.md  plan.md  research.md  data-model.md  quickstart.md  tasks.md (siguiente fase)
├── checklists/
└── capturas/            # al cerrar cada historia con pantalla
```

### Source Code (repository root)

```text
apps/documents/    models.py  selectors.py  services.py  forms.py  views.py  urls.py  admin.py
                   files.py (comprobar y reducir)  responsives.py (llenar PDF)  samples.py (datos ficticios)
                   context_processors.py (foto de la barra lateral)
                   migrations/  0001_initial  0002_initial_catalogs  0003_request_defaults
                   templates/documents/  expediente.html  _lista.html  _visor.html  _subir.html  _eliminar.html
                   tests/
apps/employees/    views.py  forms.py (filtro)  admin.py
                   templates/employees/  _formulario.html  _datos.html (nuevo, paso 1)  _filtros.html
                                         _tarjeta.html
apps/authz/        resources.py (equipment_type)  scope_filter.py  tests/
apps/accounts/     management/commands/seed_dev.py
config/            settings/base.py (app, STORAGES, PRIVATE_MEDIA_ROOT, procesador)  urls.py
templates/         base.html (bloque de scripts)  partials/_sidebar.html  partials/_avatar.html (nuevo)
static/            css/app.css  js/records.js (nuevo)
.env.example       PRIVATE_MEDIA_ROOT (lo edita el usuario: el agente no toca `.env*`)
docs/              PERMISOS.md §4, §10, §12   ARQUITECTURA.md §5, §6, §10, §11
```

**Structure Decision**: la de `docs/ARQUITECTURA.md` §3 y §4, que ya reserva `apps/documents`.

## Decisiones de diseño clave

- **El permiso se decide sobre el empleado** ([R2](research.md)): el documento no es un recurso aparte y la
  función que decide los permisos no cambia para él.
- **Dos punteros en lugar de un historial** ([R4](research.md)): es imposible que queden dos actuales o dos
  anteriores.
- **Primero la base de datos, al final el borrado** ([R5](research.md)): un archivo viejo se borra solo cuando el
  cambio ya quedó guardado.
- **El formulario no se reemplaza entero** ([R10](research.md)): así no se pierde la foto elegida cuando hay un
  error.
- **`save_employee` no cambia** ([R11](research.md)): un servicio la envuelve y lo usan la ventana y la consola.
- **Dos direcciones para la foto**: el original, como cualquier documento, con `documents.view`; la copia
  reducida, con `employees.view` ([R12](research.md)).

## Verificación y riesgo

- **Risk: ítems 1 a 5.** Cada parte sensible va en su propio commit: (a) recurso `equipment_type` en
  `apps/authz`; (b) almacenamiento y ajustes; (c) modelos y migraciones; (d) comprobación de
  archivos; (e) servicios de subir, reemplazar y eliminar; (f) entrega de archivos; (g) `save_employee_record` y
  la ventana de tres pasos; (h) foto.
- **Revisión independiente** (constitución, art. IV) de (a), (e), (f), (g) y (h), con las lentes risk y
  reliability.
- **Orden**: (a) a (d) antes de la historia 1, con (f); (e) en la 2; (g) en la 3. Las historias 4 a 7 dependen de
  esas, pero no entre sí.
- **Prueba de acceso**: todas las rutas de la tabla, con `empleado`, `jefe` y sin sesión, sobre el expediente
  propio y el ajeno; y con `documents.manage` de departamento, la plantilla da 403.
- **Prueba de fugas**: la foto pública no lleva ubicación ni es el original; ni la auditoría ni los avisos
  contienen el nombre original del archivo.
- **Prueba de archivos**: después de cada operación, y de cada fallo provocado (permiso, auditoría, base de
  datos), los archivos en disco son exactamente los que la base señala.
- **Concurrencia**, contra MySQL con dos conexiones: dos reemplazos a la vez, reemplazo y eliminación, subida y
  desmarcado, y dos altas con el mismo número y foto.
- **Comportamiento previo**: el alta y la edición de la 005, sus validaciones y su auditoría siguen iguales con
  los tres pasos; también el alta en `/admin`.
- **Migraciones**: ida y vuelta, con empleados activos y de baja. Todo es local por ahora.
- **Rendimiento**: 2,000 empleados con sus 54,000 solicitudes; directorio, "Con pendientes" y expediente.

## Antes de usar datos reales

La 007 se desarrolla y se prueba solo en local (decisión del usuario, 2026-12-31): no cambia `deploy/` ni el
`Dockerfile`. Queda para el día del despliegue:
1. Volumen de archivos en `deploy/compose.yml`, en la ruta de `PRIVATE_MEDIA_ROOT` (sin él se perderían al recrear
   el contenedor), con escritura para el UID 1000, y su respaldo junto con el de
   MySQL; y respaldo de MySQL antes de migrar.
2. Tiempo límite de Gunicorn de 90 s: los 30 s de fábrica pueden cortar una subida de 10 MB.
3. Si hay proxy, que acepte cuerpos de al menos 12 MB (P18).
4. Los tres formatos FO-RSC-18 en PDF, con los campos de [R13](research.md). Los sube RH desde la intranet.

## Complexity Tracking

| Añadido | Por qué hace falta | Alternativa más simple descartada |
|---|---|---|
| `pypdf` | Llenar la plantilla con los datos del empleado (FR-026) | Entregarla en blanco: RH vuelve a escribir todo. Generar el PDF desde cero: no sería el formato de la empresa |
| `pillow` | La foto que ven todos no debe llevar la ubicación ni pesar 2 MB (FR-031); comprobar imágenes (FR-010) | Reducirla en el navegador: el servidor no puede garantizarlo. Mostrar el original: lento y expone dónde se tomó |
| `records.js`, unas 70 líneas | Tres pasos sin perder la foto elegida, contador al marcar y zoom | Recargar en cada paso: el navegador olvida el archivo |
| `owner_field` puede ser `None` | Una plantilla es de todos: solo el alcance a todos la cambia (FR-025) | Comparar el alcance en la vista: rompe la puerta única |
| Servicio que envuelve a `save_employee` | Empleado, lista y foto se guardan juntos, también desde `/admin` (FR-018, FR-037) | Una señal: esconde la escritura y su auditoría |
