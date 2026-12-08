import csv
import json
from io import BytesIO
from functools import wraps

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import FieldDoesNotExist, PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, models, transaction
from django.db.models import Count, Max, Q
from django.forms import modelform_factory
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe
from openpyxl import Workbook

from bookings.models import BlockedDate, Booking, EventType, QuoteRequest, Region, StaffRole
from website.models import (GalleryImage, HeroImage, OccasionCard, Partner, Service, ServiceGroup,
                            SiteSettings, Stat, WhyTile)

from .forms import (BlockedDateForm, BookingCreateForm, BookingUpdateForm, PortalAuthenticationForm,
                    QuoteUpdateForm, StyledModelForm)


def portal_login_required(view):
    @login_required(login_url="portal:login")
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied("Staff access is required.")
        return view(request, *args, **kwargs)
    return wrapped


def permission_required(permission):
    def decorator(view):
        @portal_login_required
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_superuser and not request.user.has_perm(permission):
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapped
    return decorator


def has_permission(user, permission):
    return user.is_superuser or user.has_perm(permission)


def any_permission(user, *permissions):
    return user.is_superuser or any(user.has_perm(permission) for permission in permissions)


def render_portal(request, template, context=None):
    context = context or {}
    user = request.user
    context.update({
        "portal_user_name": user.get_full_name() or user.get_username(),
        "can_bookings": has_permission(user, "bookings.view_booking"),
        "can_quotes": has_permission(user, "bookings.view_quoterequest"),
        "can_inbox": any_permission(user, "bookings.view_booking", "bookings.view_quoterequest"),
        "can_clients": any_permission(user, "bookings.view_booking", "bookings.view_quoterequest"),
        "can_services": has_permission(user, "website.view_servicegroup"),
        "can_content": any_permission(user, "website.view_sitesettings", "website.view_galleryimage",
                                       "website.view_heroimage", "website.view_occasioncard",
                                       "website.view_partner", "website.view_stat", "website.view_whytile",
                                       "bookings.add_staffrole", "bookings.change_staffrole",
                                       "bookings.add_region", "bookings.change_region"),
        "can_reports": any_permission(user, "bookings.view_booking", "bookings.view_quoterequest"),
        "can_settings": has_permission(user, "website.change_sitesettings"),
        "can_blocked_dates": any_permission(user, "bookings.view_blockeddate", "bookings.add_blockeddate",
                                              "bookings.delete_blockeddate"),
        "new_bookings_count": Booking.objects.filter(status=Booking.Status.NEW).count()
            if has_permission(user, "bookings.view_booking") else 0,
        "new_quotes_count": QuoteRequest.objects.filter(status=QuoteRequest.Status.NEW).count()
            if has_permission(user, "bookings.view_quoterequest") else 0,
        "portal_section": context.get("portal_section", "overview"),
    })
    return render(request, template, context)


def _delete_confirmation(request, *, object_label, confirmation_text, impact_text, delete_url,
                         cancel_url, target_id, portal_section):
    context = {
        "object_label": object_label,
        "confirmation_text": confirmation_text,
        "impact_text": impact_text,
        "delete_url": delete_url,
        "cancel_url": cancel_url,
        "target_id": target_id,
        "is_htmx": request.headers.get("HX-Request") == "true",
    }
    if context["is_htmx"]:
        return render(request, "portal/partials/delete_confirm_dialog.html", context)
    return render_portal(request, "portal/confirm_delete.html", {
        **context, "page_title": "Confirm deletion", "portal_section": portal_section,
    })


def _delete_success(request, *, target_id, message, return_url):
    if request.headers.get("HX-Request") == "true":
        response = HttpResponse("")
        response["HX-Trigger"] = json.dumps({
            "portalRecordDeleted": {"id": target_id, "message": message},
        }, separators=(",", ":"))
        return response
    messages.success(request, message)
    return redirect(return_url)


class PortalLoginView(LoginView):
    template_name = "portal/login.html"
    authentication_form = PortalAuthenticationForm
    redirect_authenticated_user = True
    next_page = "portal:dashboard"


def can_enter_portal(user):
    return user.is_staff and any_permission(
        user, "bookings.view_booking", "bookings.view_quoterequest", "website.view_sitesettings",
        "website.view_galleryimage", "website.view_heroimage", "website.view_occasioncard",
        "website.view_partner", "website.view_stat", "website.view_whytile",
        "website.view_servicegroup", "bookings.view_eventtype", "bookings.view_blockeddate",
        "bookings.view_staffrole", "bookings.view_region")


