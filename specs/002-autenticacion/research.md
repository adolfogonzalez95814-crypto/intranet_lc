# Research: Autenticación

No quedaron `NEEDS CLARIFICATION`. Decisiones:

| Tema | Decisión | Razón | Alternativas |
|---|---|---|---|
| Privado por defecto | `django.contrib.auth.middleware.LoginRequiredMiddleware` (Django 5.1+) y `@login_not_required` en las vistas públicas | Nativo; FR-010 sale gratis; sin dependencia | Middleware propio con lista de URLs |
| Marca de la salud | `health` pasa de `is_public = True` (001) a `@login_not_required`; se elimina `is_public` | Una sola marca, la nativa | Leer `is_public` en un middleware propio |
| Vistas de acceso | `LoginView` (con `LoginForm`), `LogoutView` y `PasswordChangeView` nativas | Logout ya es solo POST desde Django 5.0; ARQUITECTURA §7 | Vistas propias |
| Correo normalizado | `LoginForm.clean_username` (strip + minúsculas) de ARQUITECTURA §11.1 | Una línea; el campo sigue llamándose `username` | Backend de autenticación propio |
| Mensaje genérico | `LoginForm.error_messages["invalid_login"]` = "Correo o contraseña incorrectos"; `inactive` se iguala al mismo texto | FR-003 | Mensajes distintos |
| Contraseña mostrada una vez | `messages.warning` en `save_model` / acción; el almacenamiento de mensajes la consume al renderizar | Sin tabla ni campo nuevo; no entra a `LogEntry` (su mensaje de cambio se arma aparte) | Guardarla temporalmente en sesión o BD |
| Alta sin contraseña | `UserAdmin.add_form` propio (`email`, `first_name`, `last_name`) y `save_model` que genera la clave | FR-016/FR-017 | Formulario nativo con `password1/2` |
| Cierre de sesiones al restablecer | El cambio de `password` invalida el hash de sesión de Django: la sesión muere en la siguiente petición | Sin borrar filas de sesión; cubre FR-018 y el caso de TI sobre sí mismo | Borrar sesiones a mano |
| Auditoría atómica | `reset_password` en `apps/accounts/services.py` dentro de `transaction.atomic()` junto con `log_event` | Edge case "ambas cosas o ninguna" | Auditar después de guardar |
| `AuditLog` inmutable | Admin con `has_add/change/delete_permission = False`; sin más API de escritura que `log_event` | FR-022 | Triggers de BD (excede el alcance) |
| Generador de claves | Generador criptográfico de la biblioteca estándar (`secrets`) sobre un alfabeto sin caracteres ambiguos, 12 caracteres | Se dicta de viva voz o se copia | `get_random_string` (incluye ambiguos) |
| Mostrar/ocultar contraseña | Unas líneas en `static/js/app.js` que alternan `type` | FR-027; el art. III lo permite por la spec; es estado de cliente (HTMX no aplica) | Sin botón (la spec lo exige) |
| `seed_dev` | Comando en `apps/accounts/management/commands/seed_dev.py`; crea por correo si no existe; lee `settings.DEBUG` | FR-024/FR-025 | Fixtures (no hashean contraseñas) |
