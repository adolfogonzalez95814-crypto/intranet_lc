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
| Quién | Solo personal de TI (`is_staff = True`) | Todos los empleados |
| Para qué | Cuentas, contraseñas, roles, permisos de rol, departamentos, sucursales, temas, correcciones | Operación diaria: empleados (RH), expedientes y documentos, vacaciones, tickets… |
| Protección | `is_staff` / `is_superuser` | `authorize()` según `docs/PERMISOS.md` |

- `authorize()` nunca mira `is_superuser`/`is_staff`.
- Lo que se edita en `/admin` se salta los `services` (solo queda `django_admin_log`): la operación diaria va en la intranet; `/admin` es para configuración y correcciones.
- **Catálogo de cuentas en la intranet** (spec 006): vista de solo lectura con el permiso `users.view` (solo TI). "Nuevo usuario" y "Configurar" son enlaces a las páginas de `/admin`; `admin.site.site_url` apunta de regreso al catálogo.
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

- Se entra con el **nombre de usuario** o con el **correo del empleado vinculado** (spec 003; hasta la 002 se entraba solo con el correo). No se verifica ni se envía nada. Sin Active Directory.
- `AUTH_USER_MODEL = "accounts.User"` desde el día 1. En la 001 y la 002: `username = None`, `USERNAME_FIELD = "email"`; la spec 003 cambia a nombre de usuario único sin correo propio (el detalle va en su `plan.md`).
- Vistas nativas de Django: `LoginView`, `LogoutView` (solo POST), `PasswordChangeView`. `LoginRequiredMiddleware`: todo es privado por defecto; las únicas vistas públicas son el login y el endpoint de salud del contenedor (`login_not_required`).
- **Sin cambio obligatorio de contraseña** (decisión del usuario, 2026-11-30): la contraseña inicial sigue válida. El empleado puede cambiarla cuando quiera con `PasswordChangeView`. Costo asumido: TI conoce la contraseña inicial, así que la auditoría no prueba por sí sola quién actuó.
- Sesión de 9 horas, expira al cerrar el navegador; cookies `Secure` en producción.
- **Descartado** (intranet detrás de WatchGuard): bloqueo por intentos, "recordarme", Argon2, servicio de login propio.

**Consola de TI** (`apps/accounts/admin.py`):
- Alta sin contraseña (spec 002): se genera una contraseña inicial (`secrets.token_urlsafe(9)`) y se muestra una sola vez. Desde la spec 004 además se asigna el rol `Empleado` automáticamente.
- Acción "Restablecer contraseña" (spec 002): genera una contraseña nueva, la muestra una sola vez y registra `log_event("users.reset_password")` (`apps/audit` nace en la 002).
- El inline de roles (spec 004) no permite editar los propios roles (regla B2).

**Nombre de usuario y correo** (spec 003, P22, decisión 28): toda cuenta tiene un nombre de usuario único (sin distinguir mayúsculas) que TI define al crearla; la cuenta no tiene correo propio. TI la vincula a su empleado en `/admin` eligiéndolo al crear o editar la cuenta (solo se ofrecen empleados sin cuenta); tener el mismo correo no vincula nada. Se entra con el nombre de usuario o con el correo del empleado vinculado; si cambia el correo del empleado, cambia el de acceso. Un empleado sin cuenta no entra; una cuenta sin empleado (técnica de TI) entra solo con su nombre de usuario. TI puede cambiar o quitar el empleado de una cuenta, y queda en la auditoría. Las cuentas anteriores a la 003 reciben como nombre de usuario la parte antes de la @ de su correo y conservan el acceso. `createsuperuser` pide nombre de usuario y contraseña.

**Flujo de alta:** RH registra al empleado (con su correo) → pide la cuenta a TI → TI la crea en `/admin` con un nombre de usuario y elige a ese empleado → el empleado entra con la contraseña inicial usando su nombre de usuario o su correo (puede cambiar la contraseña si quiere). Baja: RH da de baja al empleado; propuesta (pendiente P14): la cuenta vinculada se desactiva en la misma operación.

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

`seed_dev` (comando de gestión, spec 002 en adelante): crea usuarios ficticios con contraseñas solo de desarrollo y datos de ejemplo (hoy `ti` y `empleado`); **se niega a correr si `DEBUG` es falso**. Cada spec lo amplía con sus datos (003: departamentos, sucursales y empleados vinculados, con TI como jefe directo; 004: roles).

---

## 10. Despliegue

1. Construir la imagen de la app (`Dockerfile`) y probarla en local con Docker Desktop.
2. Subir el código o la imagen al NAS y actualizar el proyecto en Container Manager (`deploy/compose.yml`).
3. Dentro del contenedor: `migrate`, `collectstatic`, `sync_permissions`.
4. Verificar el login y las pantallas incluidas en la versión desplegada.

