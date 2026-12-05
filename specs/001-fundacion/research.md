# Research: Fundación del proyecto

No quedaron `NEEDS CLARIFICATION` (el stack es fijo). Decisiones:

| Tema | Decisión | Razón | Alternativas |
|---|---|---|---|
| Lectura de entorno | Helper propio `env()` en `base.py` | Sin dependencia; basta para FR-002/FR-004 | `django-environ` |
| Conector MySQL | `mysqlclient` | Soporte oficial de Django | `PyMySQL` |
| Estáticos en producción | WhiteNoise | El NAS puede no tener proxy que sirva estáticos | Nginx propio |
| Endpoint de salud | `/salud/`, JSON `{"status":"ok"}`, sin BD ni autenticación | Aclaración 2026-11-30: solo "vida" | Comprobar BD (reinicios en cadena) |
| Barra lateral | `app.js` mínimo + `localStorage`; estado inicial por ancho (1280 px) | FR-027; art. VI lo permite por la spec | CSS/HTMX puro (no recuerda estado) |
| Fuentes e íconos | Inter `.woff2` (400/500/600/700) y Material Symbols Outlined locales, licencias en `static/LICENSES/` | FR-020 | CDN (prohibido) |
| Colación en tests | `TEST.COLLATION = utf8mb4_0900_ai_ci` | La BD de tests replica la real (unicidad insensible a mayúsculas) | Valor por defecto del servidor |
| Página 500 | HTML autónomo en `handler500` con las mismas hojas de estilo, sin herencia de plantillas ni contexto | No depender de la BD | `500.html` sobre `base_public.html` |
| CI | GitHub Actions con servicio `mysql:8.4` | FR-008, FR-024 | SQLite (comportamiento distinto) |
| Versiones frontend | Última estable de Bootstrap 5.3.x y HTMX al descargar; la versión exacta queda en `static/LICENSES/` | Descarga única en la implementación | — |
