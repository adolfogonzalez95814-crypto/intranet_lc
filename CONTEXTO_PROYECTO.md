# Contexto del proyecto — Intranet LC

> **Para Claude Code (nueva sesión):** este archivo resume todo lo decidido en la sesión de definición del 2026-11-29. Léelo completo antes de proponer nada. Las decisiones marcadas **[DECIDIDO]** no se vuelven a discutir salvo que el usuario lo pida. Las marcadas **[PENDIENTE]** se resuelven con el usuario antes de redactar la constitución.
>
> Archivo complementario obligatorio: `docs/PERMISOS.md` (guía de permisos). Los cambios de la sección 7 **ya están aplicados** (versión 2, 2026-11-29).
>
> **Leer primero la sección 15** (actualización del 2026-11-30): prevalece sobre lo que diga el resto del documento.
>
> Idioma de trabajo con el usuario: **español**.

---

## 0. Qué hacer al iniciar la nueva sesión

1. Leer este archivo y `PERMISOS.md`.
2. Resolver con el usuario las **decisiones pendientes** (sección 12), en bloques pequeños de preguntas.
3. Preparar el entorno (sección 13): herramientas, Git, spec-kit, CLAUDE.md, settings, hooks, skills, agentes.
4. Aplicar los cambios acordados a `PERMISOS.md` (sección 7) y moverlo a `docs/`.
5. Redactar la constitución con `/speckit.constitution` (sección 10).
6. Iniciar la primera spec: `001-fundacion` (sección 9).

Reglas de trabajo con este usuario:
- Prefiere **la solución más simple**; rechazó explícitamente propuestas con demasiadas tecnologías. Antes de agregar algo, justificar por qué no basta lo que ya hay.
- Cuando dice "no modifiques nada", solo se analiza y se propone.
- Quiere metodología **SDD (spec-kit) + TDD, spec first**, trabajando desde la CLI.
- Le importa **reducir el consumo de tokens** y **no perder contexto entre sesiones/equipos**.

---

## 1. El proyecto

Intranet corporativa con frontend y backend, base de datos MySQL, y a futuro integración de inteligencia artificial en Python.

Módulos en orden: login → usuarios/empleados → roles → gestión de documentos electrónicos → (después) vacaciones, permisos, tickets, contenidos (cursos/anuncios), IA.

**Contexto de infraestructura [DECIDIDO]:**
- Montada en el site corporativo, detrás de un firewall **WatchGuard**. No se expone a internet.
- **MySQL en un servidor**; **frontend + backend en otro servidor**.
- Usuarios y contraseñas **se guardan en la BD de la intranet**. Se entra con el **correo corporativo**, pero ese correo **no se verifica** ni se usa para enviar nada: es solo el identificador de acceso. No hay integración con Active Directory.

**Responsabilidades [DECIDIDO]:**
- **TI** controla la intranet: usuarios, contraseñas, roles, permisos, código, BD. TI **tiene acceso a todo** y puede ver y modificar cualquier cosa.
- **RH** mantiene el **expediente** de los empleados (datos laborales, departamento, jefe, documentos).
- **Los jefes de departamento NO administran** usuarios, roles ni contraseñas.

---

## 2. Stack [DECIDIDO]

Se eligió **un solo lenguaje y un solo proyecto**. Se descartó una propuesta anterior con NestJS + React + Prisma + Redis + MinIO + FastAPI por exceso de tecnologías.

| Necesidad | Solución |
|---|---|
| Lenguaje | Python 3.13 |
| Backend + frontend | **Django 5.2 LTS** (soporte hasta abril 2028), plantillas renderizadas en servidor |
| Interactividad | **HTMX** (un archivo JS, sin build) |
| CSS | **Bootstrap 5.3** (sin build) + **tokens CSS propios** para temas |
| BD | **MySQL 8.4 LTS** (servidor separado) |
| Sesiones | En MySQL (backend `db` de Django). Sin Redis |
| Archivos | Disco del servidor de la app, carpeta privada `private_media/`, servidos solo vía vista con permiso. Migrable a S3 después con `django-storages` |
| Hash de contraseñas | PBKDF2 por defecto de Django (se descartó Argon2 para no agregar dependencia) |
| Tests | `pytest-django` |
| Lint/format | `ruff` (solo desarrollo) |
| IA (fase futura) | Módulo `apps/ai` dentro del mismo proyecto. Tareas largas: `django-tasks` con BD como cola (sin Redis), solo cuando haga falta |
| Producción | **Docker Compose en el NAS** (Container Manager): contenedor app (Django + Gunicorn) + contenedor Nginx ligero (o el proxy inverso del NAS, si lo tiene). MySQL fuera, en Windows Server, sin Docker |
| Desarrollo | Docker Desktop (si la licencia lo permite) para probar la misma imagen y correr MySQL local |

**Cuándo reconsiderar:** si piden app móvil o API para terceros → agregar Django REST Framework sobre los mismos `services`.

---

## 3. Arquitectura

### 3.1 Topología

```
 Usuarios ──HTTPS──► NAS (Docker Compose)                      SERVIDOR BD (Windows Server)
                     [nginx] (443) ── /static                  MySQL 8.4 (3306)
                       └─► [app] Gunicorn + Django ──(3306)──► base: intranet
                     private_media/ (carpeta compartida        usuario: intranet@<IP NAS>
                                     montada como volumen)
```

