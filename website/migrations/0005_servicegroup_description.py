from django.db import migrations, models


def ensure_servicegroup_description(apps, schema_editor):
    ServiceGroup = apps.get_model("website", "ServiceGroup")
    table = ServiceGroup._meta.db_table
    connection = schema_editor.connection
    with connection.cursor() as cursor:
        columns = {
            column.name
            for column in connection.introspection.get_table_description(cursor, table)
        }
    if "description" not in columns:
        schema_editor.execute(
            f"ALTER TABLE {schema_editor.quote_name(table)} "
            f"ADD COLUMN {schema_editor.quote_name('description')} text NOT NULL DEFAULT ''"
        )


class Migration(migrations.Migration):
    dependencies = [("website", "0004_plain_service_names")]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunPython(
                    ensure_servicegroup_description,
                    migrations.RunPython.noop,
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="servicegroup",
                    name="description",
                    field=models.TextField(blank=True, default=""),
                ),
            ],
        ),
    ]
