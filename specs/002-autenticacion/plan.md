# Implementation Plan: Autenticación (login, logout y cuentas desde la consola de TI)

**Branch**: `002-autenticacion` | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: `specs/002-autenticacion/spec.md`

## Summary

Vistas nativas de Django para entrar, salir y cambiar la contraseña con correo normalizado;
`LoginRequiredMiddleware` para que todo sea privado salvo el acceso y `/salud/`; sesión de 9 h que
muere al cerrar el navegador; consola de TI con alta sin contraseña (clave generada y mostrada una
vez) y acción "Restablecer contraseña" auditada; nueva app `apps/audit` (`AuditLog` + `log_event`);
comando `seed_dev`; layout base con nombre y cierre de sesión reales. Decisiones en
[research.md](research.md).

## Technical Context

**Language/Version**: Python 3.13 · Django 5.2 LTS (fijo)
**Primary Dependencies**: las de la 001; **ninguna nueva**
**Storage**: MySQL 8.4. Modelo nuevo: `audit.AuditLog` (→ [data-model.md](data-model.md)); `User` sin cambios
**Testing**: pytest-django; cobertura ≥ 80 %; `ui-verifier` sobre el login (historia 1)
**Apps afectadas**: `apps/accounts` (forms, urls, views de contraseña, services, admin, comando), `apps/audit` (nueva), `apps/core` (salud pública), `templates/` y `static/`
**Permisos**: ninguno del catálogo (nacen en la 004); consola por `is_staff`
**Constraints**: sin dependencias nuevas; único JS propio nuevo: mostrar/ocultar contraseña (FR-027)

| URL | Método | Acceso | Plantilla / respuesta |
|---|---|---|---|
| `/cuenta/login/` (`accounts:login`) | GET, POST | público (`login_not_required`, nativo en `LoginView`) | `accounts/login.html` sobre `base_public.html` |
| `/cuenta/logout/` (`accounts:logout`) | POST | sesión | redirige a `accounts:login`; GET → 405 |
| `/cuenta/contrasena/` (`accounts:password_change`) | GET, POST | sesión | `accounts/password_change.html` sobre `base.html`; éxito → `core:home` con mensaje |
| `/` (`core:home`) | GET | sesión (antes público) | sin cambios |
| `/salud/` (`core:health`) | GET | público (`@login_not_required`) | JSON sin BD |
| `/admin/` | — | `is_staff` | Django admin: alta sin contraseña, acción "Restablecer contraseña", `AuditLog` de solo lectura |

## Constitution Check

| Artículo | Resultado |
|---|---|
| I Spec primero | Cumple. |
| II TDD | Cumple: cada tarea de `tasks.md` pone su test en rojo antes. |
| III Stack fijo / JS propio | Cumple: sin dependencias; JS propio solo el botón de mostrar contraseña, pedido por FR-027. |
| IV Permisos | N/A (sin datos de negocio); `is_staff` solo para la consola (PERMISOS §2); ninguna vista de negocio lo lee. |
| V Capas | Cumple: el restablecimiento vive en `accounts/services.py`; la escritura de auditoría en `audit/services.py`; vistas y admin delgados; sin `Model.objects` en vistas. |
| VI Interfaz | Cumple: colores solo por token; `data-ui` según el mapa; el test anti-colores sigue aplicando. |
| VII Seguridad | Cumple: la contraseña mostrada no se registra en auditoría, logs ni `LogEntry`; cookies `Secure` en prod ya fijadas en 001. |
| VIII Auditoría | Cumple: `users.reset_password` vía `log_event()` en un servicio, atómico con el cambio. |
| IX Convenciones | Cumple. |
| X Terminado | Planeado: ruff, cobertura, `ui-verifier` y captura en `capturas/`. |

Re-evaluación tras el diseño: sin violaciones.

## Project Structure

### Documentation (this feature)

```text
specs/002-autenticacion/
├── spec.md  plan.md  research.md  data-model.md  quickstart.md  tasks.md
├── checklists/  capturas/
```

Sin `contracts/`: la tabla de rutas la sustituye.

### Source Code (repository root)

