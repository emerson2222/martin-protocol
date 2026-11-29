import datetime
import io
import json

from django.contrib.auth.models import Group, User
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from website.models import SiteSettings

from .admin import safe_cell
from .models import BlockedDate, Booking, EventType, QuoteRequest, StaffRole, Subscriber


def future(days=30):
    return timezone.localdate() + datetime.timedelta(days=days)


@override_settings(
    FORM_RATE_LIMIT=1000, SECURE_SSL_REDIRECT=False,
    STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
              "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})
class Base(TestCase):
    def setUp(self):
        cache.clear()

    def booking_data(self, **extra):
        return {"full_name": "Claire Uwimana", "phone": "+250 788 123 456", "email": "claire@example.com",
                "event_type": EventType.objects.first().pk, "event_date": future().isoformat(),
                "guests": 200, **extra}

    def quote_data(self, **extra):
        role = StaffRole.objects.get(name="Protocol Officers")
        return {"full_name": "Jean", "email": "j@example.com", "phone": "0788123456",
                "start_date": future().isoformat(), "days": 2, "region": "Musanze", "guests": 100,
                "positions": json.dumps([{"id": role.pk, "staff": 2, "hours": 5}]), **extra}


class BookingTests(Base):
    def test_booking_is_saved_and_cannot_set_admin_fields(self):
        r = self.client.post("/api/bookings/", self.booking_data(status="confirmed", reference="HACK",
                                                                internal_notes="x"))
        self.assertEqual(r.status_code, 201)
        booking = Booking.objects.get()
        self.assertEqual((booking.status, booking.internal_notes), ("new", ""))
        self.assertEqual(r.json()["reference"], booking.reference)

    def test_bad_input_is_rejected(self):
        for extra in [{"event_date": future(-1).isoformat()}, {"guests": 2}, {"email": "no"},
                      {"phone": "abc"}, {"event_type": 9999}, {"website_url": "http://spam"}]:
            with self.subTest(extra=extra):
                self.assertEqual(self.client.post("/api/bookings/", self.booking_data(**extra)).status_code, 400)
        self.assertEqual(Booking.objects.count(), 0)

    def test_blocked_and_confirmed_dates_are_unavailable(self):
        BlockedDate.objects.create(date=future(), reason="secret reason")
        self.assertEqual(self.client.post("/api/bookings/", self.booking_data()).status_code, 400)
        r = self.client.get("/api/availability/")
        self.assertEqual(r.json(), {"unavailable": [future().isoformat()]})
        BlockedDate.objects.all().delete()
        self.client.post("/api/bookings/", self.booking_data())
        Booking.objects.update(status="confirmed")
        self.assertEqual(self.client.post("/api/bookings/", self.booking_data()).status_code, 400)

    def test_database_prevents_double_confirmation(self):
        self.client.post("/api/bookings/", self.booking_data())
        self.client.post("/api/bookings/", self.booking_data())
        first, second = Booking.objects.all()
        Booking.objects.filter(pk=first.pk).update(status="confirmed")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Booking.objects.filter(pk=second.pk).update(status="confirmed")

    @override_settings(NOTIFY_EMAILS=["team@example.com"])
    def test_team_is_emailed(self):
        self.client.post("/api/bookings/", self.booking_data())
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["team@example.com"])

    def test_csrf_is_required(self):
        client = Client(enforce_csrf_checks=True)
        for url in ("/api/bookings/", "/api/quotes/", "/api/subscribe/"):
            self.assertEqual(client.post(url, {}).status_code, 403)

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get("/api/bookings/").status_code, 405)

    @override_settings(FORM_RATE_LIMIT=2)
    def test_rate_limit_and_forged_ip_header(self):
        codes = [self.client.post("/api/subscribe/", {"name": "a", "email": f"{i}@example.com"},
                                  HTTP_X_FORWARDED_FOR=f"1.1.1.{i}").status_code for i in range(3)]
        self.assertEqual(codes, [201, 201, 429])


    @override_settings(FORM_RATE_LIMIT=2)
    def test_typing_mistakes_do_not_use_up_the_limit(self):
        for _ in range(5):
            self.assertEqual(self.client.post("/api/bookings/", self.booking_data(phone="x")).status_code, 400)
        self.assertEqual(self.client.post("/api/bookings/", self.booking_data()).status_code, 201)

    def test_long_notes_with_new_lines(self):
        r = self.client.post("/api/bookings/", self.booking_data(notes="a\r\n" * 999 + "b"))
        self.assertEqual(r.status_code, 201)


class QuoteTests(Base):
    def test_price_is_calculated_by_server(self):
        r = self.client.post("/api/quotes/", self.quote_data(total_usd=1, total=1))
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["total"], 2 * 5 * 55 * 2)
        StaffRole.objects.update(hourly_rate=99)
        self.assertEqual(QuoteRequest.objects.get().lines.get().hourly_rate, 55)

    def test_tampered_positions_are_rejected(self):
        role = StaffRole.objects.first().pk
        good = {"id": role, "staff": 1, "hours": 5}
        for value in ["x", "{}", "[]", "[1]", json.dumps([good, good]), "[" * 2500,
                      json.dumps([{**good, "staff": -5}]), json.dumps([{**good, "hours": 999}]),
                      json.dumps([{**good, "id": 999}]), json.dumps([{**good, "staff": True}]),
                      json.dumps([{**good, "id": [1]}])]:
            with self.subTest(value=value[:40]):
                self.assertEqual(self.client.post("/api/quotes/", self.quote_data(positions=value)).status_code, 400)
        self.assertEqual(QuoteRequest.objects.count(), 0)

    def test_start_date_required(self):
        self.assertEqual(self.client.post("/api/quotes/", self.quote_data(start_date="")).status_code, 400)


