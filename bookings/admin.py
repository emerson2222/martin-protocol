import csv

from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpResponse

from .models import BlockedDate, Booking, EventType, QuoteLine, QuoteRequest, Region, StaffRole, Subscriber


def safe_cell(value):
    """Stop spreadsheet programs treating visitor text as a formula."""
    text = str(value)
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r")) else text


def export_csv(filename, fields, queryset):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
    writer = csv.writer(response)
    writer.writerow(fields)
    for obj in queryset:
        writer.writerow([safe_cell(getattr(obj, f)) for f in fields])
    return response


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ["reference", "full_name", "service_requested", "event_date", "guests", "status", "created_at"]
    list_filter = ["status", "event_type", "event_date"]
    search_fields = ["reference", "full_name", "email", "phone"]
    date_hierarchy = "event_date"
    list_select_related = ["event_type"]
    readonly_fields = ["reference", "created_at", "updated_at"]
    actions = ["confirm", "mark_contacted", "cancel", "export"]

    @admin.action(description="Confirm selected (blocks their dates)", permissions=["change"])
    def confirm(self, request, queryset):
        done = 0
        for booking in queryset:
            try:
                with transaction.atomic():
                    booking.status = Booking.Status.CONFIRMED
                    booking.full_clean()
                    booking.save(update_fields=["status", "updated_at"])
                    self.log_change(request, booking, "Confirmed")
                done += 1
            except ValidationError as exc:
                self.message_user(request, f"{booking.reference}: {' '.join(exc.messages)}", messages.ERROR)
        if done:
            self.message_user(request, f"{done} booking(s) confirmed.", messages.SUCCESS)

    def _set_status(self, request, queryset, status):
        for booking in queryset:
            booking.status = status
            booking.save(update_fields=["status", "updated_at"])
            self.log_change(request, booking, f"Status: {status.label}")

    @admin.action(description="Mark as contacted", permissions=["change"])
    def mark_contacted(self, request, queryset):
        # Only new requests: this must never reopen a confirmed date or revive a closed booking.
        self._set_status(request, queryset.filter(status=Booking.Status.NEW), Booking.Status.CONTACTED)

    @admin.action(description="Cancel selected (frees their dates)", permissions=["change"])
    def cancel(self, request, queryset):
        self._set_status(request, queryset, Booking.Status.CANCELLED)

    @admin.action(description="Export to CSV", permissions=["export"])
    def export(self, request, queryset):
        return export_csv("bookings", ["reference", "status", "full_name", "email", "phone",
                                       "service_requested", "event_type",
                                       "event_date", "guests", "notes", "created_at"], queryset)

    def has_export_permission(self, request):
        return request.user.has_perm("bookings.change_booking")


class QuoteLineInline(admin.TabularInline):
    model = QuoteLine
    fields = readonly_fields = ["role_name", "staff", "hours", "hourly_rate_rwf"]
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(QuoteRequest)
class QuoteRequestAdmin(admin.ModelAdmin):
    list_display = ["reference", "full_name", "start_date", "region", "guests", "total_rwf", "status", "created_at"]
    list_filter = ["status", "region", "start_date"]
    search_fields = ["reference", "full_name", "email", "phone"]
    list_select_related = ["region"]
    fields = ["reference", "full_name", "email", "phone", "notes", "start_date", "days",
              "region", "guests", "occasion", "total_rwf", "status", "internal_notes", "created_at"]
    readonly_fields = ["reference", "total_rwf", "created_at"]
    inlines = [QuoteLineInline]
    actions = ["export"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Export to CSV", permissions=["change"])
    def export(self, request, queryset):
        return export_csv("quotes", ["reference", "status", "full_name", "email", "phone", "start_date",
                                     "days", "region", "guests", "total_rwf", "notes", "created_at"], queryset)


@admin.register(Subscriber)
class SubscriberAdmin(admin.ModelAdmin):
    list_display = ["email", "name", "is_active", "created_at"]
    list_filter = ["is_active"]
    search_fields = ["email", "name"]
    actions = ["export"]

    @admin.action(description="Export to CSV", permissions=["change"])
    def export(self, request, queryset):
        return export_csv("subscribers", ["email", "name", "is_active", "created_at"], queryset)


@admin.register(BlockedDate)
class BlockedDateAdmin(admin.ModelAdmin):
    list_display = ["date", "reason"]
    date_hierarchy = "date"


class OptionAdmin(admin.ModelAdmin):
    list_display = ["name", "order", "is_active"]
    list_editable = ["order", "is_active"]


admin.site.register(EventType, OptionAdmin)
admin.site.register(Region, OptionAdmin)


@admin.register(StaffRole)
class StaffRoleAdmin(OptionAdmin):
    list_display = ["name", "hourly_rate", "default_staff", "default_hours", "order", "is_active"]
    list_editable = ["hourly_rate", "order", "is_active"]
    readonly_fields = ["code"]
