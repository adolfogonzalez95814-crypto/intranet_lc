# Arquitectura — Intranet LC

> Fuente de verdad técnica del proyecto. Los permisos viven en `docs/PERMISOS.md`; las decisiones pendientes y el historial, en `CONTEXTO_PROYECTO.md`.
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
├── .pi/                        # prompts de spec-kit, permissions.json, perfil de modelos
├── .specify/                   # spec-kit (constitución, plantillas, scripts sh)
├── .engram/                    # memoria compartida entre equipos (sin prompts)
├── specs/NNN-nombre/           # spec.md, plan.md, tasks.md, research.md, data-model.md
├── docs/
│   ├── ARQUITECTURA.md
│   └── PERMISOS.md
├── design/
│   ├── tokens.md               # paleta, tipografía, radios (de Stitch)
│   └── mockups/NNN-spec/       # HTML + PNG de Stitch (referencia visual)
├── config/
│   ├── settings/ base.py dev.py prod.py
│   └── urls.py  wsgi.py
├── apps/
│   ├── core/          # layout, temas, utilidades, páginas de error
│   ├── accounts/      # User, login, logout, cambio de contraseña, consola de TI
│   ├── org/           # Department
│   ├── employees/     # Employee (expediente, operado por RH)
│   ├── authz/         # permisos (implementa docs/PERMISOS.md)
│   ├── audit/         # AuditLog + log_event()
│   ├── documents/     # documentos electrónicos
│   └── vacations/  tickets/  contents/  ai/   # fases futuras
├── templates/  base.html  base_public.html  partials/  errors/
├── static/
│   ├── css/  tokens.css  bootstrap-bridge.css  app.css  themes/
│   ├── js/   htmx.min.js  app.js
│   └── img/themes/<tema>/
├── private_media/              # fuera de git, sin URL pública
├── deploy/
│   ├── compose.yml             # proyecto para el NAS
│   ├── nginx/intranet.conf     # solo si el NAS no tiene proxy inverso
│   ├── mysql/my.ini.example  create_user.sql
│   └── backup/
└── tests/e2e/                  # aceptación visual
```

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
| Quién | Solo personal de TI (`is_staff = True`) | Todos los empleados |
| Para qué | Cuentas, contraseñas, roles, permisos de rol, departamentos, temas, correcciones | Operación diaria: expedientes (RH), documentos, vacaciones, tickets… |
| Protección | `is_staff` / `is_superuser` | `authorize()` según `docs/PERMISOS.md` |

- `authorize()` nunca mira `is_superuser`/`is_staff`.
- Lo que se edita en `/admin` se salta los `services` (solo queda `django_admin_log`): la operación diaria va en la intranet; `/admin` es para configuración y correcciones.
- Opcional: restringir `/admin` a la subred de TI.

---

## 6. Flujo de una petición

Ejemplo: asignar un ticket desde un botón HTMX.

```
Navegador ─POST /tickets/42/assign (cookie de sesión + CSRF; cabecera HX-Request)
 → proxy (NAS/Nginx) → Gunicorn → Django
 → Middleware: Security → Session (MySQL) → CSRF → Authentication (rechaza inactivos)
   → LoginRequired → ForcePasswordChange → authz.PermissionsMiddleware (request.user.perms)
 → urls → views.assign_ticket
 → @require_perm("tickets.assign")               # verificación general → 403 + auditoría si falla
 → form valida
 → services.assign_ticket(actor, ...)
     authorize(actor, "tickets.assign", ticket)  # verificación específica
     transaction.atomic: UPDATE + log_event
 → respuesta: parcial _row.html (si HX-Request) o redirect (si no)
```

- **Listados:** `selectors.list_x(user)` → `filter(scope_filter(user, perm))` → MySQL devuelve solo lo permitido.
- **Descarga de documentos:** `authorize` → `log_event("documents.download")` → `FileResponse` desde `private_media/`. Ninguna URL pública a archivos.
- **IA:** el selector obtiene solo los documentos que el usuario puede ver y esos se pasan a `apps/ai/services.py`. La IA nunca consulta la BD por su cuenta.

---

## 7. Autenticación y cuentas

- Se entra con el **correo corporativo** como identificador (no se verifica ni se envía nada). Sin Active Directory.
- `AUTH_USER_MODEL = "accounts.User"` desde el día 1 (`username = None`, `USERNAME_FIELD = "email"`, `must_change_password`).
- Vistas nativas de Django: `LoginView`, `LogoutView` (solo POST), `PasswordChangeView`. `LoginRequiredMiddleware`: todo es privado por defecto.
- `ForcePasswordChangeMiddleware`: con `must_change_password = True` solo se permite cambiar contraseña o salir.
- Sesión de 9 horas, expira al cerrar el navegador; cookies `Secure` en producción.
- **Descartado** (intranet detrás de WatchGuard): bloqueo por intentos, "recordarme", Argon2, servicio de login propio.

**Consola de TI** (`apps/accounts/admin.py`):
- Alta sin contraseña: se genera una temporal (`secrets.token_urlsafe(9)`), se muestra una sola vez, se asigna el rol `Empleado`.
- Acción "Restablecer contraseña": nueva temporal + cambio obligatorio + `log_event("users.reset_password")`.
- El inline de roles no permite editar los propios roles (regla B2).

**Flujo de alta:** RH crea el expediente → pide la cuenta a TI → TI la crea en `/admin` → RH vincula la cuenta al expediente → el empleado entra con la temporal y la cambia. Baja: RH da de baja el expediente y la cuenta vinculada se desactiva.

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

Stitch exporta HTML con Tailwind; aquí se usa Bootstrap. Los bocetos de `design/mockups/` son **referencia visual, no código a copiar**.

---

## 10. Despliegue

1. Construir la imagen de la app (`Dockerfile`) y probarla en local con Docker Desktop.
2. Subir el código o la imagen al NAS y actualizar el proyecto en Container Manager (`deploy/compose.yml`).
3. Dentro del contenedor: `migrate`, `collectstatic`, `sync_permissions`.
4. Verificar login y una descarga de documento.

Los secretos de producción viven solo en el `.env` del NAS. El agente nunca toca producción.
