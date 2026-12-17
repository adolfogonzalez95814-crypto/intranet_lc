# Research: Organización (003)

Decisiones técnicas de la 003. Formato: decisión, razón, alternativas descartadas.

## R1. Nombre de usuario en `accounts.User`

- **Decisión**: `username = CharField("nombre de usuario", max_length=150, unique=True)` guardado
  con `strip().lower()` (en `save()`, en el manager y en el formulario); validador
  `RegexValidator(r"^[a-z0-9._+-]+\Z")` con mensaje "Use solo letras sin acentos, números y . _ -
  +, sin espacios ni @." aplicado después de normalizar; repetido → "Ya existe un usuario con ese
  nombre de usuario." junto al campo. `USERNAME_FIELD = "username"`,
  `REQUIRED_FIELDS = []`.
- **Razón**: FR-014 pide unicidad sin mayúsculas y que nunca parezca un correo. Guardar en
  minúsculas hace que el `unique` simple baste en cualquier BD. Se limita a ASCII porque la
  intercalación `utf8mb4_0900_ai_ci` de MySQL iguala `josé` y `jose`: aceptar acentos daría choques
  de unicidad que el formulario no anticipa.
- **Alternativas**: `UnicodeUsernameValidator` de Django (acepta "@"); `UniqueConstraint(Lower(...))`
  sin normalizar (guarda variantes de capitalización y complica el login).

## R2. Migración de las cuentas de la 002

- **Decisión**: tres migraciones de `accounts`:
  1. `0002_username_add`: `AddField username` (nulo, sin `unique`), `AddField legacy_email`
     (`EmailField`, `blank=True`, `default=""`), `AlterField email` (sin `unique`, `default=""`).
  2. `0003_username_backfill`: `RunPython(forward, reverse)` atómica. `forward` recorre `User` por
     `date_joined, id`; base = parte antes de la @ en minúsculas, sin acentos (`josé` → `jose`, `ñ` → `n`; NFKD sin marcas
     combinantes), sin caracteres fuera de
     `[a-z0-9._+-]`, `"usuario"` si queda vacía, recortada a `150 − len(sufijo)`; sufijo `2`, `3`…
     hasta que no choque con ningún nombre ya asignado; copia `email` a `legacy_email`. `reverse`
     copia `legacy_email` a `email` y pone `username = None`.
  3. `0004_username_required`: `AlterField username` (obligatorio, `unique`, validador) y
     `RemoveField email`.
  La función de nombres vive dentro de la migración (no importa código de la app, que puede
  cambiar) y se prueba importando el módulo.
- **Razón**: FR-025/026 y SC-009. MySQL hace *commit* implícito en cada DDL: separar el relleno de
  los cambios de esquema permite que un fallo en 0003 no deje columnas a medias, y el orden hace
  reversible todo (`migrate accounts 0001` re-crea `email` sin `unique`, la inversa de 0003 lo
  rellena y la de 0002 restaura `unique`). Conservar `legacy_email` no da acceso (FR-026) y ayuda a
  TI a saber qué empleado vincular a cada cuenta migrada.
- **Alternativas**: borrar el correo sin copia (irreversible); una sola migración (no recuperable en
  MySQL); `django-test-migrations` para probarla (dependencia nueva; `MigrationExecutor` basta).

## R3. ¿Qué pasa con `email` en `AbstractUser`?

- **Decisión**: `email = None` en `User`; `clean()` redefinido sin la normalización de correo de
  `AbstractUser`; propiedad `login_email` que devuelve `employee.email` o `None` (para el admin y la
  barra). `NormalizedEmailField` se queda en `accounts/models.py` porque la migración 0001 lo
  referencia, y lo usa `Employee.email`.
- **Razón**: FR-015 (sin correo propio) y no romper el historial de migraciones.
- **Alternativas**: pasar a `AbstractBaseUser + PermissionsMixin` (más cambios de esquema sin
  beneficio).

## R4. Entrar con usuario o correo

- **Decisión**: `apps/accounts/backends.py::UsernameOrEmailBackend(ModelBackend)`, único en
  `AUTHENTICATION_BACKENDS`. `authenticate(request, username=None, password=None)`: identificador
  normalizado; vacío → `None`; con "@" → `selectors.user_for_login` busca
  `User.objects.filter(employee__email=ident)`; sin "@" → `username=ident`. Si no hay usuario, corre
  `User().set_password(password)` (igualar tiempo, como `ModelBackend`) y devuelve `None`. Si la
  clave es correcta y `user_can_authenticate(user)` (activo), devuelve el usuario.
- **Razón**: FR-021 a FR-023 y SC-005. Un nombre de usuario nunca tiene "@" (R1), así que no hay
  ambigüedad. Heredar de `ModelBackend` conserva `has_perm` para el admin. Al ser el único backend,
  el acceso de `/admin` acepta lo mismo (FR-024).