Configuración necesaria por estar separados:
- MySQL escucha solo en IP privada; firewall: 3306 solo desde la IP de la app; usuario dedicado (no root) con privilegios solo sobre la base `intranet`.
- TLS entre servidores: **opcional si están en la misma LAN** detrás del WatchGuard (pendiente P4).
- Django: `CONN_MAX_AGE = 60`, `CONN_HEALTH_CHECKS = True` (menor que `wait_timeout` de MySQL).
- MySQL: `utf8mb4` / `utf8mb4_0900_ai_ci`, `sql_mode` estricto, **cargar tablas de zona horaria** por `USE_TZ = True` (en Windows no existe `mysql_tzinfo_to_sql`: importar el archivo SQL de zonas horarias que publica MySQL).
- Evitar N+1: los `selectors` usan `select_related`/`prefetch_related`.
- Respaldos: BD (servidor BD) + `private_media/` (servidor app), restaurables juntos.

### 3.2 Capas (regla de oro)

Cada app tiene la misma estructura:

```
apps/<modulo>/
├── models.py      # tablas
├── selectors.py   # LECTURAS: siempre aplican scope_filter
├── services.py    # ESCRITURAS: reglas de negocio + authorize + auditoría
├── forms.py       # validación de entrada
├── views.py       # delgadas: request → selector/service → render
├── urls.py
├── admin.py       # consola de TI
├── templates/<modulo>/   (incluye parciales _xxx.html para HTMX)
└── tests/
```

**Las vistas nunca usan `Model.objects` directamente.** Así es imposible saltarse `authorize()` / `scope_filter()`.

### 3.3 Dos superficies [DECIDIDO]

| | Consola de TI (`/admin` de Django) | Intranet |
|---|---|---|
| Quién | Solo personal de TI (`is_staff = True`) | Todos los empleados |
| Para qué | Usuarios, contraseñas, roles, permisos de rol, departamentos, temas, correcciones puntuales | Operación diaria: expedientes (RH), documentos, vacaciones, tickets… |
| Protección | `is_staff` / `is_superuser` | `authorize()` según PERMISOS.md |

- `authorize()` **nunca** mira `is_superuser`/`is_staff` → "Admin no es comodín" se mantiene.
- Editar en `/admin` se salta las reglas de los `services` (solo queda `django_admin_log`). Regla: operación diaria en la intranet; `/admin` para configuración y correcciones.
- Opcional: restringir `/admin` a la subred de TI en Nginx o WatchGuard.

### 3.4 Flujo de una petición (ejemplo: asignar ticket)

```
Navegador ─POST /tickets/42/assign (cookie sesión + CSRF; HTMX)
 → Nginx → Gunicorn → Django
 → Middleware: Security → Session (MySQL) → CSRF → Authentication (rechaza inactivos)
   → LoginRequired → ForcePasswordChange → authz.PermissionsMiddleware (request.user.perms)
 → urls → views.assign_ticket
 → @require_perm("tickets.assign")            # verificación general → 403 + audit si falla
 → form valida
 → services.assign_ticket(actor, ...)
     authorize(actor, "tickets.assign", ticket)  # verificación específica (§5 de PERMISOS)
     transaction.atomic: UPDATE + log_event
 → MySQL (servidor BD)
 → respuesta: parcial HTMX (_row.html) o redirect
```

- **Listados:** `selectors.list_x(user)` → `filter(scope_filter(user, perm))` → MySQL devuelve solo lo permitido.
- **Descarga de documentos:** `authorize` → `log_event("documents.download")` → `FileResponse` desde `private_media/`. Ninguna URL pública a archivos.
- **IA:** el selector obtiene solo los documentos que el usuario puede ver y esos se pasan a `apps/ai/services.py`. La IA nunca consulta la BD por su cuenta.
- **Botones en plantillas:** `{% if_can "perm" %}` solo oculta/muestra; la protección real es backend.

---

## 4. Estructura de carpetas propuesta

```
intranet_lc/
├── CLAUDE.md
├── README.md
├── manage.py
├── requirements.txt            (+ requirements-dev.txt: pytest-django, ruff)
├── .env.example                # DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD, SECRET_KEY…
├── Makefile                    # test, lint, run, migrate
├── docker-compose.dev.yml      # solo MySQL local
├── .specify/                   # spec-kit (constitution, templates, scripts)
├── .claude/                    # settings.json, commands/ (speckit), skills/, agents/
├── .engram/config.json         # {"project_name": "intranet_lc"}
├── specs/NNN-nombre/           # spec.md, plan.md, tasks.md, research.md, data-model.md, quickstart.md
├── docs/
│   ├── PERMISOS.md             # se mueve aquí
│   ├── ARQUITECTURA.md         # derivado de este archivo
│   └── decisiones/             # ADRs cortos (0001-django-monolito.md, …)
├── design/
│   ├── tokens.md               # paleta, tipografía, radios extraídos de Stitch
│   └── mockups/NNN-spec/       # HTML + PNG exportados de Stitch
├── config/
│   ├── settings/ base.py dev.py prod.py
│   ├── urls.py  wsgi.py
├── apps/
│   ├── core/          # layout, temas, utilidades, páginas de error
│   ├── accounts/      # User, login, logout, cambio de contraseña, admin de usuarios
│   ├── org/           # Department
│   ├── employees/     # Employee (expediente, operado por RH)
│   ├── authz/         # permisos (implementa PERMISOS.md)
│   ├── audit/         # AuditLog + log_event()
│   ├── documents/     # documentos electrónicos
│   ├── vacations/  tickets/  contents/  ai/   # fases futuras
├── templates/  base.html  base_public.html  partials/  errors/
├── static/css/  tokens.css  bootstrap-bridge.css  app.css  themes/
├── static/js/   htmx.min.js  app.js
├── static/img/themes/<tema>/
├── private_media/              # fuera de git, sin URL pública
├── Dockerfile                  # imagen de la app (Python 3.13 + Gunicorn)
├── deploy/
│   ├── compose.yml             # proyecto para Container Manager del NAS
│   ├── nginx/intranet.conf
│   ├── mysql/my.ini.example  create_user.sql
│   └── backup/backup_db.sh  backup_media.sh
└── tests/e2e/                  # verificación visual/aceptación
```

