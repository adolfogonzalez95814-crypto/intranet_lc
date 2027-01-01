# Arquitectura — Intranet LC

> Fuente de verdad técnica del proyecto (rango: debajo de la constitución, al nivel de `docs/PERMISOS.md`; ver `AGENTS.md` § "Documentos y jerarquía").
> Si el código y este documento difieren, se corrige uno de los dos en el mismo commit.

---

## 1. Resumen

Monolito Django que sirve HTML renderizado en el servidor, con HTMX para actualizar partes de la página. Un solo lenguaje (Python), un solo proyecto, sin frontend separado ni API intermedia.

| Necesidad | Solución |
|---|---|
| Lenguaje | Python 3.13 |
| Backend + frontend | Django 5.2 LTS (soporte hasta abril 2028), plantillas en servidor |
| Interactividad | HTMX (un archivo JS, sin compilación) |
| CSS | Bootstrap 5.3 (sin compilación) + tokens CSS propios para temas |
| Base de datos | MySQL 8.4 LTS, en servidor separado |
| Sesiones | En MySQL (backend `db` de Django). Sin Redis |
| Archivos subidos | `private_media/`, servidos solo por una vista con permiso |
| Contraseñas | PBKDF2 (por defecto en Django) |
| Tests / lint | `pytest-django` / `ruff` (solo desarrollo) |
| Gestor de Python y dependencias | `uv` |
| IA (fase futura) | Módulo `apps/ai` en el mismo proyecto; modelos vía API externa (el NAS no tiene RAM para modelos locales) |

**Cuándo reconsiderar:** si piden app móvil o API para terceros → Django REST Framework sobre los mismos `services`.

---

## 2. Infraestructura

```
 Usuarios ──HTTPS──► NAS (Docker Compose)                      SERVIDOR BD (Windows Server)
                     [nginx o proxy del NAS] (443)             MySQL 8.4 (3306)
                       └─► [app] Gunicorn + Django ──(3306)──► base: intranet
                     private_media/ (carpeta compartida        usuario: intranet@<IP NAS>
                                     montada como volumen)
```

- Red interna detrás del firewall WatchGuard; **no se expone a internet**.
- **NAS (~4 GB de RAM, compartida con su sistema y con otro proyecto):**
  - Gunicorn con 2 workers.
  - `mem_limit` en el contenedor de la app (≈512 MB).
  - HTTPS con el proxy inverso del NAS si existe; si no, Nginx alpine.
  - Plantilla de `compose.yml`/`Dockerfile`: la del proyecto que ya corre en el NAS.
- **MySQL (Windows Server):**
  - Escucha solo en IP privada; firewall: 3306 solo desde la IP del NAS.
  - Usuario dedicado (no root) con privilegios solo sobre `intranet`.
  - `utf8mb4` / `utf8mb4_0900_ai_ci`, `sql_mode` estricto.
  - Tablas de zona horaria cargadas (en Windows: importar el SQL de zonas horarias de MySQL; `mysql_tzinfo_to_sql` no existe) porque `USE_TZ = True`.
- **Django ↔ MySQL:** `CONN_MAX_AGE = 60`, `CONN_HEALTH_CHECKS = True` (menor que `wait_timeout` de MySQL). TLS entre servidores opcional si están en la misma LAN.
- **Respaldos:** BD (servidor BD) + `private_media/` (herramientas del NAS), restaurables juntos.
- **Configuración por entorno:** todo sale de variables de entorno (`.env`, nunca en git). `.env.example` documenta las variables.

### Desarrollo local

- Windows con Git Bash (Pi lo usa) y, más adelante, macOS. Los comandos se corren con `uv run ...` (sin `Makefile`).
- MySQL local en Docker Desktop (`compose.dev.yml`), y la misma imagen de la app para probar antes de desplegar.

---

## 3. Estructura de carpetas

