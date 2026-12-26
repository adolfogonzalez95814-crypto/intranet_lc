# Data Model: Usuarios en sistema (006)

**No hay tablas ni columnas nuevas.** Una migración de datos agrega un permiso. Decisiones en
[research.md](research.md).

## accounts.User (ya existe)

| Campo | Uso en la 006 |
|---|---|
| `username` | se muestra, se busca y ordena la lista; reglas de la 003 |
| `first_name`, `last_name` | solo se muestran y se editan si la cuenta no tiene empleado; con empleado se conservan sin mostrarse |
| `is_active` | "Activas" o "Desactivadas" |
| `last_login` | último acceso; vacío es "Nunca ha entrado". No lo escribe esta spec |
| `password` | solo se escribe con una clave generada; nunca se lee ni se muestra |

`display_name` (calculado): nombre del empleado → nombre de la cuenta → nombre de usuario.

### Estados

| Estado | Entra | Menú ⋮ | Menú ⋮ en la cuenta propia |
|---|---|---|---|
| Activa | sí | Editar, Restablecer contraseña, Desactivar | Editar |
| Desactivada | no | Editar, Activar | — |

| Operación | Efecto en contraseña y sesiones | Se niega o se rechaza si |
|---|---|---|
| Alta | contraseña inicial | el usuario existe; el empleado tiene cuenta o está dado de baja |
| Editar usuario o roles | ninguno; los roles valen en el siguiente clic | son los roles propios (B2); los roles o el estado cambiaron con la ventana abierta |
| Cambiar o quitar el empleado | contraseña nueva; se cierran las sesiones | es la cuenta propia y ya tiene empleado |
| Vincular un empleado a una cuenta sin él | ninguno | el empleado tiene cuenta o está dado de baja |
| Restablecer contraseña | contraseña nueva; se cierran las sesiones | es la cuenta propia (B7); la cuenta está desactivada |
| Desactivar | se cierran las sesiones | es la cuenta propia (B7) |
| Activar | conserva la contraseña | el empleado está dado de baja |

"Se niega" (B2, B6, B7 y el empleado propio) es 403 con registro `DENY`. "Se rechaza" es un mensaje en la
ventana, sin registro. Repetir una activación o desactivación ya hecha no escribe ni audita: se informa.

## Mensajes nuevos

| Dónde | Mensaje |
|---|---|
| Empleado, sin elegir | "Seleccione un empleado o "Sin empleado"." |
| Restablecer en una cuenta desactivada | "Esta cuenta está desactivada; actívela primero." |
| Aviso al guardar una edición | "Cambios guardados." |
| Aviso al desactivar o activar | "Cuenta desactivada." o "Cuenta activada." |
| Repetir una operación ya hecha | "Esta cuenta ya está desactivada." o "Esta cuenta ya está activa." |

Los demás salen de la spec, de la 003 a la 005 o de la sección 006 de `design/mockups/README.md`.

## authz

- **Permiso** `users.manage`, alcance `all`. Migración `0005_users_manage`: lo crea y lo da al rol con
  `system_key="it"`; no toca otros roles, cuentas ni vínculos (FR-028) y no registra auditoría.
- **Regla B6** en `BLOCK_RULES`, sin tipo de recurso: niega `users.manage` a quien no tenga el rol TI.
- **Recurso** `user`: dueño, la propia cuenta; sin departamento.
- **Datos por petición** (`load_access`, dos consultas como hoy): se agregan `is_it` y el nombre del empleado.

## Auditoría (`audit_log`)

Sin acciones nuevas: las mismas de la consola, con la persona de TI como autora.

| Acción | Entidad | Datos | Cuándo |
|---|---|---|---|
| `users.create` | `user` | `values`: usuario, empleado y todos los roles | alta |
| `users.update` | `user` | `changes` con anterior y nuevo | edición con cambios, activar, desactivar |
| `users.reset_password` | `user` | — | restablecer; y además del `users.update`, al cambiar o quitar el empleado |
| `users.manage` | `user` o `endpoint` | `DENY` con permiso, método y ruta | escritura negada |

## Dirección de la lista

`GET /usuarios/`. Un valor inválido se ignora.

| Parámetro | Valores | Inicial |
|---|---|---|
| `q` | texto, hasta 100 caracteres | vacío |
| `rol`, `sucursal`, `departamento` | id existente | todos |
| `estado` | `activas`, `desactivadas` | `activas` |
| `mostrar` | 6, 12, 24, 48 | 12 |
| `pagina` | número; si no existe, la última | 1 |