`apps/authz/`:
```
permissions.py   # catálogo cerrado; alcances ordenados de menor a mayor
resources.py     # campo dueño / campo depto. por recurso
rules.py         # B1–B3, C1–C4
authorize.py     # algoritmo de 11 pasos. ÚNICA función de decisión
scope_filter.py  # alcance → Q() del ORM
loader.py        # permisos efectivos (máximo de alcances)
middleware.py    # request.user.perms, department_id, employee_id
decorators.py    # @require_perm
templatetags/authz.py   # {% if_can %}
models.py        # Permission, Role, RolePermission, UserRole
admin.py
management/commands/sync_permissions.py
tests/test_decision_table.py
```

**No usar** `Group`/`Permission` nativos de Django ni `is_superuser` en lógica de negocio.

---

## 5. Diseño acordado por módulo (código de referencia)

### 5.1 Login [DECIDIDO]

Versión **simplificada**: se usan `LoginView`, `LogoutView` y `PasswordChangeView` de Django. **Descartado** por innecesario en intranet detrás de WatchGuard: bloqueo por intentos (`LoginAttempt`), `client_ip`, "recordarme", Argon2, service de login propio.

Se mantiene porque es gratis en Django: hash, CSRF, cookie httpOnly, rotación de sesión, `next` seguro, logout solo POST, `LoginRequiredMiddleware` (todo privado por defecto).

```python
# apps/accounts/models.py
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models

class UserManager(BaseUserManager):
    use_in_migrations = True
    def create_user(self, email, password=None, **extra):
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user
    def create_superuser(self, email, password, **extra):
        return self.create_user(email, password, is_staff=True, is_superuser=True, **extra)

class User(AbstractUser):
    username = None                         # se entra con el correo
    email = models.EmailField("correo", unique=True)
    must_change_password = models.BooleanField(default=True)
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()
    class Meta:
        db_table = "users"
    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)
```

```python
# apps/accounts/forms.py
from django.contrib.auth.forms import AuthenticationForm
class LoginForm(AuthenticationForm):
    def clean_username(self):               # el campo se llama "username" pero recibe el correo
        return self.cleaned_data["username"].strip().lower()
```

```python
# apps/accounts/views.py
from django.contrib.auth import views as auth_views
from django.urls import reverse_lazy
class PasswordChangeView(auth_views.PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("core:home")
    def form_valid(self, form):
        form.user.must_change_password = False
        return super().form_valid(form)
```

```python
# apps/accounts/middleware.py
from django.shortcuts import redirect
ALLOWED = {"accounts:password_change", "accounts:logout"}
class ForcePasswordChangeMiddleware:
    def __init__(self, get_response): self.get_response = get_response
    def __call__(self, request): return self.get_response(request)
    def process_view(self, request, view_func, view_args, view_kwargs):
        u = request.user
        if u.is_authenticated and u.must_change_password \
                and request.resolver_match.view_name not in ALLOWED:
            return redirect("accounts:password_change")
```

```python
# apps/accounts/urls.py
app_name = "accounts"
urlpatterns = [
    path("login/", auth_views.LoginView.as_view(template_name="accounts/login.html",
         authentication_form=LoginForm, redirect_authenticated_user=True), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("contrasena/", PasswordChangeView.as_view(), name="password_change"),
]
```

```python
# config/settings/base.py (extracto)
AUTH_USER_MODEL = "accounts.User"          # día 1; cambiarlo después es muy costoso
MIDDLEWARE = [
    # ... los de Django por defecto ...
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "apps.accounts.middleware.ForcePasswordChangeMiddleware",
    "apps.authz.middleware.PermissionsMiddleware",
]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:home"
LOGOUT_REDIRECT_URL = "accounts:login"
SESSION_COOKIE_AGE = 60 * 60 * 9
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
# prod: SESSION_COOKIE_SECURE = True, CSRF_COOKIE_SECURE = True
```

Plantilla de login: input `name="username" type="email"`, `{% csrf_token %}`, hidden `next`, error genérico "Usuario o contraseña incorrectos".

### 5.2 Consola de TI: usuarios y contraseñas [DECIDIDO]

Sin pantallas propias de administración. `apps/accounts/admin.py` personaliza el `UserAdmin`:
- **Alta** con formulario sin contraseña (`email`, `first_name`, `last_name`): genera temporal `secrets.token_urlsafe(9)`, `must_change_password = True`, asigna rol `Empleado` en `save_related` (después de los inlines, para no duplicar), y muestra la temporal **una sola vez** con `messages.warning`.
- **Acción "Restablecer contraseña"**: nueva temporal, `must_change_password = True`, `log_event("users.reset_password")`. Al cambiar la contraseña Django invalida sus sesiones automáticamente.
- **Inline `UserRole`** con `has_add/change/delete_permission` que devuelven `False` si el objeto es el propio usuario (regla **B2**).
- Fieldsets sin `groups` ni `user_permissions`.

`apps/authz/admin.py`: `RoleAdmin` con inline `RolePermission`; `has_delete_permission` falso si `is_system`. `RolePermission.clean()` valida que el alcance esté permitido por el catálogo.

**Flujo de alta completo:**
```
RH → intranet → crea expediente
RH → pide cuenta a TI (por ahora por correo/teléfono; después vía ticket)
TI → /admin → crea cuenta (temporal generada) → asigna roles extra
RH → expediente → campo "Cuenta de acceso" (lista solo cuentas no vinculadas)
Empleado → entra con temporal → cambio obligatorio
Olvidó contraseña → avisa a TI → acción "Restablecer contraseña"
Baja → RH da de baja expediente → cuenta se desactiva automáticamente (propuesto, ver P14)
```

### 5.3 TI tiene todos los permisos, sin comodín en código [DECIDIDO]

El rol `TI` recibe automáticamente **cada permiso del catálogo con su alcance más amplio** en `sync_permissions`. Las reglas de bloqueo B1–B3 siguen aplicando a TI.

