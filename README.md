# Intranet LC

Intranet corporativa de Lopez Castro. Monolito Django 5.2 + HTMX + Bootstrap 5.3 + MySQL 8.4.

## Requisitos

- Python 3.13 y [uv](https://docs.astral.sh/uv/)
- Docker (solo para el MySQL local de desarrollo)
- En macOS, lo necesario para compilar `mysqlclient`, que solo trae versión compilada para Windows. El `export` vale solo para esa terminal; para que quede fijo, agrégalo a `~/.zshrc`:

  ```bash
  xcode-select --install
  brew install mysql-client pkgconf
  export PKG_CONFIG_PATH="$(brew --prefix mysql-client)/lib/pkgconfig"
  ```

## Arranque en local

1. Copia el archivo de entorno de ejemplo (`.env.example`) a un archivo local de entorno (no se versiona) y ajusta los valores.
2. Levanta MySQL: `docker compose --env-file <archivo-de-entorno> -f compose.dev.yml up -d`
3. Instala dependencias: `uv sync`
4. Aplica migraciones: `uv run --env-file <archivo-de-entorno> python manage.py migrate`
5. Crea una cuenta de TI (pide nombre de usuario y contraseña): `uv run --env-file <archivo-de-entorno> python manage.py createsuperuser`
6. (Opcional, solo desarrollo) Crea datos de prueba: `uv run --env-file <archivo-de-entorno> python manage.py seed_dev` (crea departamentos, sucursales y empleados, e imprime los usuarios `ti`, `rh`, `jefe` y `empleado`, cada uno con el rol de su nombre, su contraseña y el correo de su empleado, con el que también se entra; se niega a correr con `DEBUG` apagado y repetirlo no duplica).
7. Arranca el servidor: `uv run --env-file <archivo-de-entorno> python manage.py runserver`

La configuración se lee de variables de entorno; `--env-file` las carga para ese comando.

## Tests

```bash
uv run --env-file <archivo-de-entorno> pytest -q --cov
```

Los tests usan el MySQL de desarrollo (crean y borran su propia base de pruebas). La cobertura mínima es 80 %.

## Imagen de producción

```bash
docker build -t intranet-lc .
```

Requiere las variables obligatorias de producción del archivo de ejemplo
(`SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`).
