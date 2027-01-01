# Contexto del proyecto — Intranet LC

> **Documento de estado:** qué se decidió, qué falta decidir y por qué se llegó aquí. **No** contiene detalle técnico: ese vive en los documentos que lista `AGENTS.md`. Versión 2 (2026-11-30); la versión 1, con el plan original completo, está en el historial de git.
>
> Idioma de trabajo con el usuario: **español**.

**Mapa de documentos y jerarquía:** `AGENTS.md` § "Documentos y jerarquía". Este documento es el de menor rango: si contradice a otro, se corrige este.

---

## 1. Reglas de trabajo con este usuario

- Prefiere **la solución más simple**; rechazó propuestas con demasiadas tecnologías. Antes de agregar algo, justificar por qué no basta lo que ya hay.
- Cuando dice "no modifiques nada", solo se analiza y se propone.
- Metodología **spec-kit (SDD) + TDD**, spec primero para funcionalidades; **ODD** para bugs y ajustes pequeños.
- Le importa **reducir el consumo de tokens** y **no perder contexto entre sesiones y equipos** (Windows ahora, MacBook Air M3 después).
- Desarrolla **solo**. Él hace el `git push`, nunca el agente.

---

## 2. El proyecto

Intranet corporativa de **Lopez Castro** (LC): login, empleados y sus expedientes (RH), roles y permisos, documentos electrónicos. Después: vacaciones, tickets, contenidos (cursos/anuncios) e IA.

- Red interna detrás de un firewall **WatchGuard**; no se expone a internet.
- **App en un NAS** con Docker Compose (~4 GB de RAM compartida). **MySQL 8.4 en un Windows Server** aparte.
- **TI** administra cuentas, contraseñas y sus roles (en la intranet desde la spec 006; `/admin` queda de respaldo), y departamentos, sucursales y los permisos de cada rol (en `/admin`). **RH** mantiene a los empleados y sus expedientes (en la intranet). Los jefes **no** administran nada.
- Se entra con el **nombre de usuario** o con el **correo corporativo** del empleado vinculado (sin verificación ni envío de correos, sin Active Directory; decisión 28).

---

## 3. Entorno de trabajo (listo)

| Pieza | Estado |
|---|---|
| Agente | **gentle-shell (Pi)** con gentle-ai v4 (ODD; ya no trae agentes `sdd-*`) |
| spec-kit | v1.4.5, integración `pi`, scripts `sh` (Pi usa Git Bash en Windows; sirven igual en macOS). Comandos en `.pi/prompts/` |
| engram | Proyecto `intranet_lc`; `.engram/` se sube a git (nunca con `--include-prompts`) |
| Git | Rama `main`; GitHub público (`intranet_lc`); merge normal; Conventional Commits |
| Bloqueos | `pi-permissions` + `.pi/permissions.json` (también impiden que el agente edite sus restricciones o los hooks) |
| Hooks de git | `.githooks/pre-commit` (ruff automático) y `.githooks/commit-msg` (Conventional Commits) |
| Verificación visual | **ego-browser** (ego lite, Windows y macOS) + subagente `ui-verifier` (`.pi/agents/`); ver `ARQUITECTURA.md` §9.4 |
| Herramientas | uv, Python 3.13, Docker Desktop (revisar licencia, P20), Git for Windows |
| Sin `Makefile` | `make` no existe en Windows; todo con `uv run …` |

### Perfil de modelos (plan Pro: Opus 5.5, Sonnet 5.5, Haiku 5.5; Fable no incluido)

| Rol | Modelo · esfuerzo |
|---|---|
| Orquestador | Sonnet 5.5 · medium (Opus 5.5 · high en sesiones de `/speckit.specify`, `clarify`, `plan`, `constitution`) |
| Explorer (`gentle-ai-explore`) | Haiku 5.5 · low |
| Worker (`gentle-ai-worker`) | Sonnet 5.5 · medium |
| Verify (`gentle-ai-verify`) | Opus 5.5 · high (distinto modelo que el worker) |
| General delegation | Sonnet 5.5 · medium |
| Revisión Readability | Sonnet 5.5 · medium |
| Revisión Reliability / Resilience | Sonnet 5.5 · high |
| Revisión Risk | Opus 5.5 · high |
| Refuter / validator | Sonnet 5.5 · high |
| `ui-verifier` (proyecto) | Sonnet 5.5 · medium |

