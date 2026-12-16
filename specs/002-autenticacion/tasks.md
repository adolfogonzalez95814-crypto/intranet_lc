# Tasks: Autenticación (login, logout y cuentas desde la consola de TI)

**Input**: `specs/002-autenticacion/` (spec.md, plan.md, research.md, data-model.md, quickstart.md)

**Prerequisites**: plan.md, spec.md, data-model.md

**Tests**: OBLIGATORIOS (constitución art. II). Cada tarea escribe su test en rojo antes de implementar.

## Format: `[ID] [P?] [Story] Description`

- Un commit por tarea (Conventional Commits con ID, p. ej. `feat(accounts): T204 ...`)

---

## Phase 1: Foundational (auditoría y configuración)

- [x] T201 Test RED y app `apps/audit`: `AuditLog` según data-model.md, `log_event` en `services.py`, migración `0001`, `AuditLogAdmin` de solo lectura; registrar la app en `INSTALLED_APPS` (FR-021, FR-022)
- [x] T202 Test RED y ajustes de `config/settings/base.py`: `LoginRequiredMiddleware`, `LOGIN_URL`, `LOGIN_REDIRECT_URL`, `LOGOUT_REDIRECT_URL`, `SESSION_COOKIE_AGE=32400`, `SESSION_EXPIRE_AT_BROWSER_CLOSE=True` (FR-009, FR-011)

---

## Phase 2: User Story 1 + 2 - Entrar/salir y privado por defecto (P1) 🎯 MVP

**Independent Test**: login con correo normalizado, mensaje genérico, redirección `next` segura, logout solo POST, y todo privado salvo login y salud.

- [x] T203 [US1] Tests RED en `apps/accounts/tests/test_login.py` (escenarios 1–7 de US1, campos vacíos, correo mal formado) y `LoginForm`, `accounts/urls.py` (`/cuenta/`), `templates/accounts/login.html` con los `data-ui` del mapa y `app.css`; incluir `config/urls.py` (FR-001–FR-006, FR-026, FR-027 salvo el JS)
- [ ] T204 [US2] Tests RED en `tests/test_routes_private.py` (SC-002 sobre todas las rutas; salud y login públicos; sesión de 9 h y expiración; vista nueva privada) y `health` con `@login_not_required` retirando `is_public`; ajustar tests de 001 que asumían inicio público (FR-009, FR-010, FR-011)
- [ ] T205 [US1] Tests RED del layout (nombre con fallback al correo; "Cerrar sesión" por POST) y `_sidebar.html` (FR-007, FR-008)
- [ ] T206 [P] [US1] Botón mostrar/ocultar contraseña en `static/js/app.js` y estilos (FR-027); verificación manual del toggle

**Checkpoint**: MVP; el login se puede medir con `ui-verifier`.

---

## Phase 3: User Story 3 - Consola de TI (P2)

- [ ] T207 [US3] Tests RED y `accounts/passwords.py` (`generate_password`: longitud 12, sin caracteres ambiguos, distinta en cada llamada) (FR-017)
- [ ] T208 [US3] Tests RED y alta sin contraseña en `UserAdmin` (`add_form`, `save_model`, clave mostrada una vez, duplicado sin distinguir mayúsculas, no staff sin acceso, clave ausente de `LogEntry`) (FR-015–FR-017, FR-020)
- [ ] T209 [US3] Tests RED y `services.reset_password` + acción "Restablecer contraseña" (clave nueva, anterior inválida, sesión del afectado invalidada, un `users.reset_password` sin clave, atomicidad si falla `log_event`, auto-restablecimiento) (FR-018, FR-019, FR-023)

---

## Phase 4: User Story 4 - Cambio voluntario de contraseña (P3)

- [ ] T210 [US4] Tests RED en `apps/accounts/tests/test_password_change.py` (escenarios 1–3 de US4, otras sesiones invalidadas) y vista, `password_change.html` con `data-ui`, mensaje de éxito (FR-012–FR-014)

---

## Phase 5: User Story 5 - Datos de prueba (P3)

- [ ] T211 [US5] Tests RED y comando `seed_dev` (crea, idempotente, se niega con `DEBUG` falso sin tocar nada) (FR-024, FR-025)

---

## Phase 6: Polish

- [ ] T212 `ui-verifier` sobre el login (SC-007) y captura en `specs/002-autenticacion/capturas/`; diferencias anotadas en `design/mockups/README.md`, junto con `password-change-*` al mapa
- [ ] T213 Verificación visual de la tarjeta de cambio de contraseña y de la barra lateral (criterios 8–9) con captura
- [ ] T214 Documentación: reemplazar §11.1 de `docs/ARQUITECTURA.md` por la ruta real, `README.md` (seed_dev), `CONTEXTO_PROYECTO.md`; marcar tareas
- [ ] T215 Suite completa con cobertura ≥ 80 %, `quickstart.md` de punta a punta y cierre (`mem_session_summary`, `engram sync`)

## Dependencies

T201 → T209; T202 → T203–T205; T203 → T206 y T212; T207 → T208 → T209; el resto en orden.