```python
# apps/authz/management/commands/sync_permissions.py
@transaction.atomic
def handle(self, *args, **opts):
    ti, _ = Role.objects.get_or_create(name="TI", defaults={"is_system": True})
    for code, scopes in PERMISSIONS.items():          # scopes ordenados: ("own","department","all")
        perm, _ = Permission.objects.update_or_create(code=code)
        RolePermission.objects.update_or_create(role=ti, permission=perm,
                                                defaults={"scope": scopes[-1]})
    Permission.objects.exclude(code__in=PERMISSIONS).delete()   # catálogo cerrado
```

### 5.4 Expediente (RH) [DECIDIDO]

```python
# apps/employees/models.py
class Employee(models.Model):
    user = models.OneToOneField("accounts.User", null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="employee")
    employee_number = models.CharField("número de empleado", max_length=20, unique=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    position = models.CharField("puesto", max_length=100)
    department = models.ForeignKey("org.Department", null=True, on_delete=models.PROTECT)
    manager = models.ForeignKey("self", null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="subordinates")
    hire_date = models.DateField("fecha de ingreso")
    is_active = models.BooleanField(default=True)
    class Meta:
        db_table = "employees"
```

- RH define la estructura organizacional (departamento, jefe) → eso determina los alcances `department` y la regla C3. TI define los roles.
- `services.deactivate_employee(actor, employee)`: `authorize(actor, "employees.manage", employee)`, desactiva expediente **y** cuenta vinculada, `log_event`.

### 5.5 Carga de permisos por petición [DECIDIDO]

Sin caché: cada petición calcula los permisos con una consulta. Así un cambio de rol se refleja en el siguiente clic (resuelve el problema de invalidación de la §9.7 de PERMISOS.md).

```python
# apps/authz/loader.py
def load_permissions(user) -> dict[str, str]:
    rows = (RolePermission.objects.filter(role__user_roles__user=user)
            .values_list("permission__code", "scope"))
    result = {}
    for code, scope in rows:
        if code not in result or SCOPE_RANK[scope] > SCOPE_RANK[result[code]]:
            result[code] = scope
    return result

# apps/authz/middleware.py
class PermissionsMiddleware:
    def __init__(self, get_response): self.get_response = get_response
    def __call__(self, request):
        u = request.user
        if u.is_authenticated:
            u.perms = load_permissions(u)
            emp = Employee.objects.filter(user_id=u.id).values("id", "department_id", "manager_id").first()
            u.employee_id = emp["id"] if emp else None
            u.department_id = emp["department_id"] if emp else None
        return self.get_response(request)
```

---

## 6. Sistema de temas [DECIDIDO]

**Todo el aspecto sale de variables CSS.** Cambiar unas pocas cambia todo el sitio.

```
static/css/tokens.css          # valores por defecto (marca)
static/css/bootstrap-bridge.css  # conecta tokens → componentes de Bootstrap (una sola vez)
static/css/app.css             # estilos propios: SOLO var(--…)
static/css/themes/<slug>.css   # cada tema sobrescribe solo lo que cambia
static/img/themes/<slug>/      # fondo.webp, logo.svg…
```

```css
/* tokens.css */
:root {
  --color-primary: #0b5cab; --color-bg: #f5f7fa; --color-surface: #fff; --color-text: #1f2937;
  --font-base: "Inter", system-ui, sans-serif; --radius: .5rem;
  --bg-image: none; --logo: url("../img/logo.svg");
}
body { background: var(--color-bg) var(--bg-image) center / cover fixed;
       color: var(--color-text); font-family: var(--font-base); }

/* bootstrap-bridge.css — Bootstrap compila colores por componente */
:root { --bs-primary: var(--color-primary); --bs-body-bg: var(--color-bg); --bs-border-radius: var(--radius); }
.btn-primary { --bs-btn-bg: var(--color-primary); --bs-btn-border-color: var(--color-primary); }

/* themes/navidad.css */
[data-theme="navidad"] {
  --color-primary: #b91c1c;
  --bg-image: url("../../img/themes/navidad/fondo.webp");
}
```

```python
# apps/core/models.py
class Theme(models.Model):
    slug = models.SlugField(unique=True)          # debe existir static/css/themes/<slug>.css
    name = models.CharField(max_length=80)
    starts_on = models.DateField(null=True, blank=True)
    ends_on = models.DateField(null=True, blank=True)
    forced = models.BooleanField(default=False)   # activar ya, ignorando fechas

# apps/core/context_processors.py
def theme(request):
    today = date.today()
    t = (Theme.objects.filter(forced=True).first()
         or Theme.objects.filter(starts_on__lte=today, ends_on__gte=today).first())
    return {"theme_slug": t.slug if t else None}
```

`base.html`: `<html lang="es" data-theme="{{ theme_slug }}">` + carga `tokens.css`, `bootstrap-bridge.css`, `app.css` y, si hay tema, `themes/<slug>.css`.

- **Por código:** crear `themes/<nuevo>.css` (3–10 variables) + imágenes.
- **Por configuración:** TI programa fechas o fuerza un tema en `/admin`.
- **Garantía:** test de pytest que falla si encuentra colores fijos (`#abc`, `rgb(`) en `app.css` o `templates/` fuera de `tokens.css` y `themes/`.

---

## 7. Cambios acordados a `PERMISOS.md` (pendientes de aplicar)

