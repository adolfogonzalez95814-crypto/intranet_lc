# Data Model: Autenticación

`accounts.User` no cambia (spec 001). Solo se agrega un modelo.

## audit.AuditLog (`db_table = "audit_log"`)

| Campo | Tipo | Regla |
|---|---|---|
| `id` | `BigAutoField` | — |
| `user` | `ForeignKey(User, null=True, blank=True, on_delete=SET_NULL, related_name="+")` | Quién actuó; nulo en tareas del sistema. |
| `action` | `CharField(64)` con índice | Del catálogo de PERMISOS §10, p. ej. `users.reset_password`. |
| `entity` | `CharField(64)` | Tipo de entidad afectada, p. ej. `user`. |
| `entity_id` | `CharField(64, blank=True)` | Identificador de la entidad. |
| `result` | `CharField(8)` con `choices` `ALLOW` / `DENY` | — |
| `data` | `JSONField(default=dict)` | Datos adicionales; **nunca** contraseñas. |
| `created_at` | `DateTimeField(auto_now_add=True)` con índice | — |

- Orden por defecto `-created_at`.
- Solo se escribe con `apps.audit.services.log_event(user, action, entity, entity_id="", result="ALLOW", data=None)`.
- En la consola de TI es de solo lectura (sin alta, cambio ni borrado).
- Migración `audit/0001_initial` (depende de `accounts/0001_initial`).
