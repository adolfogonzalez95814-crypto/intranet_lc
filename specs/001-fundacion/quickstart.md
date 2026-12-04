# Quickstart: validar la fundación

Prerrequisitos: Docker Desktop, `uv`, Python 3.13. Rutas: [plan.md](plan.md); modelo: [data-model.md](data-model.md).

1. **Entorno**: copiar el archivo de entorno de ejemplo a `.env` (lo hace la persona) y ajustar valores.
2. **BD local**: `docker compose -f compose.dev.yml up -d`.
3. **Dependencias y migraciones**: `uv sync` y `uv run python manage.py migrate` → sin errores.
4. **Cuenta de TI**: `uv run python manage.py createsuperuser` → pide correo y contraseña; `Ana@Empresa.com ` se guarda como `ana@empresa.com`; repetirlo con otra capitalización se rechaza.
5. **Servidor**: `uv run python manage.py runserver` → `/` muestra el layout; `/no-existe` muestra 404 público; el clic en el logo esconde/muestra la barra lateral y persiste al recargar.
6. **Sin recursos externos**: en la pestaña de red del navegador, 0 peticiones a otros dominios.
7. **Tests y calidad**: `uv run pytest -q --cov` (≥ 80 %; falla ante un color fijo fuera de tokens/temas); el hook de commit corre `ruff`.
8. **Producción simulada**: con `DJANGO_SETTINGS_MODULE=config.settings.prod` y sin `SECRET_KEY`, el arranque falla nombrando la variable.
9. **Imagen**: `docker build -t intranet-lc .` y levantarla con el MySQL local; `GET /salud/` → 200 `{"status":"ok"}`; el contenedor queda *healthy* en < 60 s y, con MySQL detenido, `/salud/` sigue en 200.
10. **Visual**: `ui-verifier` mide `empleados.html` contra la página de inicio a 1920×1080; capturas en `specs/001-fundacion/capturas/`.
11. **CI**: un PR de prueba ejecuta `ruff` y `pytest` (en rojo si se introduce un color fijo).