| Sección | Cambio |
|---|---|
| General | Mover a `docs/PERMISOS.md`. Rutas `src/auth/*.ts` → `apps/authz/*.py`. El SQL de §9.3 usa `$1` (PostgreSQL); con el ORM deja de aplicar |
| §2 Modelo | Separar `users` (cuenta: email, password, is_active, is_staff, must_change_password) de `employees` (expediente: user_id NULL único, employee_number, nombres, puesto, department_id, manager_id → employees.id, hire_date, is_active). `department_id` y `manager_id` salen de `users`. `scope` como `ENUM('own','department','all')` |
| §3 Catálogo | **Eliminar** `users.manage`, `roles.manage`, `audit.view` (pasan a consola de TI). `users.view` → **`employees.view`** (own, department, all). **Nuevo** `employees.manage` (all). **Nuevo** `tickets.comment` (own, department, all) — faltaba para C1. Posible `employees.view_sensitive` (ver P5) |
| §4 Recursos | "Usuario" → **Empleado**: dueño `employee.user_id`, depto. `employee.department_id`. Vacaciones y documentos: depto. del expediente del dueño |
| §5 | Sin cambios. Añadir nota: `authorize` nunca evalúa `is_superuser`/`is_staff` |
| §6 | B2 se aplica en la consola (inline de roles). C3/C4: jefe directo = `solicitante.employee.manager.user_id == actor.id`. C4 usa `employees.view` |
| §7 Matriz | Reemplazar por la tabla de abajo. Columna `Admin` → `TI`, generada por `sync_permissions` |
| §9.6 | Sin `GET /me/permissions`: plantillas usan `request.user.perms` |
| §9.7 | Sin caché: permisos calculados por petición |
| §10 | Añadir: `users.reset_password`, altas/bajas de expedientes, cambios de departamento/jefe. Cambios en consola quedan en `django_admin_log` |
| §11 | Crear departamentos, asignar roles: TI en `/admin`. Asignar empleados a departamentos/jefes: RH en la intranet |
| §12 Tests | Test 1: "Inactivo con rol TI". Test 13: B2 se prueba en la consola |
| §13 | Añadir prohibiciones: `is_superuser` en lógica de negocio, `Group`/`Permission` de Django, `Model.objects` en vistas, colores fijos fuera de tokens/temas |
| Nueva regla | Solo personal de TI tiene `is_staff = True` |

**Matriz nueva (§7):**

| Permiso | Empleado | Jefe | RH | Soporte (área) | Comunicación | TI |
|---|---|---|---|---|---|---|
| employees.view | own | department | all | | | all |
| employees.manage | | | all | | | all |
| vacations.request | own | | | | | own |
| vacations.view | own | department | all | | | all |
| vacations.approve | | department | all | | | all |
| documents.view | own | | all | | | all |
| documents.manage | | | all | | | all |
| tickets.create | own | | | | | own |
| tickets.view | own | | | department | | all |
| tickets.comment | own | | | department | | all |
| tickets.assign | | | | department | | all |
| tickets.update_status | | | | department | | all |
| tickets.comment_internal | | | | department | | all |
| contents.view | own | | | | | own |
| contents.publish | | | | | all | all |
| module.rh.access | | | all | | | all |

---

## 8. Herramientas del entorno y cómo encajan

El usuario usa: **Claude Code con su suscripción**, **gentle-ai**, **gentle-shell**, **engram**, **spec-kit**, y quiere usar **ODD**, **ego-browser** y bocetos de **Stitch AI**.

Hallazgos (leídos de los README el 2026-11-29; verificar con las versiones instaladas):
- **gentle-ai**: CLI en Go que configura agentes existentes (incluye Claude Code): skills, lista de bloqueo de archivos sensibles (`~/.ssh`, `.env`), respaldos de configuración, personas, Context7 opcional, CodeGraph. Comandos: `gentle-ai`, `gentle-ai doctor` (solo lectura), `gentle-ai review mode disable` (desactiva **RDD**, revisión por "recibos", activada por defecto y consume tokens). El README **no detalla qué archivos escribe en Claude Code** → revisar `~/.claude/` tras ejecutarlo.
- **ODD = Organic Driven Development** (gentle-ai): cambios pequeños se hacen inline; trabajo grande/no reanudable recibe **un documento de feature** recuperable, reflejado en engram; test-first por defecto.
- **gentle-shell**: workspace **nativo de Pi** (otro agente), **no de Claude Code**. Ver P1.
- **engram**: memoria persistente (binario Go + SQLite en `~/.engram/engram.db`, MCP). Setup recomendado: `engram setup claude-code` (registra MCP + plugin con hooks `PreToolUse`/`UserPromptSubmit`, recuperación tras compactación y skill del protocolo de memoria). Fijar proyecto con `engram init intranet_lc` → `.engram/config.json`. Herramientas clave: `mem_context`, `mem_search`, `mem_save` (con `topic_key` estable, p. ej. `architecture/authz`), `mem_session_summary`. `engram sync` exporta a `.engram/` para llevar memorias entre equipos vía git (**nunca** `--include-prompts`).

**División de responsabilidades propuesta** (confirmar, P2):

| Herramienta | Rol | No hace |
|---|---|---|
| spec-kit | Fuente de verdad del qué/cómo: constitución, specs, planes, tareas en `specs/` (git) | Memoria de sesiones |
| ODD | Solo cambios pequeños **fuera** de una spec (bugs, ajustes) | Documentos de feature para lo que ya tiene spec |
| engram | Memoria entre sesiones: decisiones, problemas, resumen de cierre | Duplicar specs (solo apunta a ellas) |
| gentle-ai | Configuración de Claude Code | — |

Regla: **si está en `specs/`, no se duplica en engram.**

### 8.1 Stitch + ego-browser

