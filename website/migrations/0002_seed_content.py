from django.db import migrations

from website.seed import load


class Migration(migrations.Migration):
    dependencies = [("website", "0001_initial"), ("bookings", "0001_initial")]
    operations = [migrations.RunPython(load, migrations.RunPython.noop)]