El flujo por spec (qué modelo en cada fase), los rituales de sesión y las reglas de ahorro de tokens están en `AGENTS.md`.

### Preparar un equipo nuevo (Windows o la MacBook)

El flujo de trabajo viaja con el repositorio: `AGENTS.md`, `.pi/`, `.specify/`, `.githooks/`, `specs/` y `.engram/`. Lo que sigue se hace una vez por equipo.

1. **Instalar:** Git, uv, Docker Desktop, gentle-shell, engram y ego lite (en la Mac, `sh .agents/skills/ego-browser/scripts/install.sh`; sin migrar datos de Chrome). En la Mac, además, lo que pide `mysqlclient` para compilarse (README, "Requisitos").
2. **Clonar y activar los hooks:** dentro del repo, `git config core.hooksPath .githooks`.
3. **Crear `.env`** a partir de `.env.example` (lo hace el usuario; el agente no puede leerlo). `DB_USER` debe ser `intranet`: los permisos para la base de pruebas se dan a ese usuario.
4. **Levantar el proyecto:** README, "Arranque en local". Con `UV_ENV_FILE=.env` en el entorno de la terminal, `uv run` carga el archivo solo.
5. **Traer las memorias:** `engram sync --import`.
6. **Activar los bloqueos** de `.pi/permissions.json`: `gentle-shell install npm:pi-permissions`.
7. **Perfil de modelos:** copiar `~/.gentle-shell/gentle-ai/profiles.json` del otro equipo y aplicarlo en `/gentle:profiles` con `d` (P25). No se copia `auth.json`: en cada equipo se inicia sesión.
8. **Comprobar:** al abrir `gentle-shell` en el proyecto, aceptar la confianza si la pide, ver que aparecen los comandos `/speckit.*` y correr `uv run pytest -q`.

La base de datos local no viaja: cada equipo tiene la suya, con `seed_dev`. Cómo alternar entre equipos sin conflictos: `AGENTS.md`, "Rituales de sesión".

---

## 4. Specs de la v1