```
intranet/
├── AGENTS.md                   # instrucciones para el agente (se carga en cada sesión)
├── CONTEXTO_PROYECTO.md        # decisiones, pendientes e historial
├── README.md
├── manage.py
├── pyproject.toml  uv.lock     # dependencias (uv)
├── .env.example
├── Dockerfile                  # imagen de la app (Python 3.13 + Gunicorn)
├── compose.dev.yml             # MySQL local para desarrollo
├── .pi/                        # prompts de spec-kit, agents/ui-verifier.md, permissions.json, gentle-ai/profile.json
├── .githooks/                  # pre-commit (ruff) y commit-msg (Conventional Commits)
├── .specify/                   # spec-kit: constitución, scripts sh y templates/overrides/ (plantillas de spec, plan y tareas del proyecto)
├── .engram/                    # memoria compartida entre equipos (sin prompts)
├── specs/NNN-nombre/           # spec.md, plan.md, tasks.md, research.md, data-model.md, capturas/
├── docs/
│   ├── ARQUITECTURA.md
│   └── PERMISOS.md
├── design/
│   ├── tokens.md               # tokens elegidos (Enterprise Governance) → static/css/tokens.css
│   ├── sistema-diseno.md       # sistema de diseño completo de Stitch
│   └── mockups/                # README.md (diferencias que mandan) + NNN-spec/*.png|html
├── config/
│   ├── settings/ base.py dev.py prod.py
│   └── urls.py  wsgi.py
├── apps/
│   ├── core/          # layout, temas, utilidades, páginas de error
│   ├── accounts/      # User, login, logout, cambio de contraseña, consola de TI
│   ├── org/           # Department, Branch (sucursal)
│   ├── employees/     # Employee (registro del empleado: email = correo de acceso, phone, birth_date, branch)
│   ├── authz/         # permisos (implementa docs/PERMISOS.md)
│   ├── audit/         # AuditLog + log_event()
│   ├── documents/     # documentos electrónicos
│   └── vacations/  tickets/  contents/  ai/   # fases futuras
├── templates/  base.html  base_public.html  partials/  errors/
├── static/
│   ├── css/  tokens.css  bootstrap-bridge.css  app.css  themes/
│   ├── js/   htmx.min.js  app.js
│   ├── fonts/  Inter (woff2) y Material Symbols (sin Google Fonts)
│   └── img/themes/<tema>/
├── private_media/              # fuera de git, sin URL pública
├── deploy/
│   ├── compose.yml             # proyecto para el NAS
│   ├── nginx/intranet.conf     # solo si el NAS no tiene proxy inverso
│   ├── mysql/my.ini.example  create_user.sql
│   └── backup/
```

La aceptación visual no vive en `tests/`: la hace `ui-verifier` y sus capturas quedan en `specs/NNN-*/capturas/` (§9.4).

---

## 4. Capas dentro de cada app

```
apps/<modulo>/
├── models.py      # tablas
├── selectors.py   # LECTURAS: siempre aplican scope_filter
├── services.py    # ESCRITURAS: reglas de negocio + authorize + auditoría
├── forms.py       # validación de entrada
├── views.py       # delgadas: request → selector/service → render
├── urls.py
├── admin.py       # consola de TI
├── templates/<modulo>/   # páginas y parciales _xxx.html
└── tests/
```

**Regla de oro: las vistas nunca usan `Model.objects`.** Así es imposible saltarse `authorize()` / `scope_filter()`. Los `selectors` evitan N+1 con `select_related`/`prefetch_related`.

---

## 5. Dos superficies

| | Consola de TI (`/admin` de Django) | Intranet |
|---|---|---|
| Quién | Solo personal de TI (rol `TI`) | Todos los empleados |
| Para qué | Roles, permisos de rol, departamentos, sucursales, temas, correcciones; cuentas y contraseñas como respaldo (desde la 006) | Operación diaria: empleados (RH), cuentas y contraseñas (TI, spec 006), expedientes y documentos, vacaciones, tickets… |
| Protección | El rol `TI` da y quita el acceso completo; `is_staff` / `is_superuser` no se marcan a mano (spec 004) | `authorize()` según `docs/PERMISOS.md` |

