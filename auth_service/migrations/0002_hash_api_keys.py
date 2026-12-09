import hashlib

from django.db import migrations, models


def hash_existing_keys(apps, schema_editor):
    APIKey = apps.get_model("auth_service", "APIKey")
    database = schema_editor.connection.alias
    for api_key in APIKey.objects.using(database).all().iterator():
        api_key.key_hash = hashlib.sha256(api_key.key_hash.encode("utf-8")).hexdigest()
        api_key.save(using=database, update_fields=["key_hash"])


class Migration(migrations.Migration):
    dependencies = [
        ("auth_service", "0001_initial"),
    ]

    operations = [
        migrations.RenameField(
            model_name="apikey",
            old_name="key",
            new_name="key_hash",
        ),
        migrations.RunPython(hash_existing_keys, migrations.RunPython.noop),
    ]