| Spec | Contenido | Depende | Boceto |
|---|---|---|---|
| **001-fundacion** (✅ implementada) | Esqueleto Django + uv, settings por entorno, MySQL, modelo `User` (correo), `base.html` con layout de `design/tokens.md` (usuario, rol y módulos como **marcadores fijos**: se llenan en 002 y 004), tokens CSS, estáticos locales (Bootstrap, HTMX, Inter, Material Symbols), endpoint de salud **público** (con `login_not_required`), pytest + ruff + cobertura, Dockerfile y `deploy/compose.yml` genéricos (se ajustan con P21), GitHub Actions | — | layout de `tokens.md` |
| **002-autenticacion** (✅ implementada) | Login con correo, logout, cambio de contraseña voluntario, `LoginRequiredMiddleware`; consola de TI: alta con contraseña inicial y "Restablecer contraseña" (**sin roles todavía**); `apps/audit` (`AuditLog` + `log_event`), que estrena `users.reset_password`; comando `seed_dev` (usuarios de prueba, solo con `DEBUG`) | 001 | `002-autenticacion/login` |
| **003-organizacion** (✅ implementada) | Departamentos, sucursales y registro del **empleado** (sin pantallas en la intranet): TI los administra en `/admin` con auditoría; la cuenta pasa a tener nombre de usuario y TI la vincula a su empleado eligiéndolo en `/admin`; login con usuario o correo del empleado vinculado (cambia la 002); migración de las cuentas existentes (nombre de usuario = parte antes de la @); `seed_dev` con empleados. Es la base de datos que necesitan los alcances de la 004 | 002 | — |
| **004-autorizacion** (✅ implementada) | Catálogo, roles, `authorize`, `scope_filter`, `sync_permissions`, `PermissionsMiddleware`, `{% if_can %}`; en la consola: roles en la edición del usuario con B2 y rol `Empleado` automático al crear cuenta (con migración de datos para las cuentas ya creadas); auditoría de `DENY`; menú lateral real; tests de `PERMISOS.md` §12 | 003 | — |
| **005-empleados** (✅ implementada) | Directorio de empleados **visible para todos** (datos empresariales, fecha de nacimiento y edad); alta, edición, bajas y cambios de área/jefe solo para RH y TI (decisión 30). El botón "Ver expediente" solo lo ven RH y TI, y queda **deshabilitado** hasta la 007. Agrega "Empleados/Usuarios" al menú lateral | 004 | `005-empleados/*` |
| **006-catalogo-usuarios** (✅ implementada) | Pestaña "Usuarios en sistema": TI ve las cuentas (`users.view`) y las crea, edita, restablece su contraseña, activa y desactiva en la intranet (`users.manage`, permiso nuevo); `/admin` queda de respaldo (decisión 35) | 004, 005 | `006-catalogo-usuarios/usuarios` |
| **007-expedientes** | El **expediente** del empleado ("Ver expediente", solo RH y TI): documentos personales y responsivas, cada lista con su catálogo en `/admin`; visor, subida, reemplazo con una versión anterior, y pendientes. El alta y la edición pasan a tres pasos (datos, documentación, equipos). Responsivas generadas en PDF con los datos del empleado, foto en el directorio y filtro "Con pendientes" (decisión 37). No existe expediente sin empleado | 005 | `007-expedientes/*` |
| **008-temas-temporada** | Modelo `Theme` y temas por fecha configurables en `/admin` | 001 | — |
| **009-encargados** | Quién está a cargo de qué, en lugar de un jefe directo por empleado: encargados por departamento y sucursal, con nivel (jefe, coordinador, supervisor), y departamentos que pueden pertenecer a otro. De los encargados sale a quién puede elegir cada persona para aprobar sus solicitudes; un encargado no interviene en otra sucursal. Al dar de baja a uno, nadie queda por reasignar. Agrega a las sucursales su ubicación (dirección, ciudad, estado, país y código postal). Cambia la 005 (FR-018 y FR-022) y `PERMISOS.md` (alcance del rol `Jefe`, C3 y C4). Va antes de abrir la intranet con datos reales y antes de vacaciones (P28) | 005 | — |

La numeración sigue el orden de desarrollo (decisión 27): cada spec se implementa después de la anterior.

Fuera de v1: vacaciones, tickets, contenidos, IA, firma electrónica de responsivas, inventario de equipos y tareas en el Inicio. Toda spec nueva (010 en adelante) se agrega a esta tabla antes de especificarla.

---

## 5. Decisiones pendientes

| # | Pregunta | Afecta |
|---|---|---|
| P4 | ¿NAS y servidor de BD en la misma LAN? | TLS entre servidores |
| P7 | ¿Habrá documentos de la empresa (políticas, manuales)? La 007 solo lleva los del expediente | contenidos |
| P8 | Número de usuarios y concurrencia | Workers de Gunicorn, `max_connections` |
| P18 | Marca/modelo del NAS y si tiene proxy inverso con HTTPS | Despliegue |
| P19 | Versión de Windows Server para MySQL | Despliegue |
| P20 | ¿La agencia tiene licencia de Docker Desktop (> 250 empleados o > 10 M USD)? | Desarrollo local |
| P21 | Conseguir el `compose.yml`/`Dockerfile` del proyecto que ya corre en el NAS | 001, despliegue |
| P25 | Fijar el perfil de modelos al repo: crear `.pi/gentle-ai/profile.json` con el nombre del perfil | Entorno |
| P26 | Instalar ego lite + skill `ego-browser` como skill del proyecto (sin migrar datos de Chrome) y confirmar el formato de `.pi/agents/ui-verifier.md` en `/gentle:models` | Entorno |
| P28 | Sucursales: ¿qué datos de la ubicación son obligatorios? (propuesta: todos). Los datos reales los da el usuario y no se escriben en el repositorio | 009 |

