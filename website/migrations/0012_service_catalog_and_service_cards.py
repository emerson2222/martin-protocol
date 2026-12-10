from django.db import migrations


GROUPS = (
    (
        "VIP and Protocol Support",
        "Guest reception, diplomatic protocol, red carpet escorts and VIP seating.",
        1,
        ("Protocol & VIP Reception", "VIP Reception and Protocol Support", "VIP and Protocol Support"),
    ),
    (
        "Registration and Access",
        "Check-in desks, accreditation, guest lists, badges, greeters and ushers.",
        2,
        ("Guest Registration & Accreditation", "Guest Registration and Badges", "Registration and Access"),
    ),
    (
        "Event Coordination",
        "Programme flow, speaker escorts, crowd movement, backstage support, award presentations and guest departures.",
        3,
        ("Event Coordination & Programme Support", "Event Programme and On-Site Support", "Event Coordination"),
    ),
)

LEGACY_GUEST_GROUPS = (
    "Event Hospitality & Guest Management",
    "Guest Welcome and Assistance",
    "Guest Welcome & Assistance",
)

SERVICES = (
    ("Guest Reception", 1, 1, ("VIP Guest Reception", "Guest Reception", "Welcome and Guest Assistance", "Welcome and Guest Help")),
    ("Diplomatic Protocol", 1, 2, ("Diplomatic & Official Protocol", "Diplomatic Protocol", "Guest Protocol Assistance")),
    ("Red Carpet Escorts", 1, 3, ("VIP Arrival and Escort Assistance", "VIP Arrival Assistance", "Red Carpet Escorts")),
    ("VIP Seating", 1, 4, ("VIP Seating Assistance", "VIP Seating Support", "VIP Seating")),
    ("Check-In Desks", 2, 1, ("Guest Registration and Check-In", "Guest Registration", "Check-In Desks")),
    ("Accreditation", 2, 2, ("Guest Accreditation and Badge Distribution", "Guest Accreditation", "Accreditation")),
    ("Guest List Management", 2, 3, ("Guest List Management",)),
    ("Badge Distribution", 2, 4, ("Badge Preparation and Distribution", "Badge Distribution")),
    ("Greeters and Ushers", 2, 5, ("Guest Direction and Ushering", "Guest Directions and Usher Support", "Greeters and Ushers")),
    ("Programme Flow", 3, 1, ("Programme and Stage Coordination", "Programme and Stage Support", "Programme Flow")),
    ("Speaker Escorts", 3, 2, ("Speaker and Presenter Assistance", "Speaker and Presenter Support", "Speaker Escorts")),
    ("Crowd Movement", 3, 3, ("Guest Flow & Movement Coordination", "Guest Flow and Movement Support", "Guest Movement Support", "Crowd Movement")),
    ("Backstage Support", 3, 4, ("Backstage and On-Site Coordination", "On-Site Event Support", "Backstage Support")),
    ("Award Presentations", 3, 5, ("Awards and Presentation Assistance", "Awards and Presentation Support", "Award Presentations")),
    ("Guest Departures", 3, 6, ("Guest Departure Assistance", "Guest Departures")),
)

GROUP_ALIASES = {
    "VIP Reception and Protocol Support": 1,
    "VIP and Protocol Support": 1,
    "Guest Registration and Badges": 2,
    "Registration and Access": 2,
    "Event Programme and On-Site Support": 3,
    "Event Coordination": 3,
}