- Stitch exporta HTML con **Tailwind**; el stack usa Bootstrap → los bocetos son **referencia visual, no código a copiar**.
- Se guardan en `design/mockups/<NNN-spec>/` (HTML + PNG) y se enlazan desde `spec.md` en cada historia con interfaz.
- Una sola vez (spec 001): extraer de Stitch paleta/tipografía/radios → `design/tokens.md` → `static/css/tokens.css`.
- Skill `mockup-to-template` convierte estructura a Django + Bootstrap + tokens.
- Al cerrar **cada historia** (no cada tarea), subagente `ui-verifier`: levanta servidor dev, con **ego-browser** abre la página, inicia sesión con usuario de prueba, recorre el flujo y compara contra el PNG → lista corta de diferencias.
- Tests funcionales: cliente de pruebas de Django (rápido). Navegador solo para aceptación visual. Con ego-browser: primero texto/estructura; capturas solo para comparación final.

---

## 9. Alcance de la v1 (specs en orden)

| Spec | Contenido | Depende |
|---|---|---|
| **001-fundacion** | Esqueleto Django, settings por entorno, MySQL, layout base, **tokens CSS y temas base**, pytest + ruff, Makefile, CI | — |
| **002-autenticacion** | Login con correo, logout, cambio obligatorio, consola de TI (alta/restablecer) | 001 |
| **003-organizacion** | Departamentos + modelo de expediente (administrable por TI) | 002 |
| **004-autorizacion** | Catálogo, roles, `authorize`, `scope_filter`, `sync_permissions`, tests §12 | 003 |
| **005-expedientes-rh** | Pantallas de RH: altas, bajas, cambios de área/jefe, vincular cuenta | 004 |
| **006-documentos** | Subir/listar/descargar documentos del expediente con permisos y auditoría | 005 |
| **007-temas-temporada** | Temas por fecha configurables en consola | 001 |

Fuera de v1: vacaciones, tickets, contenidos, IA.

---

## 10. Constitución propuesta (`/speckit.constitution`)

1. **Spec primero para funcionalidades.** Toda funcionalidad nueva requiere spec aprobada. **Excepción:** bugs y ajustes pequeños van por ODD sin spec, si no crean modelos/migraciones ni pantallas o flujos nuevos, no cambian permisos y no agregan dependencias (criterio completo en `AGENTS.md`). Si código y spec difieren, se corrige uno de los dos en el mismo commit/PR.
2. **TDD obligatorio.** Tests antes de la implementación en cada tarea, también en cambios ODD (test que reproduce el bug primero). (Importante: en las plantillas de spec-kit los tests son opcionales; la constitución debe exigirlos para que `/speckit.tasks` los genere primero.)
3. **Simplicidad.** Stack fijo: Python, Django, MySQL, HTMX, Bootstrap. Toda dependencia nueva requiere justificación en `plan.md`.
4. **Permisos.** `docs/PERMISOS.md` es vinculante: una sola puerta (`authorize`), listados con `scope_filter`, denegar por defecto.
5. **Capas.** Vistas delgadas; lecturas en `selectors`, escrituras en `services`; nunca `Model.objects` en vistas.
6. **Interfaz.** Prohibido colores/fuentes fijos fuera de tokens y temas. Bocetos de Stitch = referencia visual.
7. **Seguridad.** El agente nunca toca BD ni servidores de producción ni lee `.env`. Solo TI tiene `is_staff`.
8. **Auditoría.** Acciones de la §10 de PERMISOS.md siempre se registran.
9. **Convenciones.** Interfaz en español; código en inglés; specs y comentarios en español. Conventional Commits; con ID de tarea si viene de spec-kit, sin ID si es ODD.
10. **Definición de terminado.** Tests en verde, ruff limpio, cobertura `authz` 100% y resto ≥ 80% (confirmar, P16), spec/tareas actualizadas.

---

## 11. Configuración de Claude Code (propuesta)

**CLAUDE.md (~60 líneas, se carga en cada sesión):** qué es el proyecto (3 líneas), comandos (`make test/lint/run/migrate`), 5–8 reglas no negociables, **dónde leer según la tarea** como rutas (no `@importaciones`, que cargan siempre), flujo y rituales de sesión. CLAUDE.md por carpeta cuando haga falta (p. ej. `apps/authz/CLAUDE.md`).

**Skills (`.claude/skills/`):** `django-module`, `authz-guard`, `mockup-to-template`, `theme-create`.

**Subagentes (`.claude/agents/`):** `test-runner` (Haiku; devuelve solo fallos), `ui-verifier` (Sonnet; ego-browser vs boceto). Verificar que no dupliquen los de gentle-ai.

**Hooks (`.claude/settings.json`):**
- `PostToolUse` Edit/Write `*.py` → `ruff format` + `ruff check --fix`.
- `PreToolUse` Edit/Write → bloquear `.env*`, `private_media/`, `deploy/**/prod*`, migraciones ya aplicadas en `main`.
- `PreToolUse` Bash → bloquear `git push --force`, push a `main`, `mysql -h <prod>`, `rm -rf`.
- Revisar que no choquen con los hooks del plugin de engram ni con lo que instale gentle-ai.

**Permisos:** permitir `pytest`, `python manage.py` (excepto `flush`/`dbshell`), `ruff`, `git status/diff/log/add/commit`, `specify`. Denegar lectura de `.env*`, `git push` (lo hace el usuario), conexiones a BD de producción.

**Plugins/MCP:** engram (sí), Context7 (opcional, solo bajo demanda), ego-browser (skill). **No** instalar MCP de MySQL.

### 11.1 Git

- Repo privado; `main` protegida, solo merges por PR.
- Una rama por spec (spec-kit la crea: `001-fundacion`).
- Un commit por tarea (test + implementación): `feat(auth): T014 login con correo`.
- Un PR por spec enlazando `specs/NNN/spec.md`. Estrategia squash vs merge: P13.
- Tags por versión (`v0.1.0` al terminar v1).
- `.gitignore`: `.env`, `private_media/`, `.venv/`, `__pycache__/`, `*.sql`.
- El usuario hace `push`, no el agente.

### 11.2 Flujo para ahorrar tokens y no perder contexto

Cada comando de spec-kit lee sus entradas de archivos → **sesión limpia es más barata que conversación larga**.

