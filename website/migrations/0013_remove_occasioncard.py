from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0012_service_catalog_and_service_cards"),
    ]

    operations = [
        migrations.DeleteModel(name="OccasionCard"),
    ]