class SubscriberTests(Base):
    def test_duplicates_look_the_same(self):
        for email in ("A@example.com", "a@example.com"):
            self.assertEqual(self.client.post("/api/subscribe/", {"name": "A", "email": email}).status_code, 201)
        self.assertEqual(Subscriber.objects.count(), 1)


class SiteAndAdminTests(Base):
    def test_home_has_seo_and_security_headers(self):
        r = self.client.get("/")
        for text in ['rel="canonical"', 'property="og:title"', "application/ld+json", "noindex", "csrfmiddlewaretoken"]:
            self.assertContains(r, text)
        self.assertEqual(r.content.count(b"<h1"), 1)
        self.assertNotContains(r, "onclick=")
        self.assertNotContains(r, "cdn.tailwindcss.com")
        self.assertIn("script-src 'self';", r["Content-Security-Policy"])
        self.assertEqual(r["X-Frame-Options"], "DENY")

    def test_content_is_escaped(self):
        SiteSettings.objects.update(hero_text="<script>alert(1)</script>",
                                    seo_description="</script><script>alert(2)</script>")
        r = self.client.get("/")
        self.assertNotContains(r, "<script>alert")

    @override_settings(ALLOW_INDEXING=True, SITE_URL="https://www.example.rw")
    def test_robots_and_sitemap(self):
        self.assertContains(self.client.get("/"), 'content="index, follow')
        self.assertContains(self.client.get("/robots.txt"), "Sitemap: https://www.example.rw/sitemap.xml")
        self.assertContains(self.client.get("/sitemap.xml"), "<loc>https://www.example.rw/</loc>")

    def test_admin_requires_login_and_pages_load(self):
        from django.conf import settings
        base = "/" + settings.ADMIN_URL
        self.assertEqual(self.client.get(base + "bookings/booking/").status_code, 302)
        self.client.force_login(User.objects.create_superuser("boss", "b@example.com", "x"))
        self.client.post("/api/bookings/", self.booking_data(full_name="=HYPERLINK(1)"))
        self.client.post("/api/quotes/", self.quote_data())
        from django.contrib import admin
        for model in admin.site._registry:
            url = f"{base}{model._meta.app_label}/{model._meta.model_name}/"
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
                obj = model.objects.first()
                if obj:
                    self.assertEqual(self.client.get(f"{url}{obj.pk}/change/").status_code, 200)
        booking = Booking.objects.get()
        data = {"action": "confirm", "_selected_action": [booking.pk]}
        self.client.post(base + "bookings/booking/", data)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "confirmed")
        r = self.client.post(base + "bookings/booking/", {**data, "action": "export"})
        self.assertIn("'=HYPERLINK(1)", r.content.decode())

    def test_view_only_staff_cannot_confirm_or_export(self):
        from django.conf import settings
        from django.contrib.auth.models import Permission
        self.client.post("/api/bookings/", self.booking_data())
        user = User.objects.create_user("viewer", password="x", is_staff=True)
        user.user_permissions.add(Permission.objects.get(codename="view_booking"))
        self.client.force_login(user)
        for action in ("confirm", "export", "cancel"):
            r = self.client.post(f"/{settings.ADMIN_URL}bookings/booking/",
                                 {"action": action, "_selected_action": [Booking.objects.get().pk]})
            self.assertNotIn("text/csv", r.get("Content-Type", ""))
        self.assertEqual(Booking.objects.get().status, "new")

    def test_mark_contacted_keeps_confirmed_date_blocked(self):
        from django.conf import settings
        self.client.post("/api/bookings/", self.booking_data())
        Booking.objects.update(status="confirmed")
        self.client.force_login(User.objects.create_superuser("boss", "b@example.com", "x"))
        self.client.post(f"/{settings.ADMIN_URL}bookings/booking/",
                         {"action": "mark_contacted", "_selected_action": [Booking.objects.get().pk]})
        self.assertEqual(Booking.objects.get().status, "confirmed")

    @override_settings(FORM_RATE_LIMIT=1)
    def test_admin_login_capped_across_usernames(self):
        from django.conf import settings
        codes = [self.client.post(f"/{settings.ADMIN_URL}login/", {"username": f"u{i}", "password": "no"}).status_code
                 for i in range(6)]
        self.assertEqual(codes[-1], 429)

    def test_staff_groups(self):
        call_command("setup_roles", stdout=io.StringIO())
        codes = set(Group.objects.get(name="Booking staff").permissions.values_list("codename", flat=True))
        self.assertIn("change_booking", codes)
        self.assertNotIn("delete_booking", codes)
        self.assertNotIn("change_staffrole", codes)

    def test_login_lockout(self):
        from django.conf import settings
        url = f"/{settings.ADMIN_URL}login/"
        codes = [self.client.post(url, {"username": "boss", "password": "wrong"}).status_code for _ in range(6)]
        self.assertEqual(codes[-1], 429)

    def test_csv_safety(self):
        for bad in ("=1+1", "+1", "-1", "@x", "  =1", "\t=1"):
            self.assertTrue(safe_cell(bad).startswith("'"))
        self.assertEqual(safe_cell("Claire"), "Claire")
