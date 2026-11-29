from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .forms import BookingForm, QuoteForm, SubscribeForm
from .ratelimit import rate_limit
from .services import create_quote, notify_team, unavailable_dates


def invalid(form):
    return JsonResponse({"ok": False, "errors": {k: [str(m) for m in v] for k, v in form.errors.items()}},
                        status=400)


@require_POST
@rate_limit("booking")
def book(request):
    form = BookingForm(request.POST)
    # Validate and create inside one database transaction; the unique constraint
    # remains the final guard against two bookings confirmed for one date.
    with transaction.atomic():
        if not form.is_valid():
            return invalid(form)
        booking = form.save()
    notify_team("booking request", booking, f"{settings.ADMIN_URL}bookings/booking/{booking.pk}/change/")
    return JsonResponse({"ok": True, "reference": booking.reference, "name": booking.full_name,
                         "event_type": booking.event_type.name,
                         "event_date": booking.event_date.isoformat()}, status=201)


@require_POST
@rate_limit("quote")
def quote(request):
    form = QuoteForm(request.POST)
    if not form.is_valid():
        return invalid(form)
    obj = create_quote(form)
    notify_team("quote request", obj, f"{settings.ADMIN_URL}bookings/quoterequest/{obj.pk}/change/")
    return JsonResponse({"ok": True, "reference": obj.reference, "name": obj.full_name,
                         "region": obj.region.name, "guests": obj.guests, "total": obj.total_usd,
                         "per_guest": f"{obj.total_usd / obj.guests:.2f}",
                         "roles": [str(line) for line in obj.lines.all()]}, status=201)


@require_POST
@rate_limit("subscribe")
def subscribe(request):
    form = SubscribeForm(request.POST)
    if not form.is_valid():
        return invalid(form)
    form.save()
    return JsonResponse({"ok": True}, status=201)


@require_GET
@never_cache
def availability(request):
    return JsonResponse({"unavailable": unavailable_dates()})