```text
apps/audit/        __init__.py apps.py models.py services.py admin.py migrations/0001_initial.py tests/
apps/accounts/     forms.py urls.py views.py(solo si hace falta) services.py passwords.py admin.py
                   management/commands/seed_dev.py  templates/accounts/{login,password_change}.html  tests/
apps/core/         views.py (health: login_not_required)
templates/         partials/_sidebar.html (nombre y cierre por POST)
static/css/app.css (estilos del login y la tarjeta de contraseña)  static/js/app.js (+ mostrar/ocultar)
config/            settings/base.py (apps.audit, middleware, LOGIN_*, SESSION_*)  urls.py (+ cuenta/)
tests/             test_routes_private.py
```

## Decisiones de diseño clave

- **Settings** (`base.py`): `apps.audit` en `INSTALLED_APPS`; `LoginRequiredMiddleware` tras `AuthenticationMiddleware`; `LOGIN_URL="accounts:login"`, `LOGIN_REDIRECT_URL="core:home"`, `LOGOUT_REDIRECT_URL="accounts:login"`; `SESSION_COOKIE_AGE=32400`, `SESSION_EXPIRE_AT_BROWSER_CLOSE=True`. Las cookies `Secure` de prod ya existen (001).
- **Errores sin sesión (spec, supuestos)**: los handlers 403/404/500 y `csrf_failure` no pasan por `process_view`, así que siguen públicos sin marca.
- **LoginForm**: hereda de `AuthenticationForm`; `clean_username` normaliza; `error_messages` con el texto único de FR-003 para credenciales y cuenta inactiva; widgets con los atributos `data-ui` del mapa (`email-input`, `password-input`).
- **Plantilla de acceso**: `base_public.html` extendida con bloque propio sin barra lateral; barra superior, columna de bienvenida y tarjeta según los criterios visuales 1–7; clases nuevas en `app.css` con solo `var(--…)`; `data-ui` de los 19 elementos del mapa; `next` oculto (`LoginView` ya ignora destinos externos vía `url_has_allowed_host_and_scheme`).
- **Cambio de contraseña**: `PasswordChangeView` con `success_message` (`SuccessMessageMixin`) y `success_url=core:home`; `update_session_auth_hash` ya lo hace la vista nativa. Plantilla sobre `base.html`, `data-ui` `password-change-form` y `password-change-submit` (se agregan al mapa de `design/mockups/README.md`).
- **Contraseña inicial / restablecida**: `accounts/passwords.py::generate_password(length=12)`. El alta pasa por la consola, así que `UserAdmin.save_model` (solo al crear) llama a `set_password(generate_password())` y emite `messages.warning` con la clave. `services.reset_password(actor, user)` en `transaction.atomic()`: genera clave, `set_password`, `save`, `log_event(actor, "users.reset_password", "user", user.pk, "ALLOW")`; devuelve la clave. La acción del admin la muestra por mensaje; no la guarda ni la registra. El mensaje de `LogEntry` del alta se fija sin la clave.
- **Admin**: `add_form` con `email`, `first_name`, `last_name`; duplicado sin distinguir mayúsculas lo rechaza el modelo normalizado (`unique`); `AuditLogAdmin` de solo lectura con filtro por acción.
- **Barra lateral**: `{{ user.get_full_name|default:user.email }}` en `user-name`; "Cerrar sesión" pasa a `<form method="post" action="{% url 'accounts:logout' %}">` con un `<button>` que conserva clases y `data-ui="logout"`.
- **seed_dev**: `ti@dev.local` (`is_staff`, `is_superuser`) y `empleado@dev.local`, contraseñas fijas de desarrollo; si `DEBUG` es falso lanza `CommandError` antes de tocar nada; crea solo los que no existen y siempre imprime los datos.
- **Test de rutas privadas (SC-002)**: recorre el resolvedor de URLs, omite las rutas con parámetros, y comprueba que todas salvo login y salud redirigen al acceso sin sesión.
- **Docs al cerrar**: reemplazar §11.1 de `docs/ARQUITECTURA.md` por la ruta real; agregar `password-change-*` al mapa de mockups; marcar la 002 en `CONTEXTO_PROYECTO.md`.

## Complexity Tracking

Sin dependencias nuevas ni violaciones: tabla vacía.