Los secretos de producción viven solo en el `.env` del NAS. El agente nunca toca producción.

---

## 11. Código de referencia

Puntos de partida acordados para las specs. La spec y sus tests mandan. **Al cerrar la spec que implementa un fragmento, ese fragmento se reemplaza aquí por la ruta del archivo real** (el código pasa a ser la fuente; así no hay dos versiones ni tokens leídos de más). Los permisos (`loader`, middleware, `authorize`) están en `docs/PERMISOS.md` §9.

### 11.1 Cuenta (`apps/accounts`, spec 001 el modelo; 002 las vistas)

`models.py` (implementado en la spec 001): [`apps/accounts/models.py`](../apps/accounts/models.py).

```python
# forms.py — el campo se llama "username" en Django; desde la 003 recibe el usuario o el correo
from django.contrib.auth.forms import AuthenticationForm


class LoginForm(AuthenticationForm):
    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()


# urls.py
app_name = "accounts"
urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="accounts/login.html",
            authentication_form=LoginForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("contrasena/", PasswordChangeView.as_view(), name="password_change"),  # voluntario
]


class PasswordChangeView(SuccessMessageMixin, auth_views.PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("core:home")
    success_message = "Su contraseña se cambió correctamente."
```

Implementado en la spec 002 (ver [`apps/accounts/urls.py`](../apps/accounts/urls.py), [`services.py`](../apps/accounts/services.py), [`passwords.py`](../apps/accounts/passwords.py) y [`admin.py`](../apps/accounts/admin.py)): alta sin contraseña (clave inicial generada y mostrada una vez), acción "Restablecer contraseña" con permiso `change` y `users.reset_password` auditado, y los mensajes se muestran también en el acceso (para que TI vea su propia clave al restablecerla).

```python
# config/settings/base.py (extracto)
AUTH_USER_MODEL = "accounts.User"  # spec 001: antes de la primera migración
MIDDLEWARE = [
    # ... los de Django por defecto ...
    "django.contrib.auth.middleware.LoginRequiredMiddleware",  # spec 002
    "apps.authz.middleware.PermissionsMiddleware",  # spec 004
]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:home"
LOGOUT_REDIRECT_URL = "accounts:login"
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_AGE = 60 * 60 * 9
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
# prod: SESSION_COOKIE_SECURE = True, CSRF_COOKIE_SECURE = True
```

Plantilla de login: input `name="username" type="text"` con etiqueta "Usuario o correo", `{% csrf_token %}`, `next` oculto, error genérico "Usuario o contraseña incorrectos" (spec 003; en la 002 era "Correo electrónico", tipo correo y "Correo o contraseña incorrectos"). Quién entra lo decide el único backend, [`apps/accounts/backends.py`](../apps/accounts/backends.py) (`UsernameOrEmailBackend`: nombre de usuario o correo del empleado vinculado; también en `/admin/login/`).

### 11.2 Organización y empleados (`apps/org`, `apps/employees`, spec 003)

```python
# apps/org/models.py
class Department(models.Model):
    name = models.CharField("nombre", max_length=100, unique=True)
    receives_tickets = models.BooleanField(default=False)

    class Meta:
        db_table = "departments"


class Branch(models.Model):  # sucursal: solo filtra, no da permisos
    name = models.CharField("nombre", max_length=100, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "branches"


# apps/employees/models.py
class Employee(models.Model):
    user = models.OneToOneField(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="employee"
    )
    employee_number = models.CharField("número de empleado", max_length=20, unique=True)
    first_name = models.CharField("nombre", max_length=100)
    last_name = models.CharField("apellidos", max_length=100)
    email = models.EmailField("correo empresarial", unique=True)  # = correo de acceso
    phone = models.CharField("teléfono empresarial", max_length=30)
    birth_date = models.DateField("fecha de nacimiento")  # dato personal (P5, P11)
    position = models.CharField("puesto", max_length=100)
    department = models.ForeignKey("org.Department", null=True, on_delete=models.PROTECT)
    branch = models.ForeignKey("org.Branch", null=True, on_delete=models.PROTECT)
    manager = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="subordinates"
    )
    hire_date = models.DateField("fecha de ingreso")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "employees"
```

### 11.3 Rol TI con todo el catálogo (`apps/authz`, spec 004)

```python
# management/commands/sync_permissions.py
@transaction.atomic
def handle(self, *args, **opts):
    ti, _ = Role.objects.get_or_create(name="TI", defaults={"is_system": True})
    for code, scopes in PERMISSIONS.items():  # scopes ordenados de menor a mayor
        perm, _ = Permission.objects.update_or_create(code=code)
        RolePermission.objects.update_or_create(
            role=ti, permission=perm, defaults={"scope": scopes[-1]}
        )
    Permission.objects.exclude(code__in=PERMISSIONS).delete()  # catálogo cerrado
```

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
