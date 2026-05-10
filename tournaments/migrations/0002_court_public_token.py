from django.db import migrations, models

import tournaments.models


def fill_court_tokens(apps, schema_editor):
    Court = apps.get_model("tournaments", "Court")
    for court in Court.objects.filter(public_token__isnull=True):
        token = tournaments.models.public_token()
        while Court.objects.filter(public_token=token).exists():
            token = tournaments.models.public_token()
        court.public_token = token
        court.save(update_fields=["public_token"])


class Migration(migrations.Migration):

    dependencies = [
        ("tournaments", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="court",
            name="public_token",
            field=models.SlugField(
                null=True,
                verbose_name="コート別URLトークン",
            ),
        ),
        migrations.RunPython(fill_court_tokens, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="court",
            name="public_token",
            field=models.SlugField(
                default=tournaments.models.public_token,
                unique=True,
                verbose_name="コート別URLトークン",
            ),
        ),
    ]
