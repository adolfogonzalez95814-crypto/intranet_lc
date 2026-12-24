import apps.accounts.models
import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_username_backfill"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="username",
            field=apps.accounts.models.NormalizedUsernameField(
                max_length=150,
                unique=True,
                validators=[
                    django.core.validators.RegexValidator(
                        r"^[a-z0-9._+-]+\Z",
                        "Use solo letras sin acentos, números y . _ - +, sin espacios ni @.",
                    )
                ],
                verbose_name="nombre de usuario",
                error_messages={"unique": "Ya existe un usuario con ese nombre de usuario."},
            ),
        ),
        migrations.RemoveField(
            model_name="user",
            name="email",
        ),
    ]