```
UNA VEZ:  Sesión (Opus): /speckit.constitution → revisar → commit
POR SPEC (una sesión por fase, /clear entre fases):
  1 (Opus):   /speckit.specify → /speckit.clarify → revisar spec.md → commit
  2 (Opus):   /speckit.plan → revisar plan.md → commit
  3 (Sonnet): /speckit.tasks → /speckit.analyze → revisar tasks.md → commit
  4..n (Sonnet): /speckit.implement por FASE de tasks.md
       tests rojo → verde → ruff → commit por tarea → ui-verifier al cerrar historia
  Final: PR → revisar → merge
```

- **Inicio de sesión:** `mem_context` (engram) → leer casillas de `tasks.md` activo → no leer nada más hasta necesitarlo.
- **Cierre:** marcar tareas + commit → `mem_session_summary` → `/clear` (evitar `/compact` salvo a mitad de tarea).
- Modelo por fase: Opus especificar/planear, Sonnet implementar, Haiku test-runner.
- Salida de tests corta (`pytest -q -x --tb=short`), mejor vía `test-runner`.
- Indicar al agente qué archivos leer; no pedir que explore. No pegar bocetos/logs completos: pasar rutas.

---

## 12. Decisiones pendientes

| # | Pregunta | Afecta |
|---|---|---|
| ~~P1~~ | **Resuelto:** gentle-shell (Pi) + gentle-ai + engram | Todo el setup |
| ~~P2~~ | **Resuelto:** spec-kit para features; ODD solo cambios pequeños | Flujo |
| ~~P3~~ | **Resuelto:** app en NAS con Docker Compose; MySQL en Windows Server (versión por confirmar) | Despliegue |
| P4 | ¿Servidor app y BD en la **misma LAN**? | TLS, caché de sesiones |
| P5 | ¿El expediente lleva **datos sensibles** (salario, NSS, CURP, cuenta bancaria, domicilio)? → `employees.view_sensitive` solo RH y TI | Spec 003/005, PERMISOS |
| P6 | **Documentos electrónicos:** tipos, metadatos, tamaño máximo, formatos, versiones, vencimientos, ¿firma electrónica? | Spec 006 (alcance) |
| P7 | ¿Documentos solo del expediente o también de la empresa (políticas, manuales)? | Spec 006 / contents |
| P8 | Número de usuarios y concurrencia | Gunicorn workers, `max_connections` |
| ~~P9~~ | **Resuelto:** GitHub privado (CI con GitHub Actions) | Git, CI |
| ~~P10~~ | **Resuelto:** desarrolla solo → PR por spec como registro, sin revisor obligatorio | Reglas de PR/revisión |
| P11 | Retención de datos personales (ley aplicable, expedientes de bajas) | Spec 005/006 |
| P12 | ¿Carga inicial desde Excel de RH? Lista inicial de departamentos y cuáles reciben tickets | Spec 003/005 |
| ~~P13~~ | **Resuelto:** merge normal (conserva un commit por tarea) | Git |
| P14 | ¿Al dar de baja un expediente se desactiva la cuenta automáticamente? (propuesto: sí) | Spec 005 |
| ~~P15~~ | **Resuelto:** sí, `.engram/` en git, nunca `--include-prompts` | Continuidad |
| P16 | Umbrales de cobertura (propuesto: authz 100%, resto 80%) | Constitución |
| P17 | Manual de marca (logo, colores, tipografía) y si Stitch define el sistema visual completo | Spec 001 |

---

## 13. Checklist de preparación del entorno (siguiente fase)

1. **Verificar herramientas** (Windows, PowerShell): `gentle-shell --version`, `gentle-ai doctor`, `engram doctor`, `uv --version`, `specify check`, `uv python install 3.13`, `docker --version`, `git --version`. Ver sección 15.5 para el orden actualizado.
2. **Revisar lo que gentle-ai/engram escribieron** en `~/.claude/` (CLAUDE.md global, settings, hooks, skills, agentes) para no duplicar ni contradecir.
3. `git init` en `intranet_lc/`, `.gitignore`, primer commit con `PERMISOS.md` y este archivo.
4. `specify init --here --ai claude` (confirmar flags con `specify init --help`).
5. `engram init intranet_lc`.
6. Mover `PERMISOS.md` → `docs/PERMISOS.md` y aplicar cambios de la sección 7.
7. Crear `docs/ARQUITECTURA.md` (derivado de secciones 2–6) y ADRs iniciales.
8. Crear `CLAUDE.md`, `.claude/settings.json` (permisos + hooks), skills y subagentes (sección 11).
9. `/speckit.constitution` con los artículos de la sección 10 (ajustados a las respuestas de la sección 12).
10. `/speckit.specify` para **001-fundacion**.

---

## 14. Historial de decisiones (por qué se llegó aquí)

1. Primera propuesta (NestJS + React + Prisma + Redis + MinIO + FastAPI) → **rechazada por exceso de tecnologías**.
2. Se eligió Django monolítico + HTMX + Bootstrap + MySQL; IA como módulo Python del mismo proyecto.
3. BD en servidor separado → se añadieron consideraciones de red, conexión persistente y respaldos dobles.
4. Login inicial con throttle/Argon2/service propio → **simplificado** a vistas nativas de Django por estar detrás de WatchGuard.
5. Correo como identificador, sin verificación ni envío → recuperación de contraseña la hace un administrador; contraseña temporal + cambio obligatorio.
6. Jefes no administran nada → administración solo TI, usando el admin de Django como consola; se eliminan `users.manage`/`roles.manage` del catálogo.
7. RH mantiene el expediente; TI tiene todo (vía `sync_permissions`, sin comodín en `authorize`).
8. Se definió sistema de temas con tokens CSS + modelo `Theme` por fechas.
9. Se definió el flujo spec-kit + TDD + engram con sesiones cortas por fase.
10. **2026-11-30:** se eligió gentle-shell (Pi) como agente; `PERMISOS.md` v2 aplicado; despliegue en NAS con Docker Compose (antes: "sin Docker en producción").

