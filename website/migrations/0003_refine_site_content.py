from django.db import migrations, models


SERVICE_NAMES = {
    "VIP Guest Reception": ("Protocol & VIP Reception", 1, "VIP Guest Reception", "VIP & Protocol Teams"),
    "Diplomatic & Official Protocol": ("Protocol & VIP Reception", 1, "Guest Protocol Support", "VIP & Protocol Teams"),
    "Red Carpet & Arrival Escorts": ("Protocol & VIP Reception", 1, "VIP Arrival and Escort Assistance", "VIP & Protocol Teams"),
    "Seating & VVIP Placement": ("Protocol & VIP Reception", 1, "VIP Seating Assistance", "VIP & Protocol Teams"),
    "Check-In & Accreditation Desks": ("Guest Registration & Accreditation", 2, "Guest Registration and Check-In", "Registration & Access"),
    "Guest List & Badge Control": ("Guest Registration & Accreditation", 2, "Guest Accreditation and Badge Distribution", "Registration & Access"),
    "Welcome Greeters": ("Event Hospitality & Guest Management", 3, "Welcome and Guest Assistance", "Registration & Access"),
    "Usher & Hall Direction": ("Event Hospitality & Guest Management", 3, "Guest Direction and Ushering", "Registration & Access"),
    "Crowd & Transition Management": ("Event Hospitality & Guest Management", 3, "Guest Flow and Movement Support", "Event Coordination"),
    "Departure & Farewell Coordination": ("Event Hospitality & Guest Management", 3, "Guest Departure Assistance", "Event Coordination"),
    "Stage & Program Flow Support": ("Event Coordination & Programme Support", 4, "Programme and Stage Coordination", "Event Coordination"),
    "Keynote & Panelist Escorts": ("Event Coordination & Programme Support", 4, "Speaker and Presenter Assistance", "Event Coordination"),
    "Backstage & Floor Liaisons": ("Event Coordination & Programme Support", 4, "Backstage and On-Site Coordination", "Event Coordination"),
    "Gift & Award Presentation": ("Event Coordination & Programme Support", 4, "Awards and Presentation Assistance", "Event Coordination"),
}

EXPECTED_GROUPS = {
    "VIP & Protocol Teams": {
        "VIP Guest Reception", "Diplomatic & Official Protocol",
        "Red Carpet & Arrival Escorts", "Seating & VVIP Placement",
    },
    "Registration & Access": {
        "Check-In & Accreditation Desks", "Guest List & Badge Control",
        "Welcome Greeters", "Usher & Hall Direction",
    },
    "Event Coordination": {
        "Stage & Program Flow Support", "Keynote & Panelist Escorts",
        "Crowd & Transition Management", "Backstage & Floor Liaisons",
        "Gift & Award Presentation", "Departure & Farewell Coordination",
    },
    "Occasions": {
        "Conferences & Summits", "Corporate Galas", "Weddings & Receptions",
        "Official State Gatherings", "Workshops & Seminars",
        "Private Celebrations", "Cultural & Gala Nights",
    },
}