**Resueltas:** P1 gentle-shell (Pi) · P2 spec-kit para features, ODD para cambios pequeños · P3 NAS con Docker Compose + MySQL en Windows Server · P9 GitHub privado · P10 desarrolla solo · P13 merge normal · P15 `.engram/` en git · P16 cobertura `authz` 100 %, resto ≥ 80 % (constitución) · P17 sistema de diseño Enterprise Governance · P12 captura manual en /admin, sin importación en v1 · P22 TI vincula la cuenta a su empleado en /admin; se entra con nombre de usuario o con el correo del empleado vinculado (decisión 28) · P14 la baja del empleado desactiva su cuenta en la misma operación (decisión 31) · P5, P6, P11, P23 y P24 expediente, documentos, bajas, foto y boceto (decisión 37).

---

## 6. Historial de decisiones

1. Primera propuesta (NestJS + React + Prisma + Redis + MinIO + FastAPI) → **rechazada por exceso de tecnologías**.
2. Django monolítico + HTMX + Bootstrap + MySQL; IA como módulo Python del mismo proyecto.
3. BD en servidor separado → conexión persistente, zona horaria, respaldos dobles.
4. Login con bloqueo por intentos, Argon2 y servicio propio → **simplificado** a las vistas nativas de Django (intranet detrás de WatchGuard).
5. Correo como identificador, sin verificación ni envío → TI restablece contraseñas. *(El identificador quedó sustituido por la decisión 28, spec 003.)*
6. Jefes no administran nada → administración solo TI en `/admin`; `users.manage`/`roles.manage` fuera del catálogo. *(En lo que toca a las cuentas, sustituido por la decisión 35, spec 006.)*
7. RH mantiene el expediente; TI tiene todo vía `sync_permissions`, sin comodín en `authorize`. Cuenta (`users`) y expediente (`employees`) separados.
8. Permisos calculados por petición, sin caché.
9. Temas con tokens CSS + modelo `Theme` por fechas.
10. Flujo spec-kit + TDD + engram con sesiones cortas por fase.
11. **2026-11-30 — Agente:** gentle-shell (Pi) en lugar de Claude Code → `AGENTS.md` en vez de `CLAUDE.md`, bloqueos con `pi-permissions`, spec-kit con integración `pi` y scripts `sh`.
12. **2026-11-30 — Despliegue:** el servidor de la app es un NAS → **Docker Compose** (antes: "sin Docker en producción"). La IA no podrá correr modelos locales en el NAS.
13. **2026-11-30 — Sin `Makefile`:** comandos con `uv run`.
13b. **2026-11-30 — Auditoría de flujo:** la auditoría (`apps/audit`) entra en la 002; los roles y el rol `Empleado` automático pasan a la 004 (la 002 crea cuentas sin roles); el endpoint de salud es público; `engram sync` en el cierre de sesión; lectura por secciones para ahorrar tokens.
14. **2026-11-30 — ODD vs spec:** bugs y ajustes pequeños sin spec, con criterio explícito en `AGENTS.md` y en la constitución.
15. **2026-11-30 — HTMX:** convenciones de parciales y "una vista, dos respuestas" (`ARQUITECTURA.md` §9.1).
16. **2026-11-30 — Contraseñas:** **sin cambio obligatorio**; la contraseña inicial sigue válida. Costo asumido: TI la conoce y la auditoría no prueba sola quién actuó.
17. **2026-11-30 — Bocetos:** sistema Enterprise Governance; acceso solo con correo (se descarta "nombre de usuario"); cuentas en `/admin`. *(El punto del acceso quedó sustituido por la decisión 28, spec 003.)*
18. **2026-11-30 — Expediente ampliado:** correo (= acceso), teléfono, fecha de nacimiento y sucursal (catálogo nuevo `Branch`).
19. **2026-11-30 — Catálogo de usuarios:** pantalla de solo lectura en la intranet (spec 008, permiso `users.view` solo TI); crear y configurar enlazan a `/admin`. *(Sustituida por la decisión 35, spec 006.)*
20. **2026-11-30 — "Ver expediente":** se define en la spec 006 (documentos, foto, CV, NSS…); sin boceto todavía. *(Concretada por la decisión 37, spec 007.)*
21. **2026-11-30 — Verificación visual:** tres capas (prevención, tests funcionales, ego-browser por historia) con "Criterios visuales" en cada spec con boceto, subagente `ui-verifier`, `seed_dev` y aprobación del usuario en el PR. Constitución v1.1.0. Sin comparación píxel a píxel.
22. **2026-11-30 — Limpieza y hooks:** `AGENTS.md` pasa a ser la única guía operativa (flujo, comandos, ODD, tokens, restricciones) y declara la jerarquía de documentos; la constitución (v1.2.0) remite a ella y prohíbe saltarse hooks o editar las propias restricciones; hooks de git para ruff y Conventional Commits; más bloqueos (`pip install`, `docker push`, volúmenes, rutas de Windows).
23. **2026-11-30 — Specs futuras:** override de la plantilla de spec-kit (`.specify/templates/overrides/spec-template.md`) con secciones obligatorias "Interfaz" (referencia visual + criterios) y "Permisos"; las pantallas sin boceto se construyen y verifican contra una pantalla aprobada; constitución v1.2.1.
24. **2026-11-30 — Plantillas de spec-kit:** overrides de `tasks-template` (tests obligatorios, rutas Django, verificación visual por historia) y `plan-template` (stack fijo precargado, rutas en lugar de `contracts/`); el código de referencia de `ARQUITECTURA.md` §11 y `PERMISOS.md` §9 se reemplaza por rutas al implementarse; ODD con cambio visible pasa `ui-verifier` sobre esa pantalla.
25. **2026-12-04 — Medición contra el boceto HTML:** `ui-verifier` abre con ego-browser el `.html` del boceto y la intranet, mide los elementos de un **mapa de elementos** (`design/mockups/README.md` ↔ atributos `data-ui`) y compara con tolerancia; el `.png` queda como vista previa. Barra lateral: **clic en el logo la esconde o muestra en cualquier tamaño** (diferencia intencional respecto al boceto). Spec 001 corregida (criterios fieles al boceto, FR-026 `data-ui`, FR-027 botón del logo).

