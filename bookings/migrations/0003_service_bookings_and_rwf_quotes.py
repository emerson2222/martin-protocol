from decimal import Decimal, ROUND_HALF_UP

from django.core.validators import MaxValueValidator
from django.db import migrations, models
import django.db.models.deletion


USD_TO_RWF = Decimal("1482.69")


def to_rwf(amount):
    return int((Decimal(amount) * USD_TO_RWF).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def convert_existing_values(apps, schema_editor):
    db = schema_editor.connection.alias
    StaffRole = apps.get_model("bookings", "StaffRole")
    QuoteRequest = apps.get_model("bookings", "QuoteRequest")
    QuoteLine = apps.get_model("bookings", "QuoteLine")
    Booking = apps.get_model("bookings", "Booking")

    for role in StaffRole.objects.using(db).all().iterator():
        role.hourly_rate = to_rwf(role.hourly_rate)
        role.save(using=db, update_fields=["hourly_rate"])

    for quote in QuoteRequest.objects.using(db).all().iterator():
        quote.total_rwf = to_rwf(quote.total_usd)
        quote.save(using=db, update_fields=["total_rwf"])

    for line in QuoteLine.objects.using(db).all().iterator():
        line.hourly_rate_rwf = to_rwf(line.hourly_rate)
        line.save(using=db, update_fields=["hourly_rate_rwf"])

    for booking in Booking.objects.using(db).filter(
        service_requested="", event_type__isnull=False,
    ).select_related("event_type").iterator():
        booking.service_requested = booking.event_type.name
        booking.save(using=db, update_fields=["service_requested"])


class Migration(migrations.Migration):
    dependencies = [("bookings", "0002_staffrole_stable_code")]

    operations = [
        migrations.AddField(
            model_name="booking",
            name="service_requested",
            field=models.CharField(blank=True, default="", max_length=120),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name="booking",
            name="event_type",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                to="bookings.eventtype",
            ),
        ),
        migrations.AlterField(
            model_name="staffrole",
            name="hourly_rate",
            field=models.PositiveIntegerField(
                "Hourly rate per person (RWF)",
                validators=[MaxValueValidator(10000000)],
            ),
        ),
        migrations.AddField(
            model_name="quoterequest",
            name="total_rwf",
            field=models.PositiveIntegerField(default=0, editable=False, verbose_name="Estimate (RWF)"),
        ),
        migrations.AddField(
            model_name="quoteline",
            name="hourly_rate_rwf",
            field=models.PositiveIntegerField(default=0, verbose_name="Hourly rate (RWF)"),
        ),
        migrations.RunPython(convert_existing_values, migrations.RunPython.noop),
    ]
