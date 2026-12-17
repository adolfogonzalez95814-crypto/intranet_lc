import re
import unicodedata

from django.db import migrations

MAX_LENGTH = 150
INVALID_CHARS = re.compile(r"[^a-z0-9._+-]")
FALLBACK = "usuario"


def build_usernames(emails):
    """Un nombre de usuario por correo, en el orden dado (R2 de la spec 003).

    Base: parte local en minúsculas, sin acentos (`josé` → `jose`, `ñ` → `n`) y sin caracteres fuera de `[a-z0-9._+-]` (`usuario` si queda
    vacía). Si choca con un nombre ya asignado se le suma `2`, `3`… recortando la base para no
    pasar de 150 caracteres. Vive aquí, sin importar código de la app, porque la app puede cambiar.
    """
    taken, names = set(), []
    for email in emails:
        local = (email or "").partition("@")[0].strip().lower()
        local = "".join(
            char for char in unicodedata.normalize("NFKD", local) if not unicodedata.combining(char)
        )
        base = INVALID_CHARS.sub("", local)[:MAX_LENGTH] or FALLBACK
        name, counter = base, 1
        while name in taken:
            counter += 1
            name = f"{base[: MAX_LENGTH - len(str(counter))]}{counter}"
        taken.add(name)
        names.append(name)
    return names


def forward(apps, schema_editor):
    user_model = apps.get_model("accounts", "User")
    users = list(user_model.objects.order_by("date_joined", "id"))
    for user, username in zip(users, build_usernames(u.email for u in users), strict=True):
        user_model.objects.filter(pk=user.pk).update(username=username, legacy_email=user.email)


def reverse(apps, schema_editor):
    user_model = apps.get_model("accounts", "User")
    for user in user_model.objects.all():
        # Las cuentas creadas después de migrar no tienen correo anterior: se les da uno
        # único y reconocible para que la unicidad del correo de la 002 se pueda restaurar.
        email = user.legacy_email or f"{user.username}@sin-correo.invalid"
        user_model.objects.filter(pk=user.pk).update(email=email, username=None)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_username_add"),
    ]

    operations = [
        migrations.RunPython(forward, reverse),
    ]
