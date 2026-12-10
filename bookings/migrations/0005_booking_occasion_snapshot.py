from django.db import migrations, models


def copy_event_names(apps, schema_editor):
    Booking = apps.get_model("bookings", "Booking")
    db = schema_editor.connection.alias
    batch = []
    for booking in Booking.objects.using(db).select_related("event_type").iterator(chunk_size=500):
        booking.occasion = booking.event_type.name if booking.event_type_id else ""
        batch.append(booking)
        if len(batch) >= 500:
            Booking.objects.using(db).bulk_update(batch, ["occasion"])
            batch.clear()
    if batch:
        Booking.objects.using(db).bulk_update(batch, ["occasion"])


class Migration(migrations.Migration):
    dependencies = [("bookings", "0004_alter_quoteline_hourly_rate_and_more")]

    operations = [
        migrations.AddField(
            model_name="booking",
            name="occasion",
            field=models.CharField(blank=True, max_length=80, null=True),
        ),
        migrations.RunPython(copy_event_names, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="booking",
            name="occasion",
            field=models.CharField(blank=True, max_length=80),
        ),
    ]
