from django.db import migrations, models
import django.db.models.deletion


class AddFieldIfMissing(migrations.AddField):
    """Add a field's database column only when it is not already present."""

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        model = to_state.apps.get_model(app_label, self.model_name)
        field = model._meta.get_field(self.name)
        with schema_editor.connection.cursor() as cursor:
            columns = schema_editor.connection.introspection.get_table_description(
                cursor, model._meta.db_table
            )
        if not any(column.name == field.column for column in columns):
            super().database_forwards(app_label, schema_editor, from_state, to_state)


def assign_existing_gallery_content(apps, schema_editor):
    db = schema_editor.connection.alias
    GalleryImage = apps.get_model("website", "GalleryImage")
    OccasionCard = apps.get_model("website", "OccasionCard")
    ServiceGroup = apps.get_model("website", "ServiceGroup")

    groups = {group.title: group.pk for group in ServiceGroup.objects.using(db).all()}
    categories = {
        "VIP Reception and Protocol Support": ("vip", "diplomatic", "protocol"),
        "Guest Registration and Badges": ("registration", "check-in", "badge"),
        "Guest Welcome and Assistance": ("wedding", "evening", "welcome", "reception"),
        "Event Programme and On-Site Support": ("conference", "gala", "programme", "coordination"),
    }
    for photo in GalleryImage.objects.using(db).filter(service_group__isnull=True):
        text = photo.alt_text.lower()
        selected = next((groups[name] for name, words in categories.items()
                         if name in groups and any(word in text for word in words)), None)
        if selected:
            photo.service_group_id = selected
            if "conference" in text:
                photo.occasion_id = OccasionCard.objects.using(db).filter(title__icontains="Conference").values_list("pk", flat=True).first()
            elif "gala" in text:
                photo.occasion_id = OccasionCard.objects.using(db).filter(title__icontains="Gala").values_list("pk", flat=True).first()
            elif "wedding" in text:
                photo.occasion_id = OccasionCard.objects.using(db).filter(title__icontains="Wedding").values_list("pk", flat=True).first()
            photo.save(using=db, update_fields=["service_group", "occasion"])

    occasion_destinations = {
        "Conference": "Event Programme and On-Site Support",
        "Gala": "Event Programme and On-Site Support",
        "Wedding": "Guest Welcome and Assistance",
        "Summit": "VIP Reception and Protocol Support",
        "All Occasions": "Guest Welcome and Assistance",
    }
    for card in OccasionCard.objects.using(db).filter(gallery_group__isnull=True):
        destination = next((groups[group] for word, group in occasion_destinations.items()
                            if word.lower() in card.title.lower() and group in groups), None)
        if destination:
            OccasionCard.objects.using(db).filter(pk=card.pk).update(gallery_group_id=destination)


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0005_servicegroup_description"),
    ]

    operations = [
        AddFieldIfMissing(
            model_name="galleryimage",
            name="service_group",
            field=models.ForeignKey(
                blank=True,
                help_text="Choose the service row where this photo should appear.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="gallery_images",
                to="website.servicegroup",
            ),
        ),
        migrations.AddField(
            model_name="galleryimage",
            name="occasion",
            field=models.ForeignKey(
                blank=True,
                help_text="Optional occasion for linking this photo to a home-page occasion card.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="gallery_images",
                to="website.occasioncard",
            ),
        ),
        migrations.AddField(
            model_name="occasioncard",
            name="gallery_group",
            field=models.ForeignKey(
                blank=True,
                help_text="Gallery service row opened when this occasion card is selected.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="occasion_cards",
                to="website.servicegroup",
            ),
        ),
        migrations.RunPython(assign_existing_gallery_content, migrations.RunPython.noop),
    ]