def migrate_service_catalog(apps, schema_editor):
    ServiceGroup = apps.get_model("website", "ServiceGroup")
    Service = apps.get_model("website", "Service")
    GalleryImage = apps.get_model("website", "GalleryImage")
    db = schema_editor.connection.alias

    all_groups = list(ServiceGroup.objects.using(db).all().order_by("order", "pk"))
    groups_by_title = {}
    groups_by_id = {group.pk: group for group in all_groups}
    for group in all_groups:
        groups_by_title.setdefault(group.title, []).append(group)

    target_groups = {}
    source_group_ids = set()
    source_group_title = {}
    for target_id, (title, description, order, aliases) in enumerate(GROUPS, start=1):
        candidates = []
        for alias in aliases:
            candidates.extend(groups_by_title.get(alias, []))
        if candidates:
            group = min(candidates, key=lambda item: (item.order, item.pk))
        else:
            group = ServiceGroup.objects.using(db).create(
                title=title, description=description, order=order, column=target_id, is_active=True,
            )
        target_groups[target_id] = group
        for old in candidates:
            source_group_ids.add(old.pk)
            source_group_title[old.pk] = old.title
        source_group_ids.add(group.pk)
        source_group_title[group.pk] = group.title
        group.title = title
        group.description = description
        group.order = order
        group.column = target_id
        group.is_active = True
        group.save(using=db, update_fields=["title", "description", "order", "column", "is_active"])

    # This old category was a test item, not a business service category.
    legacy_test_groups = [group for group in all_groups if group.title == "Martin Protocol Services"]
    for group in legacy_test_groups:
        source_group_ids.add(group.pk)
        source_group_title[group.pk] = group.title
    legacy_guest_groups = [group for group in all_groups if group.title in LEGACY_GUEST_GROUPS]
    for group in legacy_guest_groups:
        source_group_ids.add(group.pk)
        source_group_title[group.pk] = group.title

    kept_service_ids = set()
    canonical_services = {}
    for name, group_number, order, aliases in SERVICES:
        group = target_groups[group_number]
        candidates = list(Service.objects.using(db).filter(
            group_id__in=source_group_ids, name__in=aliases,
        ).order_by("pk"))
        priority = {alias: index for index, alias in enumerate(aliases)}
        candidates.sort(key=lambda item: (
            priority.get(item.name, len(priority)),
            0 if item.group_id == group.pk else 1,
            0 if item.is_active else 1,
            item.pk,
        ))
        if candidates:
            service = candidates[0]
            Service.objects.using(db).filter(pk__in=[item.pk for item in candidates[1:]]).delete()
            old_group = groups_by_id.get(service.group_id)
            old_default_role_id = old_group.default_role_id if old_group else None
            if (service.role_id is None and old_default_role_id
                    and old_default_role_id != group.default_role_id):
                # Preserve the old effective role when the service leaves its category.
                service.role_id = old_default_role_id
        else:
            service = Service.objects.using(db).create(group_id=group.pk, name=name, order=order)
        service.group_id = group.pk
        service.name = name
        service.order = order
        service.is_active = True
        service.card_title = ""
        service.card_image_id = None
        service.save(using=db, update_fields=["group", "name", "order", "is_active", "card_title", "card_image"])
        kept_service_ids.add(service.pk)
        canonical_services[name] = service

    Service.objects.using(db).filter(group_id__in=source_group_ids).exclude(pk__in=kept_service_ids).delete()

    # Put every retained gallery photo under the service category it actually depicts.
    for photo in GalleryImage.objects.using(db).filter(service_group_id__in=source_group_ids).order_by("pk"):
        old_title = source_group_title.get(photo.service_group_id, "")
        if old_title == "Martin Protocol Services":
            photo.delete()
            continue
        if old_title in ("Protocol & VIP Reception", "VIP Reception and Protocol Support", "VIP and Protocol Support"):
            target_number = 1
        elif old_title in ("Guest Registration & Accreditation", "Guest Registration and Badges", "Registration and Access"):
            target_number = 2
        elif old_title in ("Event Coordination & Programme Support", "Event Programme and On-Site Support", "Event Coordination"):
            target_number = 3
        elif old_title in ("Event Hospitality & Guest Management", "Guest Welcome and Assistance", "Guest Welcome & Assistance"):
            alt = photo.alt_text.lower()
            target_number = 1 if ("cocktail" in alt or "reception" in alt or "welcome" in alt) else 3
        else:
            # The chosen canonical group was created or renamed above.
            target_number = next((number for number, item in target_groups.items() if item.pk == photo.service_group_id), None)
        if target_number:
            photo.service_group_id = target_groups[target_number].pk
            photo.save(using=db, update_fields=["service_group"])

    # Remove duplicate and obsolete categories after their services and photos have been moved.
    canonical_group_ids = {group.pk for group in target_groups.values()}
    old_group_ids = source_group_ids - canonical_group_ids
    ServiceGroup.objects.using(db).filter(pk__in=old_group_ids).delete()

    # A card is configured only when there is a relevant photo inside that same category.
    def choose_photo(group_number, terms):
        photos = GalleryImage.objects.using(db).filter(
            service_group_id=target_groups[group_number].pk, is_active=True,
        ).order_by("order", "pk")
        for term in terms:
            photo = photos.filter(alt_text__icontains=term).first()
            if photo:
                return photo
        return None

    card_choices = (
        ("Guest Reception", 1, ("cocktail", "reception"), "Guest Reception"),
        ("Check-In Desks", 2, ("registration", "check-in", "accreditation"), "Guest Check-In"),
        ("Programme Flow", 3, ("speaker", "stage", "conference"), "Programme Flow"),
    )
    for service_name, group_number, terms, card_title in card_choices:
        photo = choose_photo(group_number, terms)
        service = canonical_services[service_name]
        service.card_title = card_title if photo else ""
        service.card_image_id = photo.pk if photo else None
        service.save(using=db, update_fields=["card_title", "card_image"])


class Migration(migrations.Migration):
    dependencies = [
        ("website", "0011_service_card_fields"),
        ("bookings", "0005_booking_occasion_snapshot"),
    ]

    operations = [
        migrations.RunPython(migrate_service_catalog, migrations.RunPython.noop),
    ]