- **Alternativas**: dejar `ModelBackend` además del propio (duplica intentos y tiempos); resolver
  el correo en `LoginForm.clean_username` (no cubre el acceso del admin).

## R5. Departamentos y sucursales

- **Decisión**: `name` `CharField(100)` sin espacios de los extremos (en `save()` y `clean()`);
  `UniqueConstraint(Lower("name"), name="uniq_<tabla>_name_ci")` como respaldo y verificación en
  `clean()` con `name__iexact` excluyendo el propio registro, para mostrar "Ya existe un
  departamento/una sucursal con ese nombre." junto al campo. Borrado: `PROTECT` desde `Employee`;
  el admin nativo muestra la explicación.
- **Razón**: FR-001, FR-003, FR-005, FR-007; criterios visuales 5 y 6. Django reporta los
  `UniqueConstraint` con expresiones como error general del formulario, no del campo.
- **Alternativas**: `unique=True` simple (depende de la intercalación de la BD de pruebas).

## R6. Reglas del empleado

- **Decisión**: en `Employee.clean()`: (a) `manager == self` → error en `manager`; (b) ciclo:
  recorrer desde el jefe propuesto hacia arriba (`employees.selectors.manager_chain_ids`, a lo sumo
  tantos pasos como empleados) y rechazar si aparece `self.pk`; (c) si `branch` cambia a una
  inactiva → error; (d) correo normalizado y único con mensaje "Ese correo ya pertenece a otro
  empleado."; número de empleado sin espacios de los extremos y único ("Ya existe un empleado con
  ese número."). Las reglas están en el modelo para que la 005 las reutilice desde su formulario.
  Las sucursales que se ofrecen salen de `org.selectors.assignable_branches(current)` (activas + la
  actual).
- **Razón**: FR-007, FR-009, FR-010; SC-003. Solo TI edita en la 003, así que dos ediciones
  simultáneas que formen un ciclo son improbables; se documenta, no se bloquea.
- **Alternativas**: `limit_choices_to={"is_active": True}` en `branch` (rompería la edición de
  empleados que ya tienen una sucursal inactiva).

## R7. Vínculo usuario ↔ empleado en el admin

- **Decisión**: el vínculo es `Employee.user` (`OneToOneField`, nulo, `SET_NULL`,
  `related_name="employee"`), como en ARQUITECTURA §11.2. Los formularios de alta y edición de
  usuario agregan `employee = ModelChoiceField(required=False, label="Empleado")` con
  `linkable_employees(user)` = sin usuario ∪ el actual, ordenados por apellidos y con el número
  visible ("López, Ana (E-0001)"). Los servicios `create_user` y `update_user` mueven el vínculo
  (quitar del anterior, poner en el nuevo) dentro de `transaction.atomic()`; el `OneToOne` impide en
  la BD dos usuarios para un empleado.
- **Razón**: FR-016 a FR-019. El campo es una lista desplegable: al principio puede tener ~2,000
  opciones, que el navegador permite recorrer escribiendo; un autocompletado filtrado exigiría
  vistas propias.
- **Alternativas**: `User.employee` como FK en `accounts` (dependencia invertida respecto a §11.2);
  inline de empleado en el usuario (permitiría editar datos del empleado desde la cuenta).

## R8. Auditoría

- **Decisión**: códigos `departments.create`, `departments.update`, `branches.create`,
  `branches.update`, `employees.create`, `employees.update`, `users.create`, `users.update`;
  entidad `department`, `branch`, `employee`, `user`; resultado `ALLOW`. Un evento por guardado.
  Las ediciones solo registran si cambió algún campo auditado. `users.update` cubre cambio de nombre
  de usuario y vínculo, cambio o retiro de empleado (un solo evento si cambian ambos, SC-004); los
  demás campos de la cuenta siguen solo en `django_admin_log`. Servicios: `save_*` lee el registro
  anterior con `select_for_update()`, guarda y llama a `log_event()` en el mismo
  `transaction.atomic()`; si `log_event` falla, nada se guarda (FR-032).
- **Razón**: FR-029 a FR-034; constitución VIII.
- **Alternativas**: señales `post_save` (no conocen al actor ni el valor anterior de forma fiable);
  `django-simple-history` (dependencia nueva).

## R9. Índices y rendimiento

- **Decisión**: únicos en `employees.employee_number`, `employees.email`, `employees.user`; FK
  indexadas por MySQL (`department`, `branch`, `manager`); `Index(fields=["is_active"])` y
  `Index(fields=["last_name", "first_name"])`. Listado con `list_select_related`, `manager` con
  `autocomplete_fields` y filtro de jefe limitado a quienes tienen subordinados.
- **Razón**: SC-006 (2,000 empleados, < 1 s). La búsqueda de nombre usa `LIKE %…%` sin índice;
  a esta escala tarda milisegundos.
- **Alternativas**: índice `FULLTEXT` (innecesario a esta escala).