- `authorize()` nunca mira `is_superuser`/`is_staff`.
- Lo que se edita en `/admin` no pasa por `authorize()`. Cuentas, roles, departamentos, sucursales y empleados se guardan con sus `services` y su auditoría (`docs/PERMISOS.md` §10); el resto solo queda en `django_admin_log`. La operación diaria va en la intranet; `/admin` es para configuración y correcciones.
- **Cuentas en la intranet** (spec 006): pestaña "Usuarios en sistema" de "Empleados/Usuarios". `users.view` la muestra y `users.manage` permite crear, editar, restablecer la contraseña, activar y desactivar (los dos, solo TI). La administración de usuarios de `/admin` se conserva como respaldo; `admin.site.site_url` ("Ver el sitio") apunta a la pestaña de usuarios.
- Opcional: restringir `/admin` a la subred de TI.

---

## 6. Flujo de una petición

Ejemplo: asignar un ticket desde un botón HTMX.

```
Navegador ─POST /tickets/42/assign (cookie de sesión + CSRF; cabecera HX-Request)
 → proxy (NAS/Nginx) → Gunicorn → Django
 → Middleware: Security → Session (MySQL) → CSRF → Authentication (rechaza inactivos)
   → LoginRequired → authz.PermissionsMiddleware (request.user.perms)
 → urls → views.assign_ticket
 → @require_perm("tickets.assign")               # verificación general → 403 si falla
 → form valida
 → services.assign_ticket(actor, ...)
     require(actor, "tickets.assign", ticket)    # verificación específica → 403 si falla
     transaction.atomic: UPDATE + log_event
 → si se denegó: PermissionsMiddleware registra el DENY, con la operación ya deshecha
 → respuesta: parcial _row.html (si HX-Request) o redirect (si no)
```

- **Listados:** `selectors.list_x(user)` → `filter(scope_filter(user, perm))` → MySQL devuelve solo lo permitido.
- **Descarga de documentos:** `require` → `log_event("documents.download")` → `FileResponse` desde `private_media/`. Ninguna URL pública a archivos.
- **IA:** el selector obtiene solo los documentos que el usuario puede ver y esos se pasan a `apps/ai/services.py`. La IA nunca consulta la BD por su cuenta.

---

## 7. Autenticación y cuentas

- Se entra con el **nombre de usuario** o con el **correo del empleado vinculado** (spec 003; hasta la 002 se entraba solo con el correo). No se verifica ni se envía nada. Sin Active Directory.
- `AUTH_USER_MODEL = "accounts.User"` desde el día 1. Desde la 003: `USERNAME_FIELD = "username"` (obligatorio y único), `email = None` y `legacy_email` (correo anterior de las cuentas migradas, solo lectura); en la 001 y la 002 era `username = None` y `USERNAME_FIELD = "email"`. El único backend es `UsernameOrEmailBackend`.
- Vistas nativas de Django: `LoginView`, `LogoutView` (solo POST), `PasswordChangeView`. `LoginRequiredMiddleware` (desde la 005, su subclase para HTMX, §9.1): todo es privado por defecto; las únicas vistas públicas son el login y el endpoint de salud del contenedor (`login_not_required`).
- Cambiar la propia contraseña, en la intranet y en la consola, bloquea la cuenta y la relee antes de comprobar la actual (`with_locked_account`, spec 006): si TI la restablece o la cambia en ese momento, manda lo que hizo TI.
- **Sin cambio obligatorio de contraseña** (decisión del usuario, 2026-11-30): la contraseña inicial sigue válida. El empleado puede cambiarla cuando quiera con `PasswordChangeView`. Costo asumido: TI conoce la contraseña inicial, así que la auditoría no prueba por sí sola quién actuó.
- Sesión de 9 horas, expira al cerrar el navegador; cookies `Secure` en producción.
- **Descartado** (intranet detrás de WatchGuard): bloqueo por intentos, "recordarme", Argon2, servicio de login propio.

**Intranet y consola.** Desde la spec 006, TI crea y administra las cuentas en la intranet (pestaña "Usuarios en sistema", permiso `users.manage`): usuario, empleado y roles en una sola ventana; restablecer contraseña, desactivar y activar desde el menú ⋮. La contraseña generada se muestra una sola vez. Cambiar o quitar el empleado de una cuenta en la intranet genera otra contraseña y cierra sus sesiones, para que la persona anterior no siga entrando; en la consola, TI la restablece aparte. Aplican las mismas reglas y la misma auditoría que en la consola, y nadie cambia sus roles, se desactiva ni restablece su contraseña desde ahí (`docs/PERMISOS.md` §6.1).

