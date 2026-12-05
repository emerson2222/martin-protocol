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
from bookings.models import Region
from bookings.services import unavailable_dates

from .models import GalleryImage, HeroImage, OccasionCard, Partner, ServiceGroup, SiteSettings, Stat, WhyTile
from .selectors import get_homepage_quote_data, get_homepage_service_data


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
    service_data = get_homepage_service_data()
    quote_data = get_homepage_quote_data()
    booking_form = BookingForm()
    active = {"is_active": True}
    photo_query = GalleryImage.objects.filter(is_active=True).select_related("service_group").order_by("order", "pk")
    active_groups = ServiceGroup.objects.filter(is_active=True).order_by("order", "pk").prefetch_related(
        Prefetch("gallery_images", queryset=photo_query)
    )
    occasion_cards = OccasionCard.objects.filter(**active).select_related("role").prefetch_related(
        Prefetch("gallery_groups", queryset=active_groups),
        Prefetch("gallery_images", queryset=photo_query),
    )
    for card in occasion_cards:
        photos_by_id = {}
        first_photo_group_id = None
        for group in card.gallery_groups.all():
            group_photos = list(group.gallery_images.all())
            if group_photos and first_photo_group_id is None:
                first_photo_group_id = group.pk
            photos_by_id.update((photo.pk, photo) for photo in group_photos)
        for photo in card.gallery_images.all():
            if photo.service_group_id and photo.service_group and photo.service_group.is_active:
                photos_by_id[photo.pk] = photo
        card.occasion_gallery_images = sorted(photos_by_id.values(), key=lambda photo: (photo.order, photo.pk))
        card.gallery_jump_group_id = first_photo_group_id or next(
            (photo.service_group_id for photo in card.occasion_gallery_images if photo.service_group_id), None
        )
    return render(request, "website/home.html", {
        "site": site,
        "canonical_url": settings.SITE_URL + "/",
        "share_image": site.share_image_url or settings.SITE_URL + static("img/share.png"),
        "allow_indexing": settings.ALLOW_INDEXING,
        "json_ld": structured_data(site, service_data.schema_service_names),
        "hero_images": list(HeroImage.objects.filter(**active)[:4]),
        "partners": Partner.objects.filter(**active),
        "occasions": occasion_cards,
        "stats": Stat.objects.filter(**active),
        "service_groups": service_data.groups,
        "why_tiles": WhyTile.objects.filter(**active),
        "gallery": GalleryImage.objects.filter(**active),
        "regions": Region.objects.filter(is_active=True),
        "booking_form": booking_form,
        "booking_services": booking_form.fields["service_requested"].choices,
        "quote_roles": quote_data.positions,
        "quote_role_ids_by_code": quote_data.role_ids_by_code,
        "unavailable_dates": unavailable_dates(),
    })


@require_safe
@ensure_csrf_cookie
@never_cache
def gallery(request):
    site = SiteSettings.load()
    service_data = get_homepage_service_data()
    quote_data = get_homepage_quote_data()
    booking_form = BookingForm()
    photo_query = GalleryImage.objects.filter(is_active=True).select_related("occasion")
    groups = list(ServiceGroup.objects.filter(is_active=True).prefetch_related(
        Prefetch("gallery_images", queryset=photo_query)
    ))
    groups = [group for group in groups if group.gallery_images.all()]
    return render(request, "website/gallery.html", {
        "site": site,
        "canonical_url": settings.SITE_URL + "/gallery/",
        "share_image": site.share_image_url or settings.SITE_URL + static("img/share.png"),
        "allow_indexing": settings.ALLOW_INDEXING,
        "json_ld": structured_data(site, service_data.schema_service_names),
        "gallery_groups": groups,
        "ungrouped_gallery": photo_query.filter(service_group__isnull=True),
        "quote_roles": quote_data.positions,
        "quote_role_ids_by_code": quote_data.role_ids_by_code,
        "unavailable_dates": unavailable_dates(),
        "regions": Region.objects.filter(is_active=True),
        "booking_form": booking_form,
        "booking_services": booking_form.fields["service_requested"].choices,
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
           f'  <url><loc>{escape(settings.SITE_URL)}/</loc></url>\n'
           f'  <url><loc>{escape(settings.SITE_URL)}/gallery/</loc></url>\n</urlset>\n')
    return HttpResponse(xml, content_type="application/xml")
