"""Loads the content of the approved design into an empty database."""
import json
from pathlib import Path


def load(apps, schema_editor):
    """Historical seed function used by the already-published 0002 migration."""
    import json
    from pathlib import Path

    data = json.loads((Path(__file__).parent / "seed.json").read_text(encoding="utf-8"))
    db = schema_editor.connection.alias

    def model(app, name):
        return apps.get_model(app, name).objects.using(db)

    model("website", "SiteSettings").create(
        pk=1, brand_name="Martin Protocol", seo_title=data["seo_title"],
        seo_description=data["seo_description"], hero_text=data["hero_text"],
        about_text=data["about_text"], services_intro=data["services_intro"],
        why_intro=data["why_intro"], email="hello@martinprotocol.rw",
        phone="+250 788 000 000", location="Kigali, Rwanda")
    for i, name in enumerate(data["event_types"]):
        model("bookings", "EventType").create(name=name, order=i)
    for i, name in enumerate(data["regions"]):
        model("bookings", "Region").create(name=name, order=i)
    roles = {}
    for i, (name, rate, staff, checked, tip) in enumerate([
            ("Protocol Officers", 55, 2, True, ""), ("VIP Receptionists", 55, 1, False, ""),
            ("Check-In & Accreditation", 45, 1, False, ""),
            ("Event Coordinators", 65, 1, False,
             "Senior floor leads managing stage cues, speaker timing & VIP transitions.")]):
        roles[name] = model("bookings", "StaffRole").create(
            name=name, hourly_rate=rate, default_staff=staff, default_hours=5,
            selected_by_default=checked, tooltip=tip, order=i)
    for key, name in [("hero_images", "HeroImage"), ("gallery", "GalleryImage"), ("partners", "Partner"),
                      ("stats", "Stat"), ("why_tiles", "WhyTile")]:
        for i, row in enumerate(data[key]):
            model("website", name).create(order=i, **row)
    for i, row in enumerate(data["occasions"]):
        role = roles[row.pop("role")]
        model("website", "OccasionCard").create(order=i, role=role, **row)
    for i, group in enumerate(data["service_groups"]):
        services = group.pop("services")
        obj = model("website", "ServiceGroup").create(order=i, **group)
        for j, row in enumerate(services):
            role = roles[row.pop("role")]
            model("website", "Service").create(order=j, group=obj, role=role, **row)


def load_new_schema(apps, schema_editor):
    data = json.loads((Path(__file__).parent / "seed.json").read_text(encoding="utf-8"))
    db = schema_editor.connection.alias

    def model(app, name):
        return apps.get_model(app, name).objects.using(db)

    model("website", "SiteSettings").create(
        pk=1, brand_name="Martin Protocol",
        seo_title=data["seo_title"], seo_description=data["seo_description"],
        hero_text=data["hero_text"], about_text=data["about_text"],
        services_intro=data["services_intro"], why_intro=data["why_intro"],
        email="hello@martinprotocol.rw", phone="+250 788 000 000", location="Kigali, Rwanda")

    event_types = {}
    for i, name in enumerate(data["event_types"]):
        event_types[name] = model("bookings", "EventType").create(name=name, order=i)
    for i, name in enumerate(data["regions"]):
        model("bookings", "Region").create(name=name, order=i)
    roles = {}
    for i, (name, rate, staff, checked, tip) in enumerate([
            ("Protocol Officers", 55, 2, True, ""), ("VIP Receptionists", 55, 1, False, ""),
            ("Check-In & Accreditation", 45, 1, False, ""),
            ("Event Coordinators", 65, 1, False,
             "Senior floor leads managing stage cues, speaker timing & VIP transitions.")]):
        roles[name] = model("bookings", "StaffRole").create(
            name=name, hourly_rate=rate, default_staff=staff, default_hours=5,
            selected_by_default=checked, tooltip=tip, order=i)

    for key, name in [("hero_images", "HeroImage"), ("gallery", "GalleryImage"), ("partners", "Partner"),
                      ("stats", "Stat"), ("why_tiles", "WhyTile")]:
        for i, row in enumerate(data[key]):
            model("website", name).create(order=i, **row)
    occasion_aliases = {
        "Conferences": "Conference & Summit",
        "Corporate Galas": "Corporate Gala",
        "Weddings": "Wedding & Reception",
        "Official Summits": "Official State Gathering",
    }
    for i, row in enumerate(data["occasions"]):
        row.pop("role", None)  # Occasion cards no longer choose a staffing role.
        title = row.pop("title")
        is_general = title == "All Occasions"
        canonical_name = occasion_aliases.get(title, title)
        event_type = None if is_general else event_types.get(canonical_name)
        model("website", "OccasionCard").create(
            order=i, title=title, event_type=event_type, is_general=is_general, **row)
    for i, group in enumerate(data["service_groups"]):
        services = group.pop("services")
        default_role = roles[services[0]["role"]] if services else None
        obj = model("website", "ServiceGroup").create(order=i, default_role=default_role, **group)
        for j, row in enumerate(services):
            role = roles[row.pop("role")]
            model("website", "Service").create(order=j, group=obj, role=role, **row)