**Consola de TI** (`apps/accounts/admin.py`; se conserva como respaldo):
- Alta sin contraseña (spec 002): se genera una contraseña inicial (`secrets.token_urlsafe(9)`) y se muestra una sola vez. Desde la spec 004 además se asigna el rol `Empleado` automáticamente.
- Acción "Restablecer contraseña" (spec 002): genera una contraseña nueva, la muestra una sola vez y registra `log_event("users.reset_password")` (`apps/audit` nace en la 002). TI también puede escribirla en la pantalla de contraseña de la cuenta, que deja el mismo registro (spec 004).
- El alta y la edición pasan por `services.create_user` / `services.update_user` (spec 003), que guardan el vínculo en `Employee.user` y auditan `users.create` / `users.update`.
- Los roles se asignan con casillas en la edición del usuario (spec 004); los propios no se pueden cambiar (regla B2). Si los roles o el estado (en la intranet, también el usuario, el empleado o el nombre) cambiaron mientras la edición estaba abierta, no se guarda y se avisa. El rol `TI` es el único control del acceso a `/admin`: asignarlo lo da y quitarlo lo retira.
- Las cuentas no se borran, solo se desactivan, y nadie puede desactivar la suya (spec 004). Desactivar una cuenta, en `/admin` o con la baja del empleado, cierra sus sesiones: al activarla de nuevo hay que volver a entrar (spec 005).

**Nombre de usuario y correo** (spec 003, P22, decisión 28): toda cuenta tiene un nombre de usuario único (sin distinguir mayúsculas) que TI define al crearla; la cuenta no tiene correo propio. TI la vincula a su empleado eligiéndolo al crear o editar la cuenta, en la intranet (spec 006) o en `/admin` (solo se ofrecen empleados activos y sin cuenta); tener el mismo correo no vincula nada. Se entra con el nombre de usuario o con el correo del empleado vinculado; si cambia el correo del empleado, cambia el de acceso. Un empleado sin cuenta no entra; una cuenta sin empleado (técnica de TI) entra solo con su nombre de usuario. TI puede cambiar o quitar el empleado de una cuenta, y queda en la auditoría. Las cuentas anteriores a la 003 reciben como nombre de usuario la parte antes de la @ de su correo y conservan el acceso. `createsuperuser` pide nombre de usuario y contraseña y, desde la 004, crea la cuenta con los roles `Empleado` y `TI`.

**Nombre de la persona** (spec 006): con empleado vinculado, la barra lateral muestra el nombre y apellidos del empleado, y una corrección de RH se ve en el siguiente clic; sin empleado, el nombre de la cuenta o, si no tiene, el nombre de usuario.

**Flujo de alta:** RH registra al empleado (con su correo) → pide la cuenta a TI → TI la crea en la intranet (o en `/admin`) con un nombre de usuario, elige a ese empleado y le da sus roles → el empleado entra con la contraseña inicial usando su nombre de usuario o su correo (puede cambiar la contraseña si quiere). Baja: RH o TI da de baja al empleado en el directorio y su cuenta se desactiva en la misma operación (spec 005). Mientras siga dado de baja, TI no puede activar su cuenta ni vincularlo a otra; si regresa, RH o TI lo reactiva en el directorio y después TI activa la cuenta en la intranet o en `/admin`. Si TI le quita ese empleado a la cuenta, esta deja de ser la de quien se fue y sí puede activarse; antes conviene restablecer su contraseña.

---

## 8. Permisos

Todo el detalle está en **`docs/PERMISOS.md`** (vinculante). En resumen:
- Catálogo cerrado de permisos con alcances `own` < `department` < `all`.
- Una sola función de decisión, `authorize()` (algoritmo de 11 pasos); `scope_filter()` traduce el alcance a un `Q()` del ORM para los listados.
- Permisos calculados **por petición, sin caché** (`PermissionsMiddleware`): un cambio de rol se refleja en el siguiente clic.
- El rol `TI` recibe todo el catálogo con el alcance más amplio vía `sync_permissions`; no hay comodín en el código.

---

## 9. Interfaz

### 9.1 HTMX

