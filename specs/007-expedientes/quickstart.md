# Quickstart: validar la 007

Guía de comprobación. Estados, mensajes y parámetros en [data-model.md](data-model.md); decisiones en
[research.md](research.md).

## Prerrequisitos

- Rama `007-expedientes`, `uv sync` (instala `pypdf` y `pillow`) y MySQL local con
  `docker compose -f compose.dev.yml up -d`.
- Opcional: `PRIVATE_MEDIA_ROOT` para guardar los archivos en otra carpeta. El agente siempre usa una temporal.

## 1. Pruebas automáticas

```bash
uv run pytest -q -x --tb=short apps/documents apps/employees apps/authz
uv run pytest -q -o addopts= --cov=apps/authz --cov-fail-under=100 apps/authz tests
uv run pytest -q --cov
```

Esperado: verde; `apps/authz` al 100 % y el resto ≥ 80 %. Las de concurrencia necesitan MySQL. Ninguna escribe en
la carpeta real de archivos.

## 2. Migraciones

| Antes de `migrate` | Después |
|---|---|
| empleados registrados con la 006 | cada uno con 23 documentos solicitados y ninguna responsiva |
| sin empleados | catálogos cargados: 27 documentos y 3 equipos |
| `migrate` otra vez | igual, sin duplicar |

`migrate documents zero` lo deshace si nadie ha subido archivos; si los hay, se detiene sin borrar nada.

## 3. Datos de prueba

```bash
uv run python manage.py migrate
uv run python manage.py seed_dev
uv run python manage.py seed_dev     # otra vez: no duplica
uv run python manage.py runserver
```

Esperado: expedientes completos, a medias y vacíos, algunas fotos y una plantilla de laptop, todo ficticio.

## 4. Recorrido por historia

Cuentas `ti`, `rh`, `jefe` y `empleado` de `seed_dev`.

1. **Consultar** (`rh`): desde la página 2 del directorio con un filtro, "Ver expediente"; abrir un PDF y una
   imagen; acercar la imagen; cambiar a "Responsivas" y comprobar que el documento sigue abierto; buscar "acta";
   "Descargar"; "Salir" vuelve a la página 2 con el filtro. Con `jefe` y `empleado`, no hay botón y las
   direcciones del expediente y del archivo dan 403, también las propias.
2. **Subir** (`rh`): subir un PDF a un pendiente, reemplazarlo dos veces y eliminarlo. Probar un `.txt`
   renombrado a `.pdf`, uno de 11 MB y uno vacío: cada uno con su mensaje. Con el mismo documento abierto en dos
   ventanas, reemplazarlo en una y eliminarlo en la otra: la segunda avisa y no guarda.
3. **Alta** (`rh`): "Siguiente" con errores no avanza. Elegir una foto, desmarcar dos documentos, ir y volver:
   todo sigue ahí. "Cancelar" no deja nada. Repetir y registrar con una laptop: el expediente muestra 21
   documentos pendientes y "FO-RSC-18 - laptop" (con foto, 20). En la edición, desmarcar y volver a marcar uno con archivo.
4. **Pendientes** (`rh`): "Con pendientes" con una sucursal; completar a alguien con un solo pendiente; "Salir"
   y ver que ya no está. `empleado` no tiene el filtro, y `?documentacion=pendientes` no cambia su lista.
5. **Responsiva** (`rh`): generar la de una laptop y abrirla en otro lector de PDF: datos llenos, con acentos, y
   marca y serie editables. Subir la copia firmada quita el pendiente. Subir como plantilla un PDF sin campos:
   avisa. Uno con contraseña: lo rechaza y conserva la anterior.
6. **Foto**: cargarla en la edición y verla con `empleado` en el directorio. Entrar como esa persona y verla en
   la barra lateral. Descargar la imagen del directorio: mide 256×256 y no trae ubicación. Eliminarla desde el
   expediente: regresa la silueta.
7. **Catálogos** (`ti`, en `/admin`): agregar "Constancia de vacunación" marcada de inicio: aparece en un alta
   nueva y no en los expedientes. "Solicitar a todos los activos" dice a cuántos y aparece en todos. Retirarla la
   quita sin borrar archivos. "Foto personal" no se puede retirar ni borrar.

## 5. Auditoría

En `/admin` → Bitácora: cada acción del recorrido deja un registro, con el empleado y el documento. Abrir un
expediente o ver un documento no deja ninguno. Ninguno contiene el nombre original de un archivo.

## 6. Rendimiento (SC-009)

Con 2,000 empleados y sus solicitudes: abrir el directorio con 48 tarjetas, aplicar "Con pendientes" y abrir un
expediente, cada uno en menos de 1 segundo.

## 7. Verificación visual

`ui-verifier` al cerrar las historias 1 a 6, con las secciones 007 de `design/mockups/README.md` y los criterios
visuales de la spec. Capturas en `specs/007-expedientes/capturas/`, solo con datos ficticios.