def refine_seeded_content(apps, schema_editor):
    db = schema_editor.connection.alias
    SiteSettings = apps.get_model("website", "SiteSettings")
    Service = apps.get_model("website", "Service")
    ServiceGroup = apps.get_model("website", "ServiceGroup")
    Stat = apps.get_model("website", "Stat")
    WhyTile = apps.get_model("website", "WhyTile")

    site = SiteSettings.objects.using(db).filter(pk=1).first()
    if site:
        old_copy = {
            "hero_text": "We specialize in VIP guest reception, diplomatic protocol, and calm on-site coordination—personalizing every detail from arrival greetings to seamless program flow for complete peace of mind.",
            "about_text": "At Martin Protocol, our journey began with a clear commitment to bringing poised, dignified hospitality to Rwanda’s most distinguished gatherings. From international summits and executive forums in Kigali to landmark weddings and private celebrations, we orchestrate every arrival and seating arrangement with quiet precision.\n\nWe take pride in fielding a disciplined roster of trained protocol officers, VIP receptionists, accreditation specialists, and floor coordinators. Our team works seamlessly alongside event organizers so hosts remain present with their guests while every transition runs effortlessly on schedule.",
            "services_intro": "We provide professional, thoroughly briefed protocol and hospitality personnel across Rwanda, delivering refined guest solutions for corporate events, summits, and private celebrations.",
            "why_intro": "Turn your event into a composed, memorable experience with Rwanda’s dedicated protocol and guest management specialists. Every detail is briefed in advance so your guests feel effortlessly welcomed, whether it is a state gathering or an intimate celebration. Let us handle the details so you can focus on enjoying your own occasion.",
            "seo_title": "Event Protocol Agency in Rwanda | Martin Protocol",
            "seo_description": "VIP guest reception, diplomatic protocol and calm on-site event coordination in Kigali and across Rwanda. Get an instant estimate or book your date.",
        }
        new_copy = {
            "hero_text": "Martin Protocol provides guest reception, protocol support and event hospitality services across Rwanda. We help organisations welcome guests and support well-organised events.",
            "about_text": "Martin Protocol is a protocol and event hospitality service provider based in Rwanda. We support organisations, businesses and event organisers with guest reception, protocol assistance and on-site event support.\n\nOur team works with event organisers to welcome guests, provide directions and help each event run smoothly.",
            "services_intro": "From guest reception and registration to VIP assistance and event coordination, we provide dependable event staff and practical support for each occasion.",
            "why_intro": "We work with event organisers to welcome guests, provide clear assistance and support a well-organised event from arrival to departure.",
            "seo_title": "Protocol and Event Hospitality Services in Rwanda | Martin Protocol",
            "seo_description": "Guest reception, protocol support and event hospitality services for organisations and event organisers in Rwanda.",
        }
        fields = []
        for field, old_value in old_copy.items():
            if getattr(site, field) == old_value:
                setattr(site, field, new_copy[field])
                fields.append(field)
        if fields:
            site.save(using=db, update_fields=fields)

    groups = {
        group.title: group
        for group in ServiceGroup.objects.using(db).filter(
            title__in=EXPECTED_GROUPS.keys()
        ).prefetch_related("services")
    }
    can_migrate_services = set(groups) == set(EXPECTED_GROUPS)
    if can_migrate_services:
        can_migrate_services = all(
            set(group.services.using(db).values_list("name", flat=True)) == expected
            for name, expected in EXPECTED_GROUPS.items()
            for group in [groups[name]]
        )
        expected_state = {
            "VIP & Protocol Teams": (1, 0),
            "Registration & Access": (1, 1),
            "Event Coordination": (2, 2),
            "Occasions": (3, 3),
        }
        can_migrate_services = can_migrate_services and all(
            group.is_active and (group.column, group.order) == expected_state[name]
            for name, group in groups.items()
        )
        if can_migrate_services:
            can_migrate_services = all(
                Service.objects.using(db).filter(group=group, is_active=True).count()
                == len(EXPECTED_GROUPS[name])
                for name, group in groups.items()
            )

    if can_migrate_services:
        occasion_group = groups["Occasions"]
        Service.objects.using(db).filter(group=occasion_group).update(is_active=False)
        target_groups = {
            "Protocol & VIP Reception": groups["VIP & Protocol Teams"],
            "Guest Registration & Accreditation": groups["Registration & Access"],
            "Event Coordination & Programme Support": groups["Event Coordination"],
            "Event Hospitality & Guest Management": occasion_group,
        }
        for title, group in target_groups.items():
            group.title = title
            group.column = {
                "Protocol & VIP Reception": 1,
                "Guest Registration & Accreditation": 2,
                "Event Hospitality & Guest Management": 3,
                "Event Coordination & Programme Support": 4,
            }[title]
            group.order = group.column
            group.is_active = True
            group.save(using=db, update_fields=["title", "column", "order", "is_active"])

        for old_name, (new_group_title, _column, new_name, source_group) in SERVICE_NAMES.items():
            service = Service.objects.using(db).filter(
                name=old_name, group=groups[source_group], is_active=True,
            ).first()
            if service is None:
                continue
            service.name = new_name
            service.group = target_groups[new_group_title]
            service.save(using=db, update_fields=["name", "group"])

    seeded_stats = [
        ("150+ EVENTS", "Executed across Kigali & beyond"),
        ("50,000+", "Guests warmly received"),
        ("100%", "Dedicated protocol supervision"),
    ]
    if all(Stat.objects.using(db).filter(value=value, label=label).exists()
           for value, label in seeded_stats):
        Stat.objects.using(db).filter(
            value__in=[value for value, _label in seeded_stats]
        ).update(is_active=False)

    old_tiles = {
        "Trained Protocol Officers": "Carefully vetted, bilingual protocol specialists trained in diplomatic precedence, VIP escort etiquette, and formal event conduct.",
        "Calm Precision & Etiquette": "Discreet floor supervision, synchronized cueing, and graceful crowd flow that keep high-stakes timelines running without friction.",
        "Tailored Guest Experience": "Bespoke staffing plans adapted to your venue layout, guest profile, and cultural traditions, whether 40 VIPs or 2,000 delegates.",
        "Briefed Before Every Event": "Every team member receives the run of show, seating plan, and VIP details in advance, so each guest is greeted with confidence.",
    }
    new_tiles = [
        ("Guest Assistance", "We welcome guests, answer questions and help them find where they need to go."),
        ("Support During the Event", "We work with event organisers and help guests move between activities."),
        ("Support for Your Event", "We discuss your event needs and plan support with you."),
        ("Planning with Organisers", "We review the event schedule and guest needs with the organisers."),
    ]
    current_tiles = list(WhyTile.objects.using(db).filter(title__in=old_tiles))
    if len(current_tiles) == len(old_tiles) and all(old_tiles[tile.title] == tile.text for tile in current_tiles):
        for tile, (title, text) in zip(current_tiles, new_tiles):
            tile.title = title
            tile.text = text
            tile.save(using=db, update_fields=["title", "text"])
class Migration(migrations.Migration):
    dependencies = [("website", "0002_seed_content")]

    operations = [
        migrations.AlterField(
            model_name="servicegroup",
            name="column",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "First"), (2, "Second"), (3, "Third"), (4, "Fourth")],
                default=1,
            ),
        ),
        migrations.RunPython(refine_seeded_content, migrations.RunPython.noop),
    ]
