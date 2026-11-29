import json

from django.conf import settings
from django.db.models import Prefetch
from django.http import HttpResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_safe

from bookings.forms import BookingForm
from bookings.models import EventType, Region, StaffRole
from bookings.services import unavailable_dates

from .models import (GalleryImage, HeroImage, OccasionCard, Partner, Service, ServiceGroup,
                     SiteSettings, Stat, WhyTile)


def structured_data(site, services):
    """schema.org data for search engines. Only states what's in the database."""
    home = settings.SITE_URL + "/"
    business = {
        "@type": "ProfessionalService", "@id": home + "#business",
        "name": site.brand_name, "url": home, "description": site.seo_description,
        "email": site.email, "areaServed": {"@type": "Country", "name": "Rwanda"},
        "address": {"@type": "PostalAddress", "addressLocality": "Kigali", "addressCountry": "RW"},
    }
    if not site.phone_is_placeholder:
        business["telephone"] = site.phone_link
    if site.share_image_url:
        business["image"] = site.share_image_url
    profiles = [u for u in (site.x_url, site.linkedin_url, site.instagram_url) if u]
    if profiles:
        business["sameAs"] = profiles
    if services:
        business["hasOfferCatalog"] = {
            "@type": "OfferCatalog", "name": "Event protocol services",
            "itemListElement": [{"@type": "Offer", "itemOffered": {"@type": "Service", "name": n}}
                                for n in services]}
    website = {"@type": "WebSite", "@id": home + "#website", "url": home, "name": site.brand_name}
    raw = json.dumps({"@context": "https://schema.org", "@graph": [business, website]})
    # Stop admin-entered text from closing the <script> element.
    return raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


@require_safe
@ensure_csrf_cookie
@never_cache
def home(request):
    site = SiteSettings.load()
    groups = list(ServiceGroup.objects.filter(is_active=True).prefetch_related(
        Prefetch("services", queryset=Service.objects.filter(is_active=True).select_related("role"))))
    columns = [[g for g in groups if g.column == n] for n in (1, 2, 3)]
    names = [s.name for g in groups if g.column != 3 for s in g.services.all()]
    roles = [{"id": r.pk, "name": r.name, "rate": r.hourly_rate, "staff": r.default_staff,
              "hours": r.default_hours, "checked": r.selected_by_default, "tooltip": r.tooltip}
             for r in StaffRole.objects.filter(is_active=True)]
    active = {"is_active": True}
    return render(request, "website/home.html", {
        "site": site,
        "canonical_url": settings.SITE_URL + "/",
        "share_image": site.share_image_url or settings.SITE_URL + static("img/share.png"),
        "allow_indexing": settings.ALLOW_INDEXING,
        "json_ld": structured_data(site, names),
        "hero_images": list(HeroImage.objects.filter(**active)[:4]),
        "partners": Partner.objects.filter(**active),
        "occasions": OccasionCard.objects.filter(**active).select_related("role"),
        "stats": Stat.objects.filter(**active),
        "service_columns": columns,
        "why_tiles": WhyTile.objects.filter(**active),
        "gallery": GalleryImage.objects.filter(**active),
        "event_types": EventType.objects.filter(is_active=True),
        "regions": Region.objects.filter(is_active=True),
        "booking_form": BookingForm(),
        "quote_roles": roles,
        "unavailable_dates": unavailable_dates(),
    })


@require_safe
def robots_txt(request):
    if settings.ALLOW_INDEXING:
        # The admin address is deliberately not listed; it sends a noindex header.
        lines = ["User-agent: *", "Disallow: /api/", f"Sitemap: {settings.SITE_URL}/sitemap.xml"]
    else:
        lines = ["User-agent: *", "Disallow: /"]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")


@require_safe
def sitemap_xml(request):
    from django.utils.html import escape
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           f'  <url><loc>{escape(settings.SITE_URL)}/</loc></url>\n</urlset>\n')
    return HttpResponse(xml, content_type="application/xml")