- **Un parcial por componente** (`_fila.html`, `_formulario.html`) en `apps/<modulo>/templates/<modulo>/`. Todos son `.html`.
- **La página completa incluye sus parciales** con `{% include %}`: el HTML de un componente existe en un solo lugar.
- **Una vista, dos respuestas:** si la petición trae `HX-Request`, devuelve el parcial; si no, la página completa. La cabecera se lee directamente (sin `django-htmx`).
- **Un parcial por pantalla, y el navegador elige** (spec 005): la vista devuelve siempre el mismo parcial y cada control toma su parte con `hx-select` (y `hx-select-oob` para lo que queda fuera de su destino). No se crea un parcial ni una rama en la vista por cada control.
- **Configuración** (`<meta name="htmx-config">` en `templates/partials/_head.html`): `historyCacheSize: 0` y `refreshOnHistoryMiss: true`. htmx no guarda copias de las páginas en el navegador, porque llevan datos personales; al volver atrás se piden de nuevo.
- **Errores:** `responseHandling` reemplaza la lista completa de htmx. Con 403, 404 o 500 toma la `.error-card` de la página de error y la pone al inicio del destino, sin borrar lo que la persona estaba usando. El servidor responde lo mismo con y sin HTMX, así que toda página de error debe conservar una `.error-card`.
- **Sesión vencida o cuenta desactivada:** `HtmxLoginRequiredMiddleware` (`apps/core/middleware.py`), subclase de `LoginRequiredMiddleware`, responde a las peticiones con `HX-Request` un 204 con `HX-Redirect` al acceso, nunca un 302: el navegador seguiría el 302 por dentro y el acceso aparecería dentro de la lista o la ventana. `next` es la ruta de `HX-Current-URL` (la pantalla, no el parcial, y nunca su dominio). Sin HTMX, el 302 de siempre. Ninguna vista tiene que ocuparse de esto.
- **Mensajes:** `templates/partials/_messages.html` (`#messages`) está siempre en la página, aunque vaya vacío: HTMX lo actualiza y el lector de pantalla lo anuncia. Queda a la vista al desplazarse.
- **Ventanas** (spec 005): `base.html` lleva una sola, vacía (`#modal`, un modal de Bootstrap). El control pide su contenido con `hx-target="#modal-content"`, y `static/js/app.js` la abre al llegar, la vacía al cerrarla y pone y devuelve el foco (al primer campo con error o al que lleve `autofocus`). Escape, la X y "Cancelar" (`data-bs-dismiss="modal"`) cierran sin guardar; un clic fuera, no. El foco vuelve por `id`, porque al guardar la lista se redibuja: quien abre una ventana lleva `id` y, si es una opción de un menú, el `.dropdown-menu` lleva `aria-labelledby` con el `id` de su botón.
- **Ventana que no se cierra por accidente** (spec 006): si su contenido lleva `data-keep-open`, `app.js` cancela el cierre con Escape y con `modal-close`; solo la cierra el botón que lleve `data-modal-done` ("Listo"), que no responde durante el primer segundo: el segundo clic de un doble clic al guardar caería sobre él. Mientras cualquier ventana se cierra, su contenido queda `inert` para que otro clic no lo envíe de nuevo; y si en ese momento llega contenido nuevo, se vuelve a abrir en lugar de perderse. Es para lo que se muestra una sola vez, como una contraseña recién generada: esa ventana va sin X y sin `data-bs-dismiss`.
- **El contenido de una ventana no tiene página propia:** pedido sin `HX-Request`, la vista redirige a su pantalla. Es la excepción a "una vista, dos respuestas".
- **Al guardar en una ventana:** con errores, 200 con el mismo parcial. Si se guardó, 200 con `HX-Reswap: none`, el mensaje como fragmento de `#messages` y `HX-Trigger-After-Swap` con el evento que actualiza la pantalla **antes** de `modal-close` (p. ej., `employees-changed, modal-close`): al cerrar se vacía la ventana, y con ella el formulario que lanza los eventos.
- `htmx.min.js` y `bootstrap.bundle.min.js` se cargan en `base.html`, antes de `app.js`; las páginas públicas (`base_public.html`) no los cargan.
- `{% if_can "perm" %}` solo oculta o muestra botones; la protección real está en el backend.
- **Si una pantalla necesita más interactividad** (en orden, justificado en `plan.md`): Alpine.js → componente JS aislado → Django REST Framework.