@portal_login_required
@require_safe
def dashboard(request):
    if not can_enter_portal(request.user):
        raise PermissionDenied
    can_bookings = has_permission(request.user, "bookings.view_booking")
    can_quotes = has_permission(request.user, "bookings.view_quoterequest")
    bookings = list(Booking.objects.select_related("event_type")[:5]) if can_bookings else []
    inbox = []
    if can_bookings:
        for obj in Booking.objects.filter(status__in=[Booking.Status.NEW, Booking.Status.CONTACTED]).order_by("-created_at")[:6]:
            inbox.append({"name": obj.full_name, "contact": f"{obj.email} · {obj.phone}",
                          "summary": obj.service_requested or "Booking request", "received": obj.created_at,
                          "status": obj.get_status_display(), "key": obj.status,
                          "url": reverse("portal:booking_detail", args=[obj.pk]), "kind": "Booking"})
    if can_quotes:
        for obj in QuoteRequest.objects.filter(status__in=[QuoteRequest.Status.NEW, QuoteRequest.Status.CONTACTED]).order_by("-created_at")[:6]:
            inbox.append({"name": obj.full_name, "contact": f"{obj.email} · {obj.phone}",
                          "summary": obj.occasion or "Staffing quote request", "received": obj.created_at,
                          "status": obj.get_status_display(), "key": obj.status,
                          "url": reverse("portal:quote_detail", args=[obj.pk]), "kind": "Team plan"})
    inbox.sort(key=lambda item: item["received"], reverse=True)
    context = {
        "portal_section": "overview",
        "page_title": "Overview",
        "page_subtitle": "A clear view of new requests, upcoming events, and website content.",
        "bookings": bookings,
        "inbox": inbox[:5],
        "new_bookings": Booking.objects.filter(status=Booking.Status.NEW).count() if can_bookings else 0,
        "new_quotes": QuoteRequest.objects.filter(status=QuoteRequest.Status.NEW).count() if can_quotes else 0,
        "open_requests": (
            Booking.objects.filter(status__in=[Booking.Status.NEW, Booking.Status.CONTACTED]).count()
            if can_bookings else 0
        ) + (
            QuoteRequest.objects.filter(status__in=[QuoteRequest.Status.NEW, QuoteRequest.Status.CONTACTED]).count()
            if can_quotes else 0
        ),
        "active_services": Service.objects.filter(is_active=True, group__is_active=True).count()
            if has_permission(request.user, "website.view_servicegroup") else 0,
        "photos": GalleryImage.objects.filter(is_active=True).count()
            if has_permission(request.user, "website.view_galleryimage") else 0,
        "can_add_booking": has_permission(request.user, "bookings.add_booking"),
        "can_add_service": has_permission(request.user, "website.add_service"),
        "can_add_photo": has_permission(request.user, "website.add_galleryimage"),
    }
    return render_portal(request, "portal/dashboard.html", context)


def _queryset_search(qs, search_fields, term):
    if not term:
        return qs
    predicate = Q()
    for field in search_fields:
        predicate |= Q(**{f"{field}__icontains": term})
    return qs.filter(predicate)


@permission_required("bookings.view_booking")
def bookings_list(request):
    qs = Booking.objects.select_related("event_type").all()
    term = request.GET.get("q", "").strip()[:100]
    status = request.GET.get("status", "")
    qs = _queryset_search(qs, ("reference", "full_name", "email", "phone", "service_requested"), term)
    if status in Booking.Status.values:
        qs = qs.filter(status=status)
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    can_delete = has_permission(request.user, "bookings.delete_booking")
    rows = [{"cells": [obj.reference, obj.full_name, obj.service_requested or "—", obj.event_date,
                       obj.get_status_display()], "status_key": obj.status,
              "url": reverse("portal:booking_detail", args=[obj.pk]),
              "delete_url": reverse("portal:booking_delete", args=[obj.pk]) if can_delete else None,
              "target_id": f"booking-{obj.pk}"} for obj in page.object_list]
    return render_portal(request, "portal/list.html", {
        "portal_section": "bookings", "page_title": "Booking Requests",
        "page_subtitle": "Review booking requests, client contacts, event dates and notes.",
        "columns": ["Reference", "Client", "Service requested", "Event date", "Status"], "rows": rows,
        "page_obj": page, "search_term": term, "status_choices": Booking.Status.choices,
        "selected_status": status, "add_url": reverse("portal:booking_add")
            if has_permission(request.user, "bookings.add_booking") else None,
        "add_label": "Add booking", "export_url": reverse("portal:export_excel", args=["bookings"]),
    })


@permission_required("bookings.add_booking")
@require_http_methods(["GET", "POST"])
def booking_add(request):
    form = BookingCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        booking = form.save(commit=False)
        booking.status = Booking.Status.NEW
        try:
            booking.full_clean()
            booking.save()
        except (IntegrityError, ValueError) as exc:
            form.add_error(None, "This booking could not be saved. Check the event date and its availability.")
        else:
            messages.success(request, f"Booking {booking.reference} was added to the review queue.")
            return redirect("portal:booking_detail", pk=booking.pk)
    return render_portal(request, "portal/form.html", {
        "portal_section": "bookings", "page_title": "Add a booking",
        "page_subtitle": "Enter the details you received. New entries start in the review queue.",
        "form": form, "cancel_url": reverse("portal:bookings"), "submit_label": "Save booking",
    })


@permission_required("bookings.view_booking")
@require_http_methods(["GET", "POST"])
def booking_detail(request, pk):
    obj = get_object_or_404(Booking.objects.select_related("event_type"), pk=pk)
    can_edit = has_permission(request.user, "bookings.change_booking")
    form = BookingUpdateForm(request.POST or None, instance=obj) if can_edit else None
    if request.method == "POST":
        if not can_edit:
            raise PermissionDenied
        if form.is_valid():
            try:
                with transaction.atomic():
                    form.save()
            except IntegrityError:
                form.add_error("status", "Another booking is already confirmed for this date.")
            else:
                messages.success(request, f"Booking {obj.reference} was updated.")
                return redirect("portal:booking_detail", pk=obj.pk)
    return render_portal(request, "portal/booking_detail.html", {
        "portal_section": "bookings", "page_title": obj.reference,
        "page_subtitle": "Booking record and client-supplied event details.", "booking": obj,
        "form": form, "can_edit": can_edit, "cancel_url": reverse("portal:bookings"),
    })


