import json
import re

from django import forms
from django.utils import timezone

from .models import Booking, EventType, QuoteRequest, Region, StaffRole, Subscriber
from .services import is_date_available

PHONE_RE = re.compile(r"^\+?[0-9 ()\-.]{7,30}$")


class HoneypotMixin(forms.Form):
    # Hidden from people; automated spam bots tend to fill it in.
    website_url = forms.CharField(required=False, max_length=200)

    def clean_website_url(self):
        if self.cleaned_data.get("website_url"):
            raise forms.ValidationError("Your submission could not be accepted.")
        return ""


class NotesField(forms.CharField):
    """Browsers send new lines as two characters but count them as one."""
    def to_python(self, value):
        return super().to_python(value).replace("\r\n", "\n")


def notes_field():
    return NotesField(required=False, max_length=2000)


class PhoneMixin:
    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        if not PHONE_RE.match(phone) or sum(c.isdigit() for c in phone) < 7:
            raise forms.ValidationError("Enter a valid phone number.")
        return phone


def future_date(day):
    today = timezone.localdate()
    if day < today:
        raise forms.ValidationError("Choose today or a future date.")
    if day.year > today.year + 3:
        raise forms.ValidationError("Choose a date within the next three years.")
    return day


class BookingForm(PhoneMixin, HoneypotMixin, forms.ModelForm):
    notes = notes_field()
    event_type = forms.ModelChoiceField(queryset=EventType.objects.filter(is_active=True))

    class Meta:
        model = Booking
        # Explicit list: visitors can never set status, reference or internal notes.
        fields = ["full_name", "phone", "email", "event_type", "event_date", "guests", "notes"]

    def clean_event_date(self):
        day = future_date(self.cleaned_data["event_date"])
        if not is_date_available(day):
            raise forms.ValidationError("That date is already booked. Please choose another date.")
        return day


class QuoteForm(PhoneMixin, HoneypotMixin, forms.ModelForm):
    notes = notes_field()
    region = forms.ModelChoiceField(queryset=Region.objects.filter(is_active=True), to_field_name="name")
    days = forms.IntegerField(min_value=1, max_value=14)
    positions = forms.CharField(max_length=3000)

    class Meta:
        model = QuoteRequest
        fields = ["full_name", "email", "phone", "notes", "start_date", "days", "region", "guests", "occasion"]

    def clean_start_date(self):
        return future_date(self.cleaned_data["start_date"])

    def clean_positions(self):
        error = forms.ValidationError("Please check the selected protocol positions.")
        try:
            items = json.loads(self.cleaned_data["positions"])
        except (ValueError, RecursionError):
            raise error
        if not isinstance(items, list) or not 1 <= len(items) <= 20:
            raise error
        roles = {r.pk: r for r in StaffRole.objects.filter(is_active=True)}
        result, seen = [], set()
        for item in items:
            if not isinstance(item, dict):
                raise error
            pk, staff, hours = item.get("id"), item.get("staff"), item.get("hours")
            if any(type(v) is not int for v in (pk, staff, hours)):
                raise error
            if pk not in roles or pk in seen or not 1 <= staff <= 100 or not 2 <= hours <= 24:
                raise error
            seen.add(pk)
            result.append((roles[pk], staff, hours))
        return result


class SubscribeForm(HoneypotMixin):
    name = forms.CharField(max_length=100)
    email = forms.EmailField()

    def save(self):
        # Same response for new and existing addresses, so the list can't be probed.
        # An unsubscribed address is not silently re-activated by a stranger.
        Subscriber.objects.get_or_create(
            email=self.cleaned_data["email"].lower(), defaults={"name": self.cleaned_data["name"]})
