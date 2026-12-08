from django.db import migrations, models


DUPLICATE_SERVICES = (
    ("Protocol & VIP Reception", "VIP Guest Reception"),
    ("Event Hospitality & Guest Management", "Guest Departure Assistance"),
)


def remove_known_inactive_duplicates(apps, schema_editor):
    Service = apps.get_model("website", "Service")
    db = schema_editor.connection.alias

    for group_title, name in DUPLICATE_SERVICES:
        active_exists = Service.objects.using(db).filter(
            group__title=group_title,
            name=name,
            is_active=True,
        ).exists()
        if active_exists:
            Service.objects.using(db).filter(
                group__title=group_title,
                name=name,
                is_active=False,
            ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0009_service_unique_service_name_per_group"),
    ]

    operations = [
        migrations.RunPython(remove_known_inactive_duplicates, migrations.RunPython.noop),
        migrations.RemoveConstraint(
            model_name="service",
            name="unique_service_name_per_group",
        ),
        migrations.AddConstraint(
            model_name="service",
            constraint=models.UniqueConstraint(
                fields=("group", "name"),
                name="unique_service_name_per_group",
                violation_error_message="This service already exists in that category.",
            ),
        ),
    ]
