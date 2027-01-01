# Data Model: Expedientes (007)

Cuatro tablas nuevas en `apps/documents`. `Employee` no cambia. Decisiones en [research.md](research.md).

```text
Employee 1 ──── * DocumentRequest * ──── 0..1 DocumentType    (documento personal)
                        │        * ──── 0..1 EquipmentType    (responsiva)
                        ├── 0..1 current_file  ─┐
                        └── 0..1 previous_file ─┴─ StoredFile
```

## DocumentType — `document_types`

| Campo | Tipo | Reglas |
|---|---|---|
| `name` | texto 120 | obligatorio; único sin distinguir mayúsculas |
| `position` | entero ≥ 0 | orden en la lista; después, por nombre |
| `checked_by_default` | sí/no | viene marcado en el alta |
| `is_active` | sí/no | retirado: no se ofrece ni se ve |
| `key` | texto 20, único, opcional | solo `photo`; no se edita en la consola |

El que tiene `key="photo"` no se borra ni se retira (FR-034). Borrar: solo sin solicitudes (FR-032).

## EquipmentType — `equipment_types`

| Campo | Tipo | Reglas |
|---|---|---|
| `name` | texto 60 | el que se elige en el alta; único sin distinguir mayúsculas |
| `responsive_name` | texto 120 | el de su responsiva; único sin distinguir mayúsculas |
| `position`, `is_active` | | como en `DocumentType` |
| `template` | archivo privado, opcional | PDF; solo se cambia desde el expediente |
| `template_uploaded_at`, `template_uploaded_by` | | de la plantilla actual |

## DocumentRequest — `document_requests`

| Campo | Tipo | Reglas |
|---|---|---|
| `employee` | → Employee | PROTECT |
| `document_type` | → DocumentType, opcional | PROTECT |
| `equipment_type` | → EquipmentType, opcional | PROTECT |
| `is_requested` | sí/no | desmarcado: no se ve ni cuenta, y conserva sus archivos |
| `current_file` | uno a uno → StoredFile, opcional | PROTECT |
| `previous_file` | uno a uno → StoredFile, opcional | PROTECT |

- Restricciones: exactamente uno de `document_type` y `equipment_type`; el actual y el anterior nunca son el
  mismo archivo.
- Únicos: (`employee`, `document_type`) y (`employee`, `equipment_type`). MySQL admite varios vacíos.
- Índice: (`employee`, `is_requested`).
- **Vigente** = `is_requested` y su tipo `is_active`. **Pendiente** = vigente y sin `current_file`.

## StoredFile — `stored_files`

| Campo | Tipo | Reglas |
|---|---|---|
| `file` | archivo privado | nombre en disco con UUID |
| `thumbnail` | archivo privado, opcional | solo en la foto: 256×256, JPG, sin metadatos |
| `format` | `PDF`, `JPG` o `PNG` | sale del contenido |
| `size` | bytes | |
| `uploaded_by` | → User, SET_NULL | |
| `uploaded_at` | fecha y hora | la que se muestra, en hora local |

No se modifica: se crea y se borra. No guarda el nombre original.

## Estados de un documento en el expediente

| Estado | Condición | Lista | Acciones |
|---|---|---|---|
| No se ve | no vigente | — | — |
| Pendiente | vigente, sin actual | "Pendiente de subir" | Subir nuevo |
| Subido | vigente, con actual | "PDF • 05/01/2027" | Descargar, Eliminar, Subir nuevo |

En una responsiva, además y en los dos estados visibles: "Generar responsiva" (si hay plantilla) y "Subir
plantilla". El paso entre estados y qué archivo se borra está en [R4](research.md).

## Validaciones y mensajes