### 9.2 Temas

Todo el aspecto sale de variables CSS:

```
static/css/tokens.css            # valores por defecto (marca)
static/css/bootstrap-bridge.css  # conecta los tokens con Bootstrap (una sola vez)
static/css/app.css               # estilos propios: SOLO var(--…)
static/css/themes/<slug>.css     # cada tema sobrescribe solo lo que cambia
static/img/themes/<slug>/        # fondo, logo…
```

- `base.html`: `<html lang="es" data-theme="{{ theme_slug }}">` + `tokens.css`, `bootstrap-bridge.css`, `app.css` y, si hay tema activo, `themes/<slug>.css`.
- Modelo `Theme` (slug, nombre, fechas de inicio/fin, `forced`): TI programa o fuerza temas en `/admin`.
- Un test falla si hay colores fijos (`#abc`, `rgb(`) fuera de `tokens.css` y `themes/`.

### 9.3 Bocetos

- Sistema de diseño: **Enterprise Governance** (`design/sistema-diseno.md`); tokens en `design/tokens.md`.
- Stitch exporta HTML con Tailwind; aquí se usa Bootstrap. Los bocetos de `design/mockups/` son **referencia visual, no código a copiar**.
- `design/mockups/README.md` lista las diferencias de cada boceto; **mandan sobre el boceto**.
- Inter y Material Symbols se sirven desde `static/fonts/`; ningún recurso se carga de internet.

### 9.4 Verificación visual

Tres capas:
1. **Prevención:** tokens únicos, test de colores fijos, `design/mockups/README.md` con diferencias intencionales y mapa de elementos.
2. **Tests funcionales** con el cliente de pruebas de Django en cada tarea (estructura, textos, permisos, parciales HTMX).
3. **Medición al cerrar cada historia con interfaz:** el subagente `ui-verifier` (`.pi/agents/ui-verifier.md`) abre con **ego-browser**, a 1920×1080, la referencia (el `.html` del boceto o, sin boceto, la pantalla aprobada en `localhost`) y la intranet (entrando con un usuario de `seed_dev`); mide en ambas los elementos del mapa (posición, tamaño, colores, radios, fuentes) y compara (±2 px; colores, radios y fuentes exactos). Luego revisa con el snapshot los criterios no medibles y compara una captura de cada una para degradados y composición.

Una pantalla sin boceto se construye solo con tokens, el layout base y patrones existentes. Las capturas quedan en `specs/NNN-*/capturas/` y el usuario las aprueba en el PR. No hay comparación píxel a píxel de la página completa (los textos de ejemplo del boceto y el render de fuentes la harían fallar siempre).

**Convención `data-ui`:** cada elemento que aparece en un mapa de elementos se marca en la plantilla con `data-ui="<nombre>"` (p. ej. `topbar`, `sidebar`, `nav-item`); el ítem activo además con `aria-current="page"`. Los nombres no se cambian sin actualizar el mapa.

`seed_dev` (comando de gestión, spec 002 en adelante): crea usuarios ficticios con contraseñas solo de desarrollo y datos de ejemplo (las cuentas principales son `ti`, `rh`, `jefe` y `empleado`); **se niega a correr si `DEBUG` es falso**. Cada spec lo amplía con sus datos (003: departamentos, sucursales y empleados vinculados, con TI como jefe directo; 004: roles; 005: 36 empleados activos para el directorio y uno dado de baja; 006: cuentas para 21 de esos empleados activos, una de ellas desactivada, para el dado de baja, también desactivada, y la técnica `respaldos`: con las cuatro principales, 25 activas y 2 desactivadas; 007: expedientes con archivos generados en memoria, subidos por `rh`).