@permission_required("bookings.delete_booking")
@require_http_methods(["GET", "POST"])
def booking_delete(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    delete_url = reverse("portal:booking_delete", args=[booking.pk])
    target_id = f"booking-{booking.pk}"
    if request.method == "POST":
        reference = booking.reference
        booking.delete()
        return _delete_success(request, target_id=target_id,
                               message=f"Booking {reference} was deleted.",
                               return_url=reverse("portal:bookings"))
    return _delete_confirmation(
        request, object_label=f"booking {booking.reference}",
        confirmation_text=f"This permanently removes the booking for {booking.full_name} from the booking list and website enquiries.",
        impact_text="Use this only for a duplicate, test, or request that must be erased. This cannot be undone.",
        delete_url=delete_url, cancel_url=reverse("portal:bookings"), target_id=target_id,
        portal_section="bookings",
    )


@permission_required("bookings.view_quoterequest")
def quotes_list(request):
    qs = QuoteRequest.objects.select_related("region").all()
    term = request.GET.get("q", "").strip()[:100]
    status = request.GET.get("status", "")
    qs = _queryset_search(qs, ("reference", "full_name", "email", "phone", "occasion"), term)
    if status in QuoteRequest.Status.values:
        qs = qs.filter(status=status)
    page = Paginator(qs, 25).get_page(request.GET.get("page"))
    can_delete = has_permission(request.user, "bookings.delete_quoterequest")
    rows = [{"cells": [obj.reference, obj.full_name, obj.occasion or "—", obj.start_date,
                       f"{obj.total_rwf:,} RWF", obj.get_status_display()],
             "status_key": obj.status, "url": reverse("portal:quote_detail", args=[obj.pk]),
             "delete_url": reverse("portal:quote_delete", args=[obj.pk]) if can_delete else None,
             "target_id": f"quote-{obj.pk}"}
            for obj in page.object_list]
    return render_portal(request, "portal/list.html", {
        "portal_section": "orders", "page_title": "Team Planning Requests",
        "page_subtitle": "Review team plans, requested dates, and follow-up status.",
        "columns": ["Reference", "Client", "Event", "Event date", "Team plan total", "Status"], "rows": rows,
        "page_obj": page, "search_term": term, "status_choices": QuoteRequest.Status.choices,
        "selected_status": status, "add_url": None,
        "export_url": reverse("portal:export_excel", args=["team-planning"]),
    })


@permission_required("bookings.view_quoterequest")
@require_http_methods(["GET", "POST"])
def quote_detail(request, pk):
    obj = get_object_or_404(QuoteRequest.objects.select_related("region").prefetch_related("lines"), pk=pk)
    can_edit = has_permission(request.user, "bookings.change_quoterequest")
    form = QuoteUpdateForm(request.POST or None, instance=obj) if can_edit else None
    if request.method == "POST":
        if not can_edit:
            raise PermissionDenied
        if form.is_valid():
            form.save()
            messages.success(request, f"Quote request {obj.reference} was updated.")
            return redirect("portal:quote_detail", pk=obj.pk)
    return render_portal(request, "portal/quote_detail.html", {
        "portal_section": "orders", "page_title": obj.reference,
        "page_subtitle": "Team plan details and requested staff positions.", "quote": obj,
        "form": form, "can_edit": can_edit, "cancel_url": reverse("portal:orders"),
    })


@permission_required("bookings.delete_quoterequest")
@require_http_methods(["GET", "POST"])
def quote_delete(request, pk):
    quote = get_object_or_404(QuoteRequest, pk=pk)
    delete_url = reverse("portal:quote_delete", args=[quote.pk])
    target_id = f"quote-{quote.pk}"
    if request.method == "POST":
        reference = quote.reference
        quote.delete()
        return _delete_success(request, target_id=target_id,
                               message=f"Quote request {reference} was deleted.",
                               return_url=reverse("portal:orders"))
    return _delete_confirmation(
        request, object_label=f"quote request {quote.reference}",
        confirmation_text=f"This permanently removes the quote request for {quote.full_name}.",
        impact_text="All staffing line items attached to this quote will be deleted with it. This cannot be undone.",
        delete_url=delete_url, cancel_url=reverse("portal:orders"), target_id=target_id,
        portal_section="orders",
    )


def _recent_requests(user, term=""):
    rows = []
    can_delete_booking = has_permission(user, "bookings.delete_booking")
    can_delete_quote = has_permission(user, "bookings.delete_quoterequest")
    if has_permission(user, "bookings.view_booking"):
        qs = Booking.objects.filter(status__in=[Booking.Status.NEW, Booking.Status.CONTACTED])
        qs = _queryset_search(qs, ("reference", "full_name", "email", "phone", "service_requested"), term)
        for obj in qs[:100]:
            rows.append({"when": obj.created_at, "cells": ["Booking", obj.reference, obj.full_name,
                          obj.email, obj.service_requested or "Booking request", obj.get_status_display()],
                         "status_key": obj.status, "url": reverse("portal:booking_detail", args=[obj.pk]),
                         "delete_url": reverse("portal:booking_delete", args=[obj.pk]) if can_delete_booking else None,
                         "target_id": f"booking-{obj.pk}"})
    if has_permission(user, "bookings.view_quoterequest"):
        qs = QuoteRequest.objects.filter(status__in=[QuoteRequest.Status.NEW, QuoteRequest.Status.CONTACTED])
        qs = _queryset_search(qs, ("reference", "full_name", "email", "phone", "occasion"), term)
        for obj in qs[:100]:
            rows.append({"when": obj.created_at, "cells": ["Quote", obj.reference, obj.full_name,
                          obj.email, obj.occasion or "Staffing quote request", obj.get_status_display()],
                         "status_key": obj.status, "url": reverse("portal:quote_detail", args=[obj.pk]),
                         "delete_url": reverse("portal:quote_delete", args=[obj.pk]) if can_delete_quote else None,
                         "target_id": f"quote-{obj.pk}"})
    rows.sort(key=lambda row: row["when"], reverse=True)
    return rows


@portal_login_required
def enquiries(request):
    if not any_permission(request.user, "bookings.view_booking", "bookings.view_quoterequest"):
        raise PermissionDenied
    term = request.GET.get("q", "").strip()[:100]
    rows = _recent_requests(request.user, term)
    page = Paginator(rows, 25).get_page(request.GET.get("page"))
    return render_portal(request, "portal/list.html", {
        "portal_section": "enquiries", "page_title": "Website enquiries",
        "page_subtitle": "New and in-progress requests received through the website booking and quote forms.",
        "columns": ["Type", "Reference", "Client", "Email", "Request", "Status"],
        "rows": page.object_list, "page_obj": page, "search_term": term,
        "inbox_note": "This website currently receives enquiries through Booking and Quote Request forms; there is no separate general-contact inbox.",
    })


@portal_login_required
def clients(request):
    if not any_permission(request.user, "bookings.view_booking", "bookings.view_quoterequest"):
        raise PermissionDenied
    data = {}
    if has_permission(request.user, "bookings.view_booking"):
        for obj in Booking.objects.values("full_name", "email", "phone"):
            key = obj["email"].lower()
            row = data.setdefault(key, {"name": obj["full_name"], "email": obj["email"], "phone": obj["phone"], "records": 0})
            row["records"] += 1
    if has_permission(request.user, "bookings.view_quoterequest"):
        for obj in QuoteRequest.objects.values("full_name", "email", "phone"):
            key = obj["email"].lower()
            row = data.setdefault(key, {"name": obj["full_name"], "email": obj["email"], "phone": obj["phone"], "records": 0})
            row["records"] += 1
    term = request.GET.get("q", "").strip().lower()[:100]
    people = [person for person in data.values() if not term or any(term in str(person[field]).lower()
              for field in ("name", "email", "phone"))]
    people.sort(key=lambda person: person["name"].lower())
    return render_portal(request, "portal/clients.html", {
        "portal_section": "clients", "page_title": "Client directory",
        "page_subtitle": "A convenient contact list assembled from real booking and quote records.",
        "clients": people, "search_term": term,
        "export_url": reverse("portal:export_excel", args=["clients"]),
        "directory_note": "Client profiles are summarized from existing requests; the project has no separate client table.",
    })


@permission_required("website.view_servicegroup")
def services(request):
    groups = ServiceGroup.objects.prefetch_related("services").all()
    return render_portal(request, "portal/services.html", {
        "portal_section": "services", "page_title": "Services",
        "page_subtitle": "Manage the service categories and the services shown on the public website.",
        "service_groups": groups,
        "can_add_group": has_permission(request.user, "website.add_servicegroup"),
        "can_add_service": has_permission(request.user, "website.add_service"),
        "can_change_group": has_permission(request.user, "website.change_servicegroup"),
        "can_change_service": has_permission(request.user, "website.change_service"),
        "can_delete_group": has_permission(request.user, "website.delete_servicegroup"),
        "can_delete_service": has_permission(request.user, "website.delete_service"),
        "can_view_roles": has_permission(request.user, "bookings.view_staffrole"),
    })


CONTENT = {
    "event-types": {"title": "Event types & occasion names", "model": EventType,
                     "fields": ["name", "is_active"], "permission_model": "eventtype",
                     "permission_app": "bookings",
                     "hint": "Add or update the event choices used on the website. New items are added to the end automatically."},
    "hero": {"title": "Hero photos", "model": HeroImage,
             "fields": ["alt_text", "image", "image_url", "is_active"],
             "permission_model": "heroimage", "hint": "Use a wide landscape photo for the homepage slideshow."},
    "gallery": {"title": "Gallery photos", "model": GalleryImage,
                "fields": ["alt_text", "image", "image_url", "service_group", "is_active"],
                "permission_model": "galleryimage", "hint": "Choose a service category so the photo appears in the right gallery section."},
    "partners": {"title": "Trusted-by partners", "model": Partner,
                  "fields": ["name", "logo", "logo_url", "text_style", "is_active"],
                  "permission_model": "partner", "hint": "Partner names can be shown as text when no logo is uploaded."},
    "occasions": {"title": "Occasion cards", "model": OccasionCard,
                   "fields": ["event_type", "is_general", "alt_text", "image", "image_url", "gallery_group", "is_active"],
                   "permission_model": "occasioncard", "hint": "Select the booking event type once, then optionally choose one gallery destination. All Occasions is the fixed general card."},
    "stats": {"title": "About statistics", "model": Stat,
              "fields": ["value", "label", "is_active"],
              "permission_model": "stat", "hint": "Short facts displayed in the About section."},
    "why": {"title": "Why choose us tiles", "model": WhyTile,
              "fields": ["kind", "title", "text", "icon", "image", "image_url", "alt_text", "is_active"],
              "permission_model": "whytile", "hint": "Choose a text card or photo tile; the form adjusts to the record type."},
    "staff-roles": {"title": "Staff roles", "model": StaffRole,
                    "fields": ["name", "hourly_rate", "default_staff", "default_hours", "selected_by_default", "tooltip", "is_active"],
                    "permission_model": "staffrole", "permission_app": "bookings",
                    "hint": "Add or update positions used for team planning, such as a barista."},
    "regions": {"title": "Regions", "model": Region, "fields": ["name", "is_active"],
                "permission_model": "region", "permission_app": "bookings",
                "hint": "Manage the locations offered in the team planning form."},
}


def _assign_next_order(obj):
    """Append new ordered records; never disturb an existing item's position."""
    if obj.pk:
        return
    try:
        obj._meta.get_field("order")
    except FieldDoesNotExist:
        return
    current_max = obj.__class__.objects.aggregate(value=Max("order"))["value"]
    obj.order = (current_max if current_max is not None else -1) + 1


def _content_perm(request, action, spec):
    perm = f"{spec.get('permission_app', 'website')}.{action}_{spec['permission_model']}"
    if not has_permission(request.user, perm):
        raise PermissionDenied


def _content_queryset(spec):
    qs = spec["model"].objects.all()
    if spec["model"] is GalleryImage:
        qs = qs.select_related("service_group")
    elif spec["model"] is OccasionCard:
        qs = qs.select_related("event_type", "gallery_group")
    return qs


@portal_login_required
def content_home(request):
    if not any_permission(request.user, "website.view_sitesettings", "website.view_galleryimage",
                          "website.view_heroimage", "website.view_occasioncard", "website.view_partner",
                          "website.view_stat", "website.view_whytile", "website.view_servicegroup",
                          "bookings.add_staffrole", "bookings.change_staffrole",
                          "bookings.add_region", "bookings.change_region"):
        raise PermissionDenied
    sections = []
    for slug, spec in CONTENT.items():
        perm = f"{spec.get('permission_app', 'website')}.view_{spec['permission_model']}"
        if has_permission(request.user, perm):
            sections.append({"title": spec["title"], "url": reverse("portal:content_list", args=[slug]),
                             "count": spec["model"].objects.count(), "hint": spec["hint"]})
    if has_permission(request.user, "website.view_servicegroup"):
        sections.append({"title": "Service categories", "url": reverse("portal:services"),
                         "count": ServiceGroup.objects.count(), "hint": "Categories control where services and gallery photos appear."})
    can_site = has_permission(request.user, "website.change_sitesettings")
    return render_portal(request, "portal/content_home.html", {
        "portal_section": "content", "page_title": "Website content",
        "page_subtitle": "Edit the photos, copy and details that appear on the public Martin Protocol website.",
        "sections": sections, "can_site_settings": can_site,
    })


@portal_login_required
def content_list(request, kind):
    spec = CONTENT.get(kind)
    if not spec:
        raise PermissionDenied
    _content_perm(request, "view", spec)
    term = request.GET.get("q", "").strip()[:100]
    qs = _content_queryset(spec)
    if term:
        search_fields = [field.name for field in spec["model"]._meta.fields
                         if isinstance(field, (models.CharField, models.TextField))]
        qs = _queryset_search(qs, search_fields, term) if search_fields else qs.none()
    page = Paginator(qs, 30).get_page(request.GET.get("page"))
    permission_app = spec.get("permission_app", "website")
    can_delete = has_permission(request.user, f"{permission_app}.delete_{spec['permission_model']}")
    rows = []
    for obj in page.object_list:
        detail = ""
        if isinstance(obj, GalleryImage):
            detail = getattr(obj.service_group, "title", "Unassigned")
        elif isinstance(obj, OccasionCard):
            detail = getattr(obj.gallery_group, "title", "No gallery destination")
        elif isinstance(obj, WhyTile):
            detail = obj.get_kind_display()
        elif isinstance(obj, HeroImage):
            detail = "Homepage slideshow"
        elif isinstance(obj, Partner):
            detail = "Partner"
        elif isinstance(obj, Stat):
            detail = obj.label
        rows.append({"title": str(obj), "detail": detail or "—", "active": obj.is_active,
                     "url": reverse("portal:content_edit", args=[kind, obj.pk]),
                     "delete_url": reverse("portal:content_delete", args=[kind, obj.pk]) if can_delete else None,
                     "target_id": f"content-{kind}-{obj.pk}",
                     "image": getattr(obj, "src", "")})
    return render_portal(request, "portal/content_list.html", {
        "portal_section": "content", "page_title": spec["title"], "page_subtitle": spec["hint"],
        "rows": rows, "page_obj": page, "search_term": term, "kind": kind,
        "add_url": reverse("portal:content_add", args=[kind])
            if has_permission(request.user, f"{permission_app}.add_{spec['permission_model']}") else None,
    })


@portal_login_required
@require_http_methods(["GET", "POST"])
def content_delete(request, kind, pk):
    spec = CONTENT.get(kind)
    if not spec:
        raise PermissionDenied
    _content_perm(request, "delete", spec)
    obj = get_object_or_404(spec["model"], pk=pk)
    delete_url = reverse("portal:content_delete", args=[kind, obj.pk])
    target_id = f"content-{kind}-{obj.pk}"
    if request.method == "POST":
        label = str(obj)
        obj.delete()
        return _delete_success(request, target_id=target_id,
                               message=f"{label} was deleted from {spec['title'].lower()}.",
                               return_url=reverse("portal:content_list", args=[kind]))
    impact_text = "The record will be removed from this website section. This cannot be undone."
    if isinstance(obj, GalleryImage) and obj.service_group_id:
        impact_text += " This photo will no longer appear in its service-category gallery."
    if isinstance(obj, OccasionCard):
        impact_text += " Gallery photos and service categories linked to this card will be preserved."
    return _delete_confirmation(
        request, object_label=spec["title"].rstrip("s").lower(),
        confirmation_text=f"Delete “{obj}” from {spec['title'].lower()}?",
        impact_text=impact_text, delete_url=delete_url,
        cancel_url=reverse("portal:content_list", args=[kind]), target_id=target_id,
        portal_section="content",
    )


@portal_login_required
@require_http_methods(["GET", "POST"])
def content_edit(request, kind, pk=None):
    spec = CONTENT.get(kind)
    if not spec:
        raise PermissionDenied
    action = "change" if pk is not None else "add"
    _content_perm(request, action, spec)
    obj = get_object_or_404(spec["model"], pk=pk) if pk is not None else None
    form_class = modelform_factory(spec["model"], form=StyledModelForm, fields=spec["fields"])
    form = form_class(request.POST or None, request.FILES or None, instance=obj)
    if kind == "gallery":
        form.fields["service_group"].required = True
        form.fields["service_group"].queryset = ServiceGroup.objects.filter(is_active=True).order_by("order", "pk")
    elif kind == "occasions":
        form.fields["event_type"].queryset = EventType.objects.filter(is_active=True).order_by("order", "pk")
        form.fields["gallery_group"].queryset = ServiceGroup.objects.filter(is_active=True).order_by("order", "pk")
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        _assign_next_order(saved)
        saved.save()
        form.save_m2m()
        messages.success(request, f"{spec['title'].rstrip('s')} saved successfully.")
        return redirect("portal:content_list", kind=kind)
    return render_portal(request, "portal/form.html", {
        "portal_section": "content", "page_title": ("Edit " if obj else "Add ") + spec["title"].rstrip("s"),
        "page_subtitle": spec["hint"], "form": form, "cancel_url": reverse("portal:content_list", args=[kind]),
        "submit_label": "Save changes", "current_image": getattr(obj, "src", "") if obj else "",
        "is_multipart": True,
    })


@portal_login_required
def service_form(request, kind, pk=None):
    if kind == "group":
        model, fields, perm_name = ServiceGroup, ["title", "description", "default_role", "is_active"], "servicegroup"
        title = "service category"
    elif kind == "service":
        model, fields, perm_name = Service, ["group", "name", "role", "occasion", "card_title",
                                             "card_image", "is_active"], "service"
        title = "service"
    else:
        raise PermissionDenied
    action = "change" if pk is not None else "add"
    if not has_permission(request.user, f"website.{action}_{perm_name}"):
        raise PermissionDenied
    obj = get_object_or_404(model, pk=pk) if pk is not None else None
    form_class = modelform_factory(model, form=StyledModelForm, fields=fields)
    form = form_class(request.POST or None, instance=obj)
    if kind == "service":
        form.fields["group"].queryset = ServiceGroup.objects.filter(is_active=True).order_by("order", "pk")
        form.fields["role"].queryset = StaffRole.objects.filter(is_active=True).order_by("order", "pk")
        form.fields["role"].required = False
        form.fields["role"].help_text = "Optional exception; otherwise this service inherits its category's default staff position."
        group_id = request.POST.get("group") if request.method == "POST" else getattr(obj, "group_id", None)
        form.fields["card_image"].queryset = (
            GalleryImage.objects.filter(service_group_id=group_id).select_related("service_group").order_by("order", "pk")
            if group_id else GalleryImage.objects.none()
        )
        form.fields["card_image"].required = False
        form.fields["card_image"].label = "Card photo (optional)"
        form.fields["card_image"].help_text = (
            "Choose a photo from this category's gallery. It stays selected until you change it."
            if obj else "Save this service first, then edit it to choose a photo from its category's gallery."
        )
        form.fields["card_image"].label_from_instance = lambda image: f"{image.alt_text} — {image.service_group.title}"
        form.fields["card_title"].label = "Short card label"
        form.fields["card_title"].help_text = "A short name shown on the website card. Required when you choose a photo."
    else:
        form.fields["default_role"].queryset = StaffRole.objects.filter(is_active=True).order_by("order", "pk")
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        _assign_next_order(saved)
        try:
            with transaction.atomic():
                saved.save()
                form.save_m2m()
        except IntegrityError:
            form.add_error("name", "This service already exists in that category.")
        else:
            messages.success(request, f"{title.capitalize()} saved successfully.")
            return redirect("portal:services")
    return render_portal(request, "portal/form.html", {
        "portal_section": "services", "page_title": ("Edit " if obj else "Add ") + title,
        "page_subtitle": "Keep the public service list clear and organized by category.",
        "form": form, "cancel_url": reverse("portal:services"), "submit_label": "Save changes",
    })


@permission_required("website.delete_service")
@require_http_methods(["GET", "POST"])
def service_delete(request, pk):
    service = get_object_or_404(Service, pk=pk)
    delete_url = reverse("portal:service_delete", args=[service.pk])
    target_id = f"service-{service.pk}"
    if request.method == "POST":
        name = service.name
        service.delete()
        return _delete_success(request, target_id=target_id, message=f"Service {name} was deleted.",
                               return_url=reverse("portal:services"))
    return _delete_confirmation(
        request, object_label=f"service {service.name}",
        confirmation_text="This permanently removes the service from its category and from the public website.",
        impact_text="Past booking requests keep the service text submitted at the time. This cannot be undone.",
        delete_url=delete_url, cancel_url=reverse("portal:services"), target_id=target_id,
        portal_section="services",
    )


@permission_required("website.delete_servicegroup")
@require_http_methods(["GET", "POST"])
def service_group_delete(request, pk):
    group = get_object_or_404(ServiceGroup, pk=pk)
    delete_url = reverse("portal:group_delete", args=[group.pk])
    target_id = f"service-group-{group.pk}"
    if request.method == "POST":
        title = group.title
        group.delete()
        return _delete_success(request, target_id=target_id,
                               message=f"Category {title} and its services were deleted.",
                               return_url=reverse("portal:services"))
    services_count = group.services.count()
    photos_count = group.gallery_images.count()
    occasion_count = group.occasion_cards.count()
    service_label = f"{services_count} service{'s' if services_count != 1 else ''}"
    photo_label = f"{photos_count} gallery photo{'s' if photos_count != 1 else ''}"
    occasion_label = f"{occasion_count} occasion-card link{'s' if occasion_count != 1 else ''}"
    impact = (f"This also deletes {service_label}. {photo_label} will be kept, but their service category will be "
              f"cleared. {occasion_label} to this category will be removed; the occasion cards themselves will "
              "be kept. This cannot be undone.")
    return _delete_confirmation(
        request, object_label=f"category {group.title}",
        confirmation_text="This permanently removes the service category from the website.",
        impact_text=impact, delete_url=delete_url, cancel_url=reverse("portal:services"),
        target_id=target_id, portal_section="services",
    )


@permission_required("website.view_servicegroup")
def service_group_detail(request, pk):
    obj = get_object_or_404(ServiceGroup, pk=pk)
    can_edit = has_permission(request.user, "website.change_servicegroup")
    return render_portal(request, "portal/group_detail.html", {
        "portal_section": "services", "page_title": obj.title,
        "page_subtitle": f"Category · {obj.get_column_display()} website column", "group": obj,
        "services": obj.services.all(), "can_edit_group": can_edit,
        "can_add_service": has_permission(request.user, "website.add_service"),
        "can_change_service": has_permission(request.user, "website.change_service"),
        "cancel_url": reverse("portal:services"),
    })


@portal_login_required
def blocked_dates_redirect(request):
    if not any_permission(request.user, "bookings.view_blockeddate", "bookings.add_blockeddate",
                          "bookings.delete_blockeddate"):
        raise PermissionDenied
    return redirect(f"{reverse('portal:settings')}#blocked-dates")


@portal_login_required
def settings_view(request):
    can_site = has_permission(request.user, "website.change_sitesettings")
    can_dates_view = has_permission(request.user, "bookings.view_blockeddate")
    can_dates_add = has_permission(request.user, "bookings.add_blockeddate")
    can_dates_delete = has_permission(request.user, "bookings.delete_blockeddate")
    if not any((can_site, can_dates_view, can_dates_add, can_dates_delete)):
        raise PermissionDenied
    site = SiteSettings.objects.first() if can_site else None
    site_form = None
    date_form = BlockedDateForm()
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "site" and can_site and site:
            site_form = modelform_factory(SiteSettings, form=StyledModelForm,
            fields=["brand_name", "seo_title", "seo_description", "share_image_url", "google_site_verification",
                    "hero_text", "about_text", "services_intro", "why_intro", "email", "phone", "location",
                    "x_url", "linkedin_url", "instagram_url"])(request.POST, instance=site)
            if site_form.is_valid():
                site_form.save()
                messages.success(request, "Website settings were saved.")
                return redirect("portal:settings")
        elif action == "add_date" and can_dates_add:
            date_form = BlockedDateForm(request.POST)
            if date_form.is_valid():
                date_form.save()
                messages.success(request, "Unavailable date added.")
                return redirect("portal:settings")
        else:
            raise PermissionDenied
    elif can_site and site:
        site_form = modelform_factory(SiteSettings, form=StyledModelForm,
            fields=["brand_name", "seo_title", "seo_description", "share_image_url", "google_site_verification",
                    "hero_text", "about_text", "services_intro", "why_intro", "email", "phone", "location",
                    "x_url", "linkedin_url", "instagram_url"])(instance=site)
    return render_portal(request, "portal/settings.html", {
        "portal_section": "settings", "page_title": "Settings",
        "page_subtitle": "Update public contact details and manage unavailable event dates.",
        "site_form": site_form, "date_form": date_form,
        "blocked_dates": BlockedDate.objects.all() if can_dates_view else [],
        "confirmed_dates": Booking.objects.filter(
            status=Booking.Status.CONFIRMED, event_date__gte=timezone.localdate()
        ).values_list("event_date", flat=True).distinct() if can_dates_view else [],
        "blocked_dates_export_url": reverse("portal:export_excel", args=["blocked-dates"])
            if can_dates_view else None,
        "can_dates_view": can_dates_view, "can_dates_add": can_dates_add,
        "can_dates_delete": can_dates_delete, "can_site": can_site,
    })


@permission_required("bookings.delete_blockeddate")
@require_http_methods(["GET", "POST"])
def blocked_date_delete(request, pk):
    blocked = get_object_or_404(BlockedDate, pk=pk)
    delete_url = reverse("portal:blocked_date_delete", args=[blocked.pk])
    target_id = f"blocked-date-{blocked.pk}"
    if request.method == "POST":
        blocked_date = blocked.date
        blocked.delete()
        return _delete_success(request, target_id=target_id,
                               message=f"Unavailable date {blocked_date:%b %-d, %Y} was removed.",
                               return_url=reverse("portal:settings"))
    return _delete_confirmation(
        request, object_label=f"unavailable date {blocked.date:%b %-d, %Y}",
        confirmation_text="This removes the date block. Visitors will be able to request this event date again.",
        impact_text="The private reason for the date block will also be deleted.",
        delete_url=delete_url, cancel_url=reverse("portal:settings"), target_id=target_id,
        portal_section="settings",
    )


@portal_login_required
def report_csv(request):
    if not any_permission(request.user, "bookings.view_booking", "bookings.view_quoterequest"):
        raise PermissionDenied
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="martin-protocol-requests.csv"'
    writer = csv.writer(response)
    writer.writerow(["Type", "Reference", "Client", "Email", "Phone", "Event date", "Service / occasion", "Status", "Received"])

    def safe(value):
        value = "" if value is None else str(value)
        return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value

    if has_permission(request.user, "bookings.view_booking"):
        for obj in Booking.objects.select_related("event_type").all():
            writer.writerow([safe("Booking"), safe(obj.reference), safe(obj.full_name), safe(obj.email), safe(obj.phone),
                             safe(obj.event_date), safe(obj.service_requested), safe(obj.get_status_display()), safe(obj.created_at)])
    if has_permission(request.user, "bookings.view_quoterequest"):
        for obj in QuoteRequest.objects.select_related("region").all():
            writer.writerow([safe("Quote"), safe(obj.reference), safe(obj.full_name), safe(obj.email), safe(obj.phone),
                             safe(obj.start_date), safe(obj.occasion), safe(obj.get_status_display()), safe(obj.created_at)])
    return response


def _excel_response(filename, sheet_name, headers, rows):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = sheet_name
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value, str):
                cell.data_type = "s"
                cell.number_format = "@"
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column in sheet.columns:
        letter = column[0].column_letter
        max_width = min(max(len(str(cell.value or "")) for cell in column) + 2, 48)
        sheet.column_dimensions[letter].width = max(max_width, 12)
    output = BytesIO()
    workbook.save(output)
    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@portal_login_required
