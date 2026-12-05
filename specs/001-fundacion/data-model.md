# Data Model: Fundación

## accounts.User (`db_table = "users"`)

Hereda de `AbstractUser` con `username = None`.

| Campo | Tipo | Regla |
|---|---|---|
| `email` | `EmailField("correo", unique=True)` | Identificador (`USERNAME_FIELD`). Sin espacios y en minúsculas (`save()` y manager); único tras normalizar (FR-010). |
| `first_name`, `last_name` | heredados | Opcionales. |
| `password` | heredado | Hash de Django. |
| `is_active` | heredado | Cuenta activa/inactiva. |
| `is_staff`, `is_superuser` | heredados | Solo acceso a `/admin`; nunca en lógica de negocio. `create_superuser` los activa (FR-011). |
| `last_login`, `date_joined` | heredados | — |

- `REQUIRED_FIELDS = []`: `createsuperuser` pide solo correo y contraseña.
- `UserManager` (`use_in_migrations = True`): `create_user` y `create_superuser` normalizan el correo y rechazan uno vacío.
- Sin relaciones en esta spec (empleados: spec 003; roles: spec 004).
- `accounts/0001_initial` es la primera migración del proyecto; `AUTH_USER_MODEL = "accounts.User"` se declara antes de migrar.
- Sin estados ni auditoría (PERMISOS §10 aún no aplica).