Expedientes de `seed_dev` (007): completos, Adriana Cantú y Alberto Garza; a medias, Ana María López (PDF de varias páginas, JPG ancho, PNG alto y una versión anterior); con equipos, Carlos Eduardo Ramírez (responsiva de laptop firmada y de celular pendiente); dado de baja con archivos, Ximena Alvarado; sin documentos solicitados, Marcela Osuna; los demás, con todo pendiente. La laptop recibe una plantilla de ejemplo si no tiene. Quien ya tenía solicitudes las conserva y solo se llenan los expedientes de muestra que nunca tuvieron un archivo: en una base sembrada antes de la 007, Marcela Osuna conserva las suyas. Los archivos van a `PRIVATE_MEDIA_ROOT`.

### 9.5 Fechas

- **Toda fecha se captura con tres listas: día, mes con su nombre y año**, con la lista de años limitada a los posibles. Se elige o se teclea.
- **Se usa `DateListsWidget`** (`apps/core/widgets.py`), **no el `SelectDateWidget` de Django directamente**: ese pone primero el mes si el idioma activo es inglés y deja vacío un año guardado que no esté en su lista. Ninguno de los dos valida los límites: eso va en el modelo.
- **No se usa `<input type="date">`**: su orden depende del idioma del navegador (en inglés, mes/día) y hay equipos en inglés, Mac y iPhone.
- **No se usa una librería de calendario**: Flatpickr 4.6.13, al teclear, convierte 31/02/1990 en 03/03/1990 sin avisar. Si una spec necesita un calendario (p. ej., rangos de vacaciones), se justifica en su `plan.md`.
- `/admin` conserva el campo de fecha de Django.

---

## 10. Despliegue

1. Construir la imagen de la app (`Dockerfile`) y probarla en local con Docker Desktop.
2. Subir el código o la imagen al NAS y actualizar el proyecto en Container Manager (`deploy/compose.yml`).
3. Dentro del contenedor: `migrate`, `collectstatic`, `sync_permissions`.
4. Verificar el login y las pantallas incluidas en la versión desplegada.

Al desplegar la 003 cambia el backend de autenticación: las sesiones abiertas antes del despliegue terminan una vez y hay que volver a entrar, con el nombre de usuario o con el correo del empleado vinculado.

Los secretos de producción viven solo en el `.env` del NAS. El agente nunca toca producción.

---

## 11. Código de referencia

Puntos de partida acordados para las specs. La spec y sus tests mandan. **Al cerrar la spec que implementa un fragmento, ese fragmento se reemplaza aquí por la ruta del archivo real** (el código pasa a ser la fuente; así no hay dos versiones ni tokens leídos de más). Los permisos están en `docs/PERMISOS.md` §9.

### 11.1 Cuenta (`apps/accounts`, specs 001 a 003 y 006)

Implementado; la fuente es el código:

- [`models.py`](../apps/accounts/models.py): `User` con nombre de usuario único y sin correo propio (desde la 003); `legacy_email` guarda el correo anterior de las cuentas migradas. `display_name` es el nombre que se muestra de la persona (spec 006, §7): el del empleado vinculado; sin empleado, el de la cuenta; sin nombre, el de usuario. La consola sigue mostrando el de la cuenta.
- [`backends.py`](../apps/accounts/backends.py) y [`selectors.py`](../apps/accounts/selectors.py): quién entra lo decide un único backend, `UsernameOrEmailBackend` (nombre de usuario o correo del empleado vinculado), también en `/admin/login/`.
- [`forms.py`](../apps/accounts/forms.py), [`urls.py`](../apps/accounts/urls.py) y [`templates/accounts/login.html`](../templates/accounts/login.html): acceso con la etiqueta "Usuario o correo" y el error genérico "Usuario o contraseña incorrectos", cambio voluntario de contraseña y salida por POST. Los mensajes se muestran también en el acceso, para que TI vea su propia clave al restablecerla.
- [`services.py`](../apps/accounts/services.py), [`passwords.py`](../apps/accounts/passwords.py) y [`admin.py`](../apps/accounts/admin.py): alta sin contraseña (clave inicial generada y mostrada una vez), vínculo con el empleado y acción "Restablecer contraseña" con permiso `change`; auditan `users.create`, `users.update` y `users.reset_password`.
- Escrituras de la intranet (spec 006), en el mismo [`services.py`](../apps/accounts/services.py): `create_account`, `update_account`, `reset_account_password` y `set_account_active`. Envuelven a las de la consola, que siguen siendo la única escritura, y agregan lo propio de la intranet: exigen `users.manage`, toda negación sale como `AccessDenied` (queda en la auditoría) y cambiar o quitar el empleado restablece la contraseña en la misma transacción. Las vistas de la intranet usan estas cuatro, nunca las de la consola.
- [`config/settings/base.py`](../config/settings/base.py): `AUTH_USER_MODEL`, `AUTHENTICATION_BACKENDS`, `HtmxLoginRequiredMiddleware`, rutas de acceso y sesión de 9 horas que termina al cerrar el navegador. `apps.authz.middleware.PermissionsMiddleware` va justo después de `LoginRequiredMiddleware` (spec 004).

