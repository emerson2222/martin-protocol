from django.db import migrations


def backfill_empty_booking_occasions(apps, schema_editor):
    Booking = apps.get_model("bookings", "Booking")
    db = schema_editor.connection.alias
    batch = []
    for booking in (Booking.objects.using(db).filter(occasion="")
                    .exclude(event_type_id__isnull=True)
                    .select_related("event_type").iterator(chunk_size=500)):
        booking.occasion = booking.event_type.name
        batch.append(booking)
        if len(batch) >= 500:
            Booking.objects.using(db).bulk_update(batch, ["occasion"])
            batch.clear()
    if batch:
        Booking.objects.using(db).bulk_update(batch, ["occasion"])


def remove_legacy_content_types(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    db = schema_editor.connection.alias
    ContentType.objects.using(db).filter(
        app_label="bookings", model="eventtype",
    ).delete()
    ContentType.objects.using(db).filter(
        app_label="website", model="occasioncard",
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("bookings", "0005_booking_occasion_snapshot"),
        ("website", "0013_remove_occasioncard"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [
        migrations.RunPython(backfill_empty_booking_occasions, migrations.RunPython.noop),
        migrations.RemoveField(model_name="booking", name="event_type"),
        migrations.RunPython(remove_legacy_content_types, migrations.RunPython.noop),
        migrations.DeleteModel(name="EventType"),
    ]