def export_excel(request, kind):
    if kind == "bookings":
        if not has_permission(request.user, "bookings.view_booking"):
            raise PermissionDenied
        headers = ["Reference", "Client", "Phone", "Email", "Service requested", "Event date", "Guests", "Status", "Received"]
        rows = ([obj.reference, obj.full_name, obj.phone, obj.email, obj.service_requested, obj.event_date,
                 obj.guests, obj.get_status_display(), obj.created_at.isoformat()]
                for obj in Booking.objects.all())
        return _excel_response("booking-requests.xlsx", "Booking Requests", headers, rows)
    if kind == "team-planning":
        if not has_permission(request.user, "bookings.view_quoterequest"):
            raise PermissionDenied
        headers = ["Reference", "Client", "Phone", "Email", "Event date", "Days", "Region", "Guests",
                   "Team roles", "Estimated total (RWF)", "Status", "Received"]
        quotes = QuoteRequest.objects.select_related("region").prefetch_related("lines")
        rows = ([obj.reference, obj.full_name, obj.phone, obj.email, obj.start_date, obj.days, obj.region.name,
                 obj.guests, "; ".join(f"{line.staff} × {line.role_name} ({line.hours}h)" for line in obj.lines.all()),
                 obj.total_rwf, obj.get_status_display(), obj.created_at.isoformat()] for obj in quotes)
        return _excel_response("team-planning-requests.xlsx", "Team Planning", headers, rows)
    if kind == "clients":
        if not any_permission(request.user, "bookings.view_booking", "bookings.view_quoterequest"):
            raise PermissionDenied
        contacts = {}
        if has_permission(request.user, "bookings.view_booking"):
            records = Booking.objects.values("full_name", "email", "phone")
        else:
            records = []
        for obj in records:
            key = obj["email"].lower()
            row = contacts.setdefault(key, {"name": obj["full_name"], "email": obj["email"], "phone": obj["phone"], "count": 0})
            row["count"] += 1
        if has_permission(request.user, "bookings.view_quoterequest"):
            for obj in QuoteRequest.objects.values("full_name", "email", "phone"):
                key = obj["email"].lower()
                row = contacts.setdefault(key, {"name": obj["full_name"], "email": obj["email"], "phone": obj["phone"], "count": 0})
                row["count"] += 1
        headers = ["Client", "Email", "Phone", "Requests"]
        rows = ([p["name"], p["email"], p["phone"], p["count"]]
                for p in sorted(contacts.values(), key=lambda p: p["name"].lower()))
        return _excel_response("clients.xlsx", "Clients", headers, rows)
    if kind == "blocked-dates":
        if not has_permission(request.user, "bookings.view_blockeddate"):
            raise PermissionDenied
        unavailable = {}
        for blocked in BlockedDate.objects.all():
            unavailable[blocked.date] = [blocked.date, "Manual block", blocked.reason]
        for day in Booking.objects.filter(status=Booking.Status.CONFIRMED, event_date__gte=timezone.localdate()).values_list("event_date", flat=True):
            if day in unavailable:
                unavailable[day][1] = "Manual block and confirmed booking"
            else:
                unavailable[day] = [day, "Confirmed booking", "Date is unavailable because a booking is confirmed."]
        rows = (unavailable[day] for day in sorted(unavailable))
        return _excel_response("blocked-dates.xlsx", "Blocked Dates", ["Date", "Source", "Private note"], rows)
    raise PermissionDenied


@portal_login_required
def reports(request):
    if not any_permission(request.user, "bookings.view_booking", "bookings.view_quoterequest"):
        raise PermissionDenied
    can_bookings = has_permission(request.user, "bookings.view_booking")
    can_quotes = has_permission(request.user, "bookings.view_quoterequest")
    booking_stats = list(Booking.objects.values("status").annotate(total=Count("pk")).order_by("status")) if can_bookings else []
    quote_stats = list(QuoteRequest.objects.values("status").annotate(total=Count("pk")).order_by("status")) if can_quotes else []
    return render_portal(request, "portal/reports.html", {
        "portal_section": "reports", "page_title": "Reports",
        "page_subtitle": "Simple totals for booking requests and team planning requests, ready for Excel.",
        "booking_stats": booking_stats, "quote_stats": quote_stats,
        "booking_total": Booking.objects.count() if can_bookings else 0,
        "quote_total": QuoteRequest.objects.count() if can_quotes else 0,
        "export_url": reverse("portal:report_csv"),
    })


@portal_login_required
@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been signed out.")
    return redirect("portal:login")
