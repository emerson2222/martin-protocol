"""Business rules shared by pages, forms and admin."""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import BlockedDate, Booking, QuoteLine

logger = logging.getLogger(__name__)


def unavailable_dates():
    today = timezone.localdate()
    blocked = BlockedDate.objects.filter(date__gte=today).values_list("date", flat=True)
    confirmed = Booking.objects.filter(
        status=Booking.Status.CONFIRMED, event_date__gte=today).values_list("event_date", flat=True)
    return sorted({d.isoformat() for d in [*blocked, *confirmed]})


def is_date_available(day):
    return not (BlockedDate.objects.filter(date=day).exists()
                or Booking.objects.filter(event_date=day, status=Booking.Status.CONFIRMED).exists())


@transaction.atomic
def create_quote(form):
    """Prices are always calculated here; totals sent by the browser are ignored."""
    quote = form.save(commit=False)
    quote.days = form.cleaned_data["days"]
    lines = form.cleaned_data["positions"]
    quote.total_rwf = sum(r.hourly_rate * staff * hours for r, staff, hours in lines) * quote.days
    quote.save()
    QuoteLine.objects.bulk_create([
        QuoteLine(
            quote=quote, role_name=r.name, hourly_rate=0,
            hourly_rate_rwf=r.hourly_rate, staff=staff, hours=hours,
        )
        for r, staff, hours in lines])
    return quote


def notify_team(kind, obj, admin_path):
    """Email the team. A mail failure never loses a request: it's already saved."""
    if not settings.NOTIFY_EMAILS:
        return
    try:
        send_mail(
            f"New {kind}: {obj.reference}",
            f"A new {kind} was received.\n\nOpen it in the admin:\n{settings.SITE_URL}/{admin_path}\n",
            settings.DEFAULT_FROM_EMAIL, settings.NOTIFY_EMAILS)
    except Exception:
        logger.exception("Could not send notification for %s", obj.reference)
