# Quickstart: validar la spec 002

1. `docker compose -f compose.dev.yml up -d` y `uv run python manage.py migrate`.
2. `uv run python manage.py seed_dev` (imprime correos y contraseñas); repetirlo no duplica.
3. `uv run python manage.py runserver`; abrir `/`: redirige a `/cuenta/login/?next=/`.
4. Entrar con `empleado@dev.local`: llega al inicio con el nombre en la barra lateral; "Cerrar sesión" vuelve al acceso; `GET /cuenta/logout/` da 405.
5. Entrar a `/admin/` con `ti@dev.local`: crear una cuenta solo con correo; anotar la contraseña mostrada; recargar y comprobar que no reaparece.
6. En la lista de cuentas, acción "Restablecer contraseña": nueva clave mostrada; la anterior falla; en "Registros de auditoría" aparece `users.reset_password`.
7. `/cuenta/contrasena/`: cambiar la contraseña sin perder la sesión.
8. Con `DEBUG=False`, `seed_dev` termina con error y no toca cuentas.
9. `uv run pytest -q --cov` en verde (≥ 80 %) y `ui-verifier` sobre el login.
