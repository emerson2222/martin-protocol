from django import forms
from django.contrib.auth.forms import AuthenticationForm

from bookings.models import Booking, QuoteRequest


CONTROL = (
    "w-full rounded-[8px] border border-slate-300 bg-white px-3.5 py-2.5 text-[14px] "
    "text-navy placeholder:text-slate-400 focus:border-gold focus:outline-none focus:ring-2 focus:ring-gold/20"
)


class StyledFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            current = field.widget.attrs.get("class", "")
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = f"{current} mt-1 h-4 w-4 rounded border-slate-300 accent-gold".strip()
            elif isinstance(field.widget, forms.SelectMultiple):
                field.widget.attrs["class"] = f"{current} {CONTROL} min-h-28".strip()
            else:
                field.widget.attrs["class"] = f"{current} {CONTROL}".strip()
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs.setdefault("rows", 4)


class StyledModelForm(StyledFormMixin, forms.ModelForm):
    pass


class PortalAuthenticationForm(StyledFormMixin, AuthenticationForm):
    username = forms.CharField(label="Staff username", widget=forms.TextInput(attrs={"autocomplete": "username"}))
    password = forms.CharField(label="Password", strip=False,
                               widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_staff:
            raise forms.ValidationError("This sign-in is for authorized staff accounts only.", code="staff_only")


class BookingCreateForm(StyledFormMixin, forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from bookings.models import EventType
        self.fields["event_type"].queryset = EventType.objects.filter(is_active=True).order_by("order", "pk")

    class Meta:
        model = Booking
        fields = ["full_name", "phone", "email", "event_type", "service_requested", "event_date", "guests", "notes"]
        widgets = {"event_date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 3})}


class BookingUpdateForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Booking
        fields = ["status", "internal_notes"]
        widgets = {"internal_notes": forms.Textarea(attrs={"rows": 4})}


class QuoteUpdateForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = QuoteRequest
        fields = ["status", "internal_notes"]
        widgets = {"internal_notes": forms.Textarea(attrs={"rows": 4})}


class BlockedDateForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        from bookings.models import BlockedDate
        model = BlockedDate
        fields = ["date", "reason"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"}), "reason": forms.TextInput()}