26. **2026-12-05 — Spec 001 implementada (US1–US3):** esqueleto, layout, `/salud/`, Dockerfile, `deploy/compose.yml` y CI en verde. El CI usa el `root` del servicio MySQL porque Django debe crear `test_intranet`. `ARQUITECTURA.md` §11.1: el modelo `User` ya apunta a su archivo real.

27. **2026-12-17 — Empleado ≠ expediente y nuevo orden de specs:** el **empleado** es el registro de la persona (datos personales y laborales, departamento, sucursal, jefe); el **expediente** son sus documentos y no existe sin empleado. Orden de desarrollo, y numeración secuencial sin saltos: 003 organización mínima (sin pantallas; TI en `/admin`, auditado, con índices) → 004 roles y permisos → 005 pantalla de empleados → 006 catálogo de usuarios → 007 expedientes (el botón "Ver expediente" queda deshabilitado hasta entonces) → 008 temas. RH empieza a trabajar con empleados en la 005. Carpetas de bocetos renombradas a `005-empleados` y `006-catalogo-usuarios`.

28. **2026-12-17 — Usuario, empleado y acceso:** toda cuenta tiene un **nombre de usuario** único (sin distinguir mayúsculas) que TI define al crearla en `/admin`; al crearla o editarla, TI elige su empleado (solo se ofrecen empleados sin cuenta). La cuenta no tiene correo propio: usa el de su empleado, y si este cambia, cambia el de acceso. Se entra con el nombre de usuario **o** con el correo del empleado vinculado; un empleado sin cuenta no entra; una cuenta sin empleado (técnica de TI) entra solo con su nombre de usuario. TI puede cambiar o quitar el empleado de una cuenta, todo auditado. Las cuentas existentes reciben como nombre de usuario la parte antes de la @ de su correo y conservan el acceso. El login pasa de "Correo" a "Usuario o correo". Sustituye a la decisión 17 en el punto del acceso (antes, solo con correo) y a la primera respuesta de P22 (vínculo automático por correo). Spec 003.

