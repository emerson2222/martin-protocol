from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models


def validate_image_size(file):
    if file.size > settings.MAX_IMAGE_UPLOAD_BYTES:
        raise ValidationError("Image must be 5 MB or smaller.")


# No SVG uploads: SVG files can carry scripts.
IMAGE_VALIDATORS = [FileExtensionValidator(["jpg", "jpeg", "png", "webp"]), validate_image_size]


class SiteSettings(models.Model):
    """A single row holding contact details, SEO fields and main page text."""
    brand_name = models.CharField(max_length=80, default="Martin Protocol")
    seo_title = models.CharField("SEO title", max_length=70)
    seo_description = models.CharField("SEO description", max_length=170)
    share_image_url = models.URLField("Social sharing image URL", blank=True, max_length=500)
    google_site_verification = models.CharField(max_length=100, blank=True)
    hero_text = models.TextField()
    about_text = models.TextField(help_text="Leave a blank line between paragraphs.")
    services_intro = models.TextField()
    why_intro = models.TextField()
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    location = models.CharField(max_length=100)
    x_url = models.URLField("X (Twitter) link", blank=True)
    linkedin_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)

    class Meta:
        verbose_name = verbose_name_plural = "Site settings"

    def __str__(self):
        return "Site settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        return cls.objects.get(pk=1)

    @property
    def phone_link(self):
        return "".join(c for c in self.phone if c.isdigit() or c == "+")

    @property
    def phone_is_placeholder(self):
        return "000 000" in self.phone


class Ordered(models.Model):
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField("Show on website", default=True)

    class Meta:
        abstract = True
        ordering = ["order", "pk"]


class ImageMixin(models.Model):
    image = models.ImageField(upload_to="site/", blank=True, validators=IMAGE_VALIDATORS,
                              help_text="An uploaded image is used instead of the URL.")
    image_url = models.URLField(blank=True, max_length=500)

    class Meta:
        abstract = True

    @property
    def src(self):
        return self.image.url if self.image else self.image_url

    def clean(self):
        if not self.image and not self.image_url:
            raise ValidationError("Upload an image or give an image URL.")


class HeroImage(Ordered, ImageMixin):
    alt_text = models.CharField(max_length=160, help_text="Describe the photo (used by search engines).")

    class Meta(Ordered.Meta):
        verbose_name = "Hero photo"

    def __str__(self):
        return self.alt_text


class GalleryImage(Ordered, ImageMixin):
    alt_text = models.CharField(max_length=160)
    service_group = models.ForeignKey(
        "ServiceGroup", null=True, blank=True, on_delete=models.SET_NULL, related_name="gallery_images",
        help_text="Choose the service row where this photo should appear.",
    )
    class Meta(Ordered.Meta):
        verbose_name = "Gallery photo"

    def __str__(self):
        return self.alt_text


class Partner(Ordered):
    name = models.CharField(max_length=100)
    logo = models.ImageField(upload_to="partners/", blank=True, validators=IMAGE_VALIDATORS)
    logo_url = models.URLField(blank=True)
    # The lettering used when there is no logo image (matches the original design).
    text_style = models.PositiveSmallIntegerField("Name lettering style", default=1, choices=[
        (1, "Serif, wide spacing"), (2, "Serif, large"), (3, "Serif"), (4, "Sans, extra bold"),
        (5, "Sans, small capitals"), (6, "Sans, wide capitals")])

    class Meta(Ordered.Meta):
        verbose_name = "Trusted-by partner"

    def __str__(self):
        return self.name

    @property
    def src(self):
        return self.logo.url if self.logo else self.logo_url


class OccasionCard(Ordered, ImageMixin):
    title = models.CharField(max_length=60)
    alt_text = models.CharField(max_length=160)
    event_type = models.OneToOneField(
        "bookings.EventType", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="homepage_card", help_text="The booking event type represented by this card.",
    )
    gallery_group = models.ForeignKey(
        "ServiceGroup", null=True, blank=True, on_delete=models.SET_NULL, related_name="occasion_cards",
        help_text="Optional gallery row opened when visitors select this card.",
    )
    is_general = models.BooleanField(default=False, help_text="Keep this as the fixed All Occasions card.")

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if self.event_type_id:
            self.title = self.event_type.name
        elif self.is_general:
            self.title = "All Occasions"
        super().save(*args, **kwargs)


class Stat(Ordered):
    value = models.CharField(max_length=30)
    label = models.CharField(max_length=100)

    class Meta(Ordered.Meta):
        verbose_name = "About statistic"

    def __str__(self):
        return f"{self.value} — {self.label}"


class ServiceGroup(Ordered):
    title = models.CharField(max_length=80)
    description = models.TextField(blank=True, default="")
    column = models.PositiveSmallIntegerField(default=1, choices=[
        (1, "First"), (2, "Second"), (3, "Third"), (4, "Fourth"),
    ])
    default_role = models.ForeignKey(
        "bookings.StaffRole", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="default_service_groups", help_text="Default staff position for services in this category.",
    )

    def __str__(self):
        return self.title


class Service(Ordered):
    group = models.ForeignKey(ServiceGroup, on_delete=models.CASCADE, related_name="services")
    name = models.CharField(max_length=100)
    role = models.ForeignKey("bookings.StaffRole", null=True, blank=True, on_delete=models.SET_NULL)
    occasion = models.CharField(max_length=80, blank=True, help_text="Optional badge in the quote popup.")
    card_title = models.CharField(
        max_length=40, blank=True, help_text="Short label shown on the website service card."
    )
    card_image = models.ForeignKey(
        "GalleryImage", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="service_cards", help_text="Gallery image selected for this service card.",
    )

    class Meta(Ordered.Meta):
        constraints = [models.UniqueConstraint(
            fields=("group", "name"), name="unique_service_name_per_group",
            violation_error_message="This service already exists in that category.",
        )]

    @property
    def effective_role(self):
        """Use a service exception when set; otherwise inherit the category's default role."""
        return self.role or self.group.default_role

    def __str__(self):
        return self.name

    def clean(self):
        if self.card_image_id:
            if not self.card_title.strip():
                raise ValidationError({"card_title": "Add a short card label before choosing a photo."})
            if self.card_image.service_group_id != self.group_id:
                raise ValidationError({"card_image": "Choose a photo from this service category's gallery."})


class WhyTile(Ordered, ImageMixin):
    TEXT, PHOTO = "text", "photo"
    ICONS = [("shield", "Shield"), ("clock", "Clock"), ("sparkle", "Sparkle"), ("clipboard", "Clipboard")]
    kind = models.CharField(max_length=5, choices=[(TEXT, "Text card"), (PHOTO, "Photo")])
    title = models.CharField(max_length=80, blank=True)
    text = models.TextField(blank=True)
    icon = models.CharField(max_length=10, choices=ICONS, blank=True)
    alt_text = models.CharField(max_length=160, blank=True)

    class Meta(Ordered.Meta):
        verbose_name = "'Why choose us' tile"

    def __str__(self):
        return self.title or self.alt_text

    def clean(self):
        if self.kind == self.PHOTO:
            super().clean()
            if not self.alt_text:
                raise ValidationError({"alt_text": "Describe the photo."})
        elif not (self.title and self.text):
            raise ValidationError("A text card needs a title and text.")