### 11.2 Organización y empleados (`apps/org`, `apps/employees`, spec 003)

Implementado; la fuente es el código:

- [`apps/org/models.py`](../apps/org/models.py): `Department` (`receives_tickets`) y `Branch` (sucursal: solo filtra, no da permisos).
- [`apps/employees/models.py`](../apps/employees/models.py): `Employee`, con `user` opcional y único (`related_name="employee"`), departamento, sucursal y jefe directo. La fecha de nacimiento es un dato personal (P5, P11).
- Escrituras auditadas en [`apps/org/services.py`](../apps/org/services.py) y [`apps/employees/services.py`](../apps/employees/services.py), con `audit_values` y `audit_changes` de [`apps/audit/services.py`](../apps/audit/services.py); lecturas en [`apps/org/selectors.py`](../apps/org/selectors.py) y [`apps/employees/selectors.py`](../apps/employees/selectors.py).

### 11.3 Permisos y roles (`apps/authz`, spec 004)

Implementado; los archivos y su uso están en `docs/PERMISOS.md` §9. Lo que afecta a otras apps:

- [`sync_permissions`](../apps/authz/management/commands/sync_permissions.py): se ejecuta en cada despliegue, después de `migrate`. Iguala los permisos de la BD al catálogo y da al rol `TI` todos, con su alcance más amplio. Si falla porque alguien crea un rol en ese momento (interbloqueo), se vuelve a ejecutar.
- [`apps/accounts/models.py`](../apps/accounts/models.py): `User.save()` no escribe `is_active`, `is_staff` ni `is_superuser` de una cuenta que ya existe, salvo que se nombren en `update_fields`; un guardado completo de una cuenta con alguno de ellos cambiado da error. Así ningún guardado con datos viejos devuelve un acceso retirado.
- [`apps/accounts/services.py`](../apps/accounts/services.py): el alta, la edición y las contraseñas bloquean primero las cuentas, en orden de id, y después el resto; comprueban con las filas bloqueadas que quien actúa sigue siendo de TI.

### 11.4 Temas (`apps/core`, base en 001; modelo `Theme` en 008)

```css
/* static/css/bootstrap-bridge.css — conecta tokens.css con Bootstrap (una sola vez) */
:root {
  --bs-primary: var(--color-primary);
  --bs-body-bg: var(--color-bg);
  --bs-body-color: var(--color-text);
  --bs-border-color: var(--color-border);
  --bs-border-radius: var(--radius);
  --bs-body-font-family: var(--font-base);
}
.btn-primary { --bs-btn-bg: var(--color-primary); --bs-btn-border-color: var(--color-primary);
               --bs-btn-hover-bg: var(--color-primary-hover); }

/* static/css/themes/navidad.css — un tema solo sobrescribe lo que cambia */
[data-theme="navidad"] { --color-primary: #b91c1c; --bg-image: url("../../img/themes/navidad/fondo.webp"); }
```

```python
# apps/core/models.py (spec 008)
class Theme(models.Model):
    slug = models.SlugField(unique=True)  # debe existir static/css/themes/<slug>.css
    name = models.CharField(max_length=80)
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    forced = models.BooleanField(default=False)  # activar ya, ignorando fechas


# apps/core/context_processors.py
def theme(request):
    today = timezone.localdate()
    t = (
        Theme.objects.filter(forced=True).first()
        or Theme.objects.filter(starts_on__lte=today, ends_on__gte=today).first()
    )
    return {"theme_slug": t.slug if t else None}
```
