from django.db import migrations


GROUPS = {
    "Protocol & VIP Reception": (
        "VIP Reception and Protocol Support",
        {
            "VIP Guest Reception": "VIP Guest Reception",
            "Guest Protocol Support": "Guest Protocol Assistance",
            "VIP Arrival and Escort Assistance": "VIP Arrival Assistance",
            "VIP Seating Assistance": "VIP Seating Support",
        },
    ),
    "Guest Registration & Accreditation": (
        "Guest Registration and Badges",
        {
            "Guest Registration and Check-In": "Guest Registration",
            "Guest Accreditation and Badge Distribution": "Badge Preparation and Distribution",
        },
    ),
    "Event Hospitality & Guest Management": (
        "Guest Welcome and Assistance",
        {
            "Welcome and Guest Assistance": "Welcome and Guest Help",
            "Guest Direction and Ushering": "Guest Directions and Usher Support",
            "Guest Flow and Movement Support": "Guest Movement Support",
            "Guest Departure Assistance": "Guest Departure Assistance",
        },
    ),
    "Event Coordination & Programme Support": (
        "Event Programme and On-Site Support",
        {
            "Programme and Stage Coordination": "Programme and Stage Support",
            "Speaker and Presenter Assistance": "Speaker and Presenter Support",
            "Backstage and On-Site Coordination": "On-Site Event Support",
            "Awards and Presentation Assistance": "Awards and Presentation Support",
        },
    ),
}


def simplify_default_service_content(apps, schema_editor):
    Service = apps.get_model("website", "Service")
    ServiceGroup = apps.get_model("website", "ServiceGroup")
    db = schema_editor.connection.alias

    for old_title, (new_title, service_names) in GROUPS.items():
        group = ServiceGroup.objects.using(db).filter(title=old_title).first()
        if not group or not group.is_active:
            continue
        services = list(Service.objects.using(db).filter(group=group))
        if len(services) != len(service_names):
            continue
        if not all(service.is_active and service.name in service_names for service in services):
            continue

        group.title = new_title
        group.save(using=db, update_fields=["title"])
        for service in services:
            service.name = service_names[service.name]
            service.save(using=db, update_fields=["name"])


class Migration(migrations.Migration):
    dependencies = [("website", "0003_refine_site_content")]

    operations = [migrations.RunPython(simplify_default_service_content, migrations.RunPython.noop)]
