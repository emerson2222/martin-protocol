from django.contrib import admin

from .models import (GalleryImage, HeroImage, OccasionCard, Partner, Service, ServiceGroup,
                     SiteSettings, Stat, WhyTile)


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    fieldsets = [
        ("Search engines (SEO)", {"fields": ["brand_name", "seo_title", "seo_description",
                                             "share_image_url", "google_site_verification"]}),
        ("Page text", {"fields": ["hero_text", "about_text", "services_intro", "why_intro"]}),
        ("Contact", {"fields": ["email", "phone", "location", "x_url", "linkedin_url", "instagram_url"]}),
    ]

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class OrderedAdmin(admin.ModelAdmin):
    list_editable = ["order", "is_active"]
    list_filter = ["is_active"]


for model in (HeroImage, GalleryImage, Partner, OccasionCard, Stat):
    admin.site.register(model, type(f"{model.__name__}Admin", (OrderedAdmin,),
                                    {"list_display": ["__str__", "order", "is_active"]}))


@admin.register(WhyTile)
class WhyTileAdmin(OrderedAdmin):
    list_display = ["__str__", "kind", "order", "is_active"]


class ServiceInline(admin.TabularInline):
    model = Service
    extra = 0


@admin.register(ServiceGroup)
class ServiceGroupAdmin(OrderedAdmin):
    list_display = ["title", "column", "order", "is_active"]
    inlines = [ServiceInline]
