from django.db import migrations, models
from django.utils.text import slugify


def populate_staff_role_codes(apps, schema_editor):
    StaffRole = apps.get_model("bookings", "StaffRole")
    database = schema_editor.connection.alias
    used_codes = set()

    for role in StaffRole.objects.using(database).order_by("pk").iterator():
        base = slugify(role.name)[:100] or f"role-{role.pk}"
        code = base
        suffix = 2
        while code in used_codes:
            marker = f"-{suffix}"
            code = f"{base[:100 - len(marker)]}{marker}"
            suffix += 1
        role.code = code
        role.save(using=database, update_fields=["code"])
        used_codes.add(code)


class Migration(migrations.Migration):
    dependencies = [
        ("bookings", "0001_initial"),
        # Seeded roles are created in this migration on a fresh database.
        ("website", "0002_seed_content"),
    ]

    operations = [
        migrations.AddField(
            model_name="staffrole",
            name="code",
            # Avoid PostgreSQL creating a pattern_ops index here and then again
            # when AlterField adds the final unique constraint below.
            field=models.SlugField(blank=True, db_index=False, default="", max_length=100),
            preserve_default=False,
        ),
        migrations.RunPython(populate_staff_role_codes, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="staffrole",
            name="code",
            field=models.SlugField(blank=True, editable=False, max_length=100, unique=True),
        ),
    ]
