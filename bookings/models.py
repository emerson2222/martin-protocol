import secrets

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _code(prefix):
    suffix = "".join(secrets.choice(ALPHABET) for _ in range(8))
    return f"{prefix}-{timezone.localdate().year}-{suffix}"


def booking_reference():
    return _code("MP")


def quote_reference():
    return _code("MP-Q")


class Option(models.Model):
    name = models.CharField(max_length=80, unique=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        abstract = True
        ordering = ["order", "pk"]

    def __str__(self):
        return self.name


class EventType(Option):
    pass


class Region(Option):
    pass


class StaffRole(Option):
    code = models.SlugField(max_length=100, unique=True, blank=True, editable=False)
    hourly_rate = models.PositiveIntegerField("Hourly rate per person (RWF)",
                                              validators=[MaxValueValidator(10000000)])
    default_staff = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(100)])
    default_hours = models.PositiveSmallIntegerField(default=5, validators=[MinValueValidator(2), MaxValueValidator(24)])
    selected_by_default = models.BooleanField(default=False)
    tooltip = models.CharField(max_length=200, blank=True)

    class Meta(Option.Meta):
        verbose_name = "Staff position & rate"

    def save(self, *args, **kwargs):
        if not self.code:
            base = slugify(self.name)[:100] or "role"
            self.code = base
            suffix = 2
            while type(self).objects.filter(code=self.code).exclude(pk=self.pk).exists():
                marker = f"-{suffix}"
                self.code = f"{base[:100 - len(marker)]}{marker}"
                suffix += 1
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"code"}
        super().save(*args, **kwargs)


class BlockedDate(models.Model):
    date = models.DateField(unique=True)
    reason = models.CharField(max_length=150, blank=True, help_text="Private. Never shown to visitors.")

    class Meta:
        ordering = ["date"]
        verbose_name = "Unavailable date"

    def __str__(self):
        return str(self.date)


class Booking(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        CONFIRMED = "confirmed", "Confirmed (blocks the date)"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    reference = models.CharField(max_length=24, unique=True, default=booking_reference, editable=False)
    full_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=30)
    email = models.EmailField()
    event_type = models.ForeignKey(EventType, on_delete=models.PROTECT, null=True, blank=True)
    service_requested = models.CharField(max_length=120, blank=True)
    event_date = models.DateField(db_index=True)
    guests = models.PositiveIntegerField(validators=[MinValueValidator(10), MaxValueValidator(20000)])
    notes = models.TextField(blank=True, max_length=2000)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.NEW, db_index=True)
    internal_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(
            fields=["event_date"], condition=Q(status="confirmed"), name="one_confirmed_booking_per_date",
            violation_error_message="Another booking is already confirmed on this date.")]

    def __str__(self):
        return f"{self.reference} — {self.full_name}"

    def clean(self):
        if (self.status == self.Status.CONFIRMED and self.event_date
                and BlockedDate.objects.filter(date=self.event_date).exists()):
            raise ValidationError("This date is marked unavailable. Remove that block first.")


class QuoteRequest(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        ACCEPTED = "accepted", "Accepted"
        CLOSED = "closed", "Closed"

    reference = models.CharField(max_length=24, unique=True, default=quote_reference, editable=False)
    full_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    notes = models.TextField(blank=True, max_length=2000)
    start_date = models.DateField()
    days = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(14)])
    region = models.ForeignKey(Region, on_delete=models.PROTECT)
    guests = models.PositiveIntegerField(validators=[MinValueValidator(1), MaxValueValidator(50000)])
    occasion = models.CharField(max_length=80, blank=True)
    total_usd = models.PositiveIntegerField("Legacy estimate (USD)", default=0, editable=False)
    total_rwf = models.PositiveIntegerField("Estimate (RWF)", default=0, editable=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.NEW, db_index=True)
    internal_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference} — {self.full_name}"


class QuoteLine(models.Model):
    """Copies name and rate so old quotes don't change when prices do."""
    quote = models.ForeignKey(QuoteRequest, on_delete=models.CASCADE, related_name="lines")
    role_name = models.CharField(max_length=80)
    hourly_rate = models.PositiveIntegerField("Legacy hourly rate (USD)", default=0)
    hourly_rate_rwf = models.PositiveIntegerField("Hourly rate (RWF)", default=0)
    staff = models.PositiveSmallIntegerField()
    hours = models.PositiveSmallIntegerField()

    def __str__(self):
        return f"{self.staff}× {self.role_name} ({self.hours}h)"


class Subscriber(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Newsletter subscriber"

    def __str__(self):
        return self.email