---

## 15. Actualización 2026-11-30 (prevalece sobre lo anterior)

### 15.1 Agente y herramientas

- **Agente: gentle-shell (Pi)**, no Claude Code. Todo lo de la sección 11 se traduce a Pi: `AGENTS.md` en lugar de `CLAUDE.md`; skills, permisos y bloqueos en la configuración de Pi; perfil de modelos fijado al repo en `.pi/gentle-ai/profile.json`.
- **spec-kit:** `specify init --here --integration pi` (scripts PowerShell por defecto en Windows). `taskstoissues` no funciona en Pi (sin MCP); no se usa.
- **gentle-ai v4 ya no tiene agentes `sdd-*`** (SDD retirado; trabaja con ODD). No hay choque con spec-kit. Si quedan `~/.claude/agents/sdd-*.md` de la v3, están obsoletos.
- `PERMISOS.md` v2 ya está en `docs/PERMISOS.md` (copia vieja eliminada).
- **`AGENTS.md` creado** (equivale al CLAUDE.md de la §11), con el criterio de cuándo un cambio va por ODD y cuándo por spec-kit.
- **Sin `Makefile`:** `make` no existe en Windows. Los comandos se corren con `uv run ...` (igual en Windows y macOS).
- Repo inicializado: git (`main`), spec-kit para Pi con scripts `sh` (Pi usa Git Bash en Windows; sirven igual en la MacBook), engram fijado a `intranet_lc`.

### 15.2 Perfil de modelos (plan Pro: Opus 5.5, Sonnet 5.5, Haiku 5.5; Fable no incluido)

| Rol | Modelo · esfuerzo |
|---|---|
| Orquestador | Sonnet 5.5 · medium (Opus 5.5 · high en sesiones de specify/plan) |
| Explorer (`gentle-ai-explore`) | Haiku 5.5 · low |
| Worker (`gentle-ai-worker`) | Sonnet 5.5 · medium |
| Verify (`gentle-ai-verify`) | Opus 5.5 · high (distinto modelo que el worker) |
| General delegation | Sonnet 5.5 · medium |
| Revisión Readability | Sonnet 5.5 · medium |
| Revisión Reliability / Resilience | Sonnet 5.5 · high |
| Revisión Risk | Opus 5.5 · high |
| Refuter / validator | Sonnet 5.5 · high |

Verificar en la vista de agentes que cada subagente corre con el modelo asignado.

### 15.3 Infraestructura

- **App en un NAS** con Docker Compose (Container Manager o equivalente). El NAS ya corre otro proyecto con tecnologías similares en contenedores con Compose → **reutilizar ese `compose.yml`/`Dockerfile` como plantilla** (pedirlo a TI).
- **RAM del NAS: ~4 GB**, compartida con DSM/QTS y con el otro proyecto. Por eso:
  - Gunicorn con **2 workers** (subir solo si P8 lo exige).
  - `mem_limit` en el contenedor de la app (p. ej. 512 MB) para no afectar al otro proyecto.
  - Nginx en imagen alpine (consume muy poco) o, mejor, el proxy inverso del NAS si existe → un contenedor menos.
  - **La IA (fase futura) no puede correr modelos locales en el NAS:** usar una API externa o un servidor aparte.
- **MySQL 8.4 en Windows Server** (versión de Windows por confirmar), sin Docker. Zonas horarias: importar el SQL de zonas horarias de MySQL.
- `private_media/`: carpeta compartida del NAS montada como volumen; se respalda con las herramientas del NAS.
- Desarrollo: Docker Desktop para probar la misma imagen (revisar licencia: gratis solo con < 250 empleados y < 10 M USD de ingresos). Sin licencia: MySQL nativo en Windows y probar la imagen en el NAS.

### 15.3b Convenciones de HTMX (para que escale)

- **Un parcial por componente**, con guion bajo (`_fila.html`, `_formulario.html`), en `apps/<modulo>/templates/<modulo>/`. Todos son `.html`; no existen archivos `.htmx`.
- **La página completa incluye sus parciales** con `{% include %}`: el HTML de cada componente existe en un solo lugar.
- **Una vista, dos respuestas:** si la petición trae `HX-Request`, devuelve el parcial; si no, la página completa. Se lee la cabecera directamente (sin `django-htmx`, para no agregar dependencia).
- Permisos, validación y auditoría siguen en `services`/`authorize`; HTMX solo cambia qué fragmento se devuelve.
- **Salidas si una pantalla necesita más interactividad** (en este orden, cada una justificada en `plan.md`): Alpine.js (un archivo, sin build) → componente JS aislado solo para esa pantalla → Django REST Framework sobre los mismos `services` (app móvil o API para terceros).
- Estas convenciones van en `AGENTS.md` (regla 5) y en la skill `django-module`.

### 15.4 Pendientes nuevos

| # | Pregunta |
|---|---|
| P18 | Marca/modelo del NAS y si tiene proxy inverso con HTTPS integrado |
| P19 | Versión de Windows Server para MySQL |
| P20 | ¿La agencia tiene licencia de Docker Desktop? |
| P21 | Conseguir el `compose.yml` / `Dockerfile` del proyecto que ya corre en el NAS |

### 15.5 Siguiente paso

Instalar/verificar herramientas (uv, Python 3.13, Docker Desktop o MySQL local, gentle-shell, engram, spec-kit) → responder P9, P10, P13, P15 → `git init` → `specify init --here --integration pi` → `engram init intranet_lc` → configuración de Pi → `docs/ARQUITECTURA.md` → `/speckit.constitution` → spec 001-fundacion.
