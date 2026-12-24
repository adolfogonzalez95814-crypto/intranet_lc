import apps.accounts.models
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="username",
            field=models.CharField(max_length=150, null=True, verbose_name="nombre de usuario"),
        ),
        migrations.AddField(
            model_name="user",
            name="legacy_email",
            field=models.EmailField(
                blank=True, default="", editable=False, max_length=254, verbose_name="correo anterior"
            ),
        ),
        migrations.AlterField(
            model_name="user",
            name="email",
            field=apps.accounts.models.NormalizedEmailField(
                default="", max_length=254, verbose_name="correo"
            ),
        ),
    ]
