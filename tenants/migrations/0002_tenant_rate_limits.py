from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("tenants", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="tenant",
            name="rate_limit",
            field=models.PositiveIntegerField(default=100),
        ),
        migrations.AddField(
            model_name="tenant",
            name="rate_limit_window_seconds",
            field=models.PositiveIntegerField(default=60),
        ),
    ]