29. **2026-12-24 — Roles y permisos (spec 004):** el catálogo entra por módulos: la 004 carga solo los seis permisos de la v1 y los roles `Empleado`, `Jefe`, `RH` y `TI` (`Soporte` y `Comunicación` llegan con tickets y contenidos). El rol `TI` es el único control de `/admin`; en la migración lo reciben solo las cuentas activas que eran personal y superusuario. Las cuentas no se borran, solo se desactivan, y nadie desactiva la suya. Los cambios de roles y de estado de una cuenta van a `audit_log`. El menú muestra solo módulos con pantalla: en la 004, solo "Home"; "Empleados/Usuarios" entra en la 005.

30. **2026-12-24 — Directorio y expedientes (para las specs 005 y 007):** todos los empleados ven a todos en el directorio, con lo que muestra la tarjeta del boceto: nombre, puesto, fecha de nacimiento y edad, correo y teléfono **empresariales**, departamento, sucursal y número de empleado. Los datos y teléfonos personales van solo en el expediente. Las opciones de alta, edición y baja y el botón "Ver expediente" **no se muestran** a quien no puede usarlos: solo a RH y TI ("administradores de la intranet" son el rol `TI`; no hay rol nuevo). Los jefes directos no ven expedientes, y nadie ve el suyo: se pide a RH. Cambios que deja para la spec 005, con su migración y sus tests: en el rol `Empleado`, `employees.view` pasa de *propio* a *todos* y se retira `documents.view`; y se corrigen la matriz y las filas de decisión de `docs/PERMISOS.md` (§7 y §12). Aplicado en la 005 (T503). RH captura solo el número empresarial asignado: no se agrega ninguna revisión ni validación de los números.

31. **2026-12-24 — Bajas, reactivación y foto (spec 005):** dar de baja a un empleado desactiva su cuenta en la misma operación, aunque lo haga RH; es lo único que RH puede hacer con una cuenta. Nadie se da de baja a sí mismo, y a una persona con rol TI solo la da de baja otra persona de TI. Los dados de baja solo los ven RH y TI, con un filtro, y pueden reactivarlos; la cuenta sigue desactivada hasta que TI la active en `/admin`. El alta y la edición usan la misma ventana. Los subordinados conservan a su jefe dado de baja hasta que RH los reasigne; la baja no pide motivo ni fecha de salida. La foto del empleado (P23) no entra en la 005, sino en la 007. Los datos de las bajas no se borran por ahora: el plazo (P11) se decide en la 007.

32. **2026-12-24 — Fechas en toda la intranet:** se capturan con tres listas (día, mes con nombre y año), elegidas o tecleadas, para que día y mes no se confundan en equipos con navegador en inglés, Mac o iPhone. Sin calendario del navegador ni librería (`docs/ARQUITECTURA.md` §9.5). Límites del empleado: nacimiento, no más de 100 años atrás; ingreso, con 18 años cumplidos ese día y no más de un año en el futuro.

33. **2026-12-25 — Barra lateral en el teléfono (P27):** con menos de 768 px de ancho, la barra lateral va encima del contenido y cada página empieza con ella cerrada; en computadoras y tabletas sigue empujándolo. En todos los equipos entra y sale con una transición de 180 ms. Cambia la regla de la 001 (FR-027). En el directorio, al cambiar de página la vista vuelve al inicio de la lista.