| Dónde | Mensaje |
|---|---|
| Sin archivo | "Seleccione un archivo." |
| Documento de más de 10 MB | "El archivo pesa más de 10 MB." |
| Foto de más de 2 MB | "La foto pesa más de 2 MB." |
| Archivo vacío | "El archivo está vacío." |
| Formato de un documento | "Solo se aceptan archivos PDF, JPG o PNG." |
| Formato de la foto | "Solo se aceptan fotos JPG o PNG." |
| El contenido no corresponde | "El archivo no es un PDF, JPG o PNG válido." (en la foto, "El archivo no es un JPG o PNG válido.") |
| Imagen de más de 50 megapíxeles | "La imagen es demasiado grande. Redúzcala e inténtelo de nuevo." |
| Plantilla que no es PDF | "La plantilla debe ser un PDF." |
| Plantilla con contraseña | "La plantilla tiene contraseña. Quítela e inténtelo de nuevo." |
| Plantilla dañada | "No se pudo leer la plantilla." |
| Archivo cambiado mientras tanto | "Este documento cambió mientras lo tenía abierto. No se guardó nada: revise el actual y vuelva a intentarlo." |
| Archivo perdido en el disco | "El archivo no está disponible. Avise a TI." |

| Aviso | Mensaje |
|---|---|
| Al subir o reemplazar | "Documento guardado." |
| Al eliminar | "Documento eliminado." |
| Plantilla guardada | "Plantilla guardada." |
| Plantilla sin campos reconocidos | "Plantilla guardada, pero no tiene campos que el sistema reconozca: se descargará sin llenar." |
| "Solicitar a todos los activos" | "'Constancia de vacunación' se solicitó a 150 empleados." (o "1 empleado"; "Todos los empleados activos ya lo tienen solicitado.") |

| Texto en pantalla | |
|---|---|
| Visor sin selección | "Seleccione un documento de la lista." |
| Visor de un pendiente | "Este documento está pendiente de subir." |
| Lista sin nada solicitado | "No hay documentos solicitados." o "No hay equipos asignados." |
| Lista sin resultados | "No se encontraron documentos con esos filtros." |
| Sin plantilla (`title` y texto oculto) | "Falta subir la plantilla de este equipo." |
| PDF que el navegador no muestra | "Este navegador no puede mostrar el PDF." con el enlace "Descargar" |

**Ventana de eliminar**: título "Eliminar Documento"; pregunta "¿Eliminar "Copia INE" de Ana López (1024)?".
Consecuencias: "Quedará como pendiente de subir."; "El archivo actual se guardará como versión anterior."; solo
si ya había una, "La versión anterior que estaba guardada se borrará definitivamente.".

**Ventana de la plantilla**: "Se usará para todos los empleados con este equipo."; si ya había una, "La
plantilla actual se sustituirá.".

## Parámetros de las direcciones

| Dirección | Parámetro | Valores |
|---|---|---|
| Expediente | `lista` | `personales` (inicial), `responsivas` |
| | `q` | texto, hasta 100 |
| | `estado` | vacío, `subido`, `pendiente` |
| | `documento` | solicitud abierta |
| | `volver` | filtros del directorio |
| Directorio | `documentacion` | vacío, `pendientes`; solo con `documents.view` |
| Ver documento y foto | `v` | archivo; solo sirve para la caché |

Un valor inválido se ignora, como en la 005.

## Auditoría

`entity` y `entity_id` identifican la solicitud (`document`), el equipo (`equipmenttype`), el documento del catálogo
(`documenttype`) o el empleado (`employee`). Los dos del catálogo van sin guion, como los escribe ya el registro de
las negaciones.

| Acción | `entity` | `data` |
|---|---|---|
| `documents.upload`, `documents.replace` | `document` | empleado, documento, formato, tamaño |
| `documents.delete`, `documents.download` | `document` | empleado, documento, formato |
| `documents.generate` | `document` | empleado, documento |
| `documents.template` | `equipmenttype` | equipo, tamaño, campos reconocidos |
| `documents.request` | `employee` | agregados y quitados, por nombre; solo si hubo cambios |
| `documents.request_all` | `documenttype` | documento y a cuántos |
| `document_types.*`, `equipment_types.*` | | valores, o anterior y nuevo |

En un alta, además de `employees.create` quedan `documents.request` y, con foto, `documents.upload`.

## Datos iniciales

- `0002_initial_catalogs`: los 27 documentos de FR-035, en ese orden, y los 3 equipos de FR-036.
- `0003_request_defaults`: una solicitud por cada empleado, activo o no, y documento marcado de inicio.

Las dos son idempotentes. La reversa de `0003` borra solo las solicitudes que nunca tuvieron archivo; si alguna
lo tuvo, se detiene sin borrar nada.
