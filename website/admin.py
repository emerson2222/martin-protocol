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


for model in (HeroImage, Partner, Stat):
    admin.site.register(model, type(f"{model.__name__}Admin", (OrderedAdmin,),
                                    {"list_display": ["__str__", "order", "is_active"]}))


@admin.register(GalleryImage)
class GalleryImageAdmin(OrderedAdmin):
    list_display = ["alt_text", "service_group", "order", "is_active"]
    list_filter = ["is_active", "service_group"]
    fields = ["alt_text", "image", "image_url", "service_group", "order", "is_active"]

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.base_fields["service_group"].required = True
        return form

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "service_group":
            kwargs["queryset"] = ServiceGroup.objects.filter(is_active=True).order_by("order", "pk")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(OccasionCard)
class OccasionCardAdmin(OrderedAdmin):
    list_display = ["title", "mapped_service_groups", "order", "is_active"]
    fields = ["title", "alt_text", "image", "image_url", "role", "gallery_groups", "order", "is_active"]
    filter_horizontal = ["gallery_groups"]

    @admin.display(description="Gallery services")
    def mapped_service_groups(self, obj):
        return ", ".join(obj.gallery_groups.order_by("order", "pk").values_list("title", flat=True))

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "gallery_groups":
            kwargs["queryset"] = ServiceGroup.objects.filter(is_active=True).order_by("order", "pk")
        return super().formfield_for_manytomany(db_field, request, **kwargs)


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