34. **2026-12-25 — Sesiones de una cuenta desactivada (spec 005):** desactivar una cuenta cierra sus sesiones abiertas, tanto en la baja de un empleado como cuando TI la desactiva en `/admin`. Si después se activa, la persona vuelve a entrar con su contraseña de siempre. Motivo: una sesión olvidada en un equipo compartido revivía al activar la cuenta el mismo día.

35. **2026-12-25 — Usuarios en sistema (spec 006):** TI crea y administra las cuentas desde la intranet, con ventanas como las de empleados, en la pestaña "Usuarios en sistema". Permiso nuevo `users.manage`, solo en el rol TI y negado a quien no lo tenga (regla B6). Una sola ventana de alta y edición (usuario, empleado y roles); el nombre sale del empleado, también en la barra lateral, y solo se escribe sin empleado. Desactivar, activar y restablecer la contraseña van en el menú ⋮ con confirmación; la contraseña se muestra una sola vez. Filtros de rol, sucursal, departamento y estado (empieza en "Activas"); la tarjeta muestra el último acceso y el número de empleado. La pantalla de usuarios de `/admin` se conserva como respaldo. Cambiar el nombre propio de una cuenta también queda en la auditoría, en la intranet y en `/admin`. Fuera de alcance: avisar qué empleados no tienen cuenta. Sustituye a la decisión 19 y, en lo que toca a las cuentas, a la 6.

36. **2026-12-31 — Encargados y aprobadores (spec 009):** se deja de guardar un jefe directo por empleado; se registra quién está a cargo de qué departamento y sucursal, con su nivel. En cada solicitud la persona elige quién la aprueba, solo entre sus encargados de nivel superior. Hay dos tipos de departamento: los **de sucursal**, donde solo cuentan los encargados de esa sucursal, incluido quien la dirige, que interviene solo si lo eligen; y los **centrales**, donde cuentan los encargados del departamento y los del que lo contiene, esté donde esté la persona, y no quien dirige la sucursal. Quien no tiene a nadie por encima aprueba lo suyo al enviarlo: es la única excepción a B1, queda en la auditoría y RH la ve. Los encargados los nombran RH y TI, en todos los departamentos, y quien está a cargo de un departamento que contiene a otros, solo en ellos. Quien no tiene ningún encargado ve "No tienes un encargado asignado."; no hay aviso ni pantalla para RH: si necesita el listado, lo pide y TI lo saca de la base de datos. Los supervisores de un mismo departamento y sucursal comparten gente; los equipos se agregan solo si hacen falta. Motivo: con un jefe por empleado, cada baja obligaba a reasignar uno por uno. La estructura real de la organización no se escribe en el repositorio.

37. **2026-12-31 — Expedientes (spec 007):** el expediente lo ven y administran solo RH y TI, también el suyo (precisa la decisión 30); los demás no ven ninguno. Tiene dos listas con su propio catálogo, que TI administra en `/admin`: documentos personales (27 iniciales, 23 marcados de inicio) y responsivas, una por tipo de equipo (laptop, celular y monitor). NSS, CURP, RFC y domicilio van solo dentro de los documentos; no se crea `employees.view_sensitive`. Archivos PDF, JPG o PNG de hasta 10 MB, con el actual y una sola versión anterior, que no se muestra. El alta y la edición pasan a tres pasos y guardan al final. Un pendiente es lo solicitado sin archivo; se ven con un filtro en el directorio. Las responsivas se generan en PDF con los datos del empleado (`pypdf`, aprobada), se firman con tinta y se sube la copia. "Foto personal" es la foto del directorio y de la barra lateral. Un documento que TI agregue al catálogo se pide solo en altas nuevas, salvo que TI use "Solicitar a todos los activos". El expediente de una baja se conserva sin plazo. La auditoría registra cambios y descargas, no cada consulta. Para después: firma electrónica, inventario de equipos y tareas en el Inicio.
