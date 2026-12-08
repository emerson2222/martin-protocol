from datetime import date, timedelta
from io import BytesIO

from django.contrib.auth.models import Group, Permission, User
from django.core.management import call_command
from django.db.models import Max
from django.test import TestCase
from django.urls import reverse

from bookings.models import BlockedDate, Booking, EventType, QuoteLine, QuoteRequest, Region, StaffRole
from openpyxl import load_workbook
from website.models import GalleryImage, OccasionCard, Service, ServiceGroup


class PortalAccessTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_superuser("portal-admin", "staff@example.test", "local-test-password-123")

    def test_portal_requires_login(self):
        response = self.client.get(reverse("portal:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("portal:login"), response.url)

    def test_nonstaff_cannot_sign_in(self):
        customer = User.objects.create_user("customer", password="local-test-password-123")
        response = self.client.post(reverse("portal:login"), {
            "username": customer.username, "password": "local-test-password-123",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "authorized Martin Protocol account")

    def test_booking_group_cannot_access_website_editor(self):
        call_command("setup_roles", verbosity=0)
        user = User.objects.create_user("booking-staff", password="local-test-password-123", is_staff=True)
        user.groups.add(Group.objects.get(name="Booking staff"))
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("portal:bookings")).status_code, 200)
        self.assertEqual(self.client.get(reverse("portal:content")).status_code, 403)

    def test_content_editor_cannot_view_customer_records(self):
        call_command("setup_roles", verbosity=0)
        user = User.objects.create_user("content-staff", password="local-test-password-123", is_staff=True)
        user.groups.add(Group.objects.get(name="Content editors"))
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("portal:content")).status_code, 200)
        self.assertEqual(self.client.get(reverse("portal:content_list", args=["event-types"])).status_code, 200)
        self.assertEqual(self.client.get(reverse("portal:content_add", args=["event-types"])).status_code, 200)
        self.assertEqual(self.client.get(reverse("portal:bookings")).status_code, 403)

    def test_dashboard_and_main_collections_render_for_staff(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("portal:dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("portal:bookings")).status_code, 200)
        self.assertEqual(self.client.get(reverse("portal:orders")).status_code, 200)
        self.assertEqual(self.client.get(reverse("portal:enquiries")).status_code, 200)
        self.assertEqual(self.client.get(reverse("portal:clients")).status_code, 200)

    def test_sidebar_uses_request_names_and_direct_blocked_dates_link(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("portal:bookings"))
        self.assertContains(response, "Booking Requests")
        self.assertContains(response, "Team Planning Requests")
        self.assertNotContains(response, "Website Enquiries</a>")
        response = self.client.get(reverse("portal:blocked_dates"))
        self.assertRedirects(response, reverse("portal:settings") + "#blocked-dates", fetch_redirect_response=False)

    def test_client_directory_uses_a_contact_table(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("portal:clients"))
        self.assertContains(response, "Client")
        self.assertContains(response, "Requests")
        self.assertIn(b"<table", response.content)

    def test_each_service_category_has_its_own_table(self):
        self.client.force_login(self.staff)
        first = ServiceGroup.objects.create(title="Guest services")
        second = ServiceGroup.objects.create(title="Event production")
        Service.objects.create(group=first, name="Guest reception", role=None, occasion="", order=1, is_active=True)
        response = self.client.get(reverse("portal:services"))
        self.assertEqual(response.content.count(b"<table"), ServiceGroup.objects.count())
        self.assertContains(response, "Guest reception")
        self.assertContains(response, "No services in this category yet.")

    def test_website_content_uses_compact_responsive_card_grids(self):
        self.client.force_login(self.staff)
        home = self.client.get(reverse("portal:content"))
        self.assertContains(home, "grid-cols-2")
        self.assertContains(home, "xl:grid-cols-4")
        listing = self.client.get(reverse("portal:content_list", args=["gallery"]))
        self.assertEqual(listing.status_code, 200)
        self.assertContains(listing, "grid-cols-2")
        self.assertContains(listing, "xl:grid-cols-4")


class PortalWorkflowTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_superuser("portal-admin", "staff@example.test", "local-test-password-123")
        self.client.force_login(self.staff)

    def test_booking_status_and_internal_note_update(self):
        event_type = EventType.objects.create(name="Conference")
        booking = Booking.objects.create(
            full_name="Sample Guest", phone="+250 788 000 000", email="guest@example.test",
            event_type=event_type, service_requested="Guest reception", event_date=date.today() + timedelta(days=40),
            guests=120,
        )
        response = self.client.post(reverse("portal:booking_detail", args=[booking.pk]), {
            "status": Booking.Status.CONTACTED, "internal_notes": "Call after programme review.",
        })
        self.assertEqual(response.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CONTACTED)
        self.assertEqual(booking.internal_notes, "Call after programme review.")

    def test_quote_status_can_be_updated_without_recalculating_price(self):
        region = Region.objects.create(name="Kigali")
        quote = QuoteRequest.objects.create(
            full_name="Sample Client", email="client@example.test", phone="+250 788 111 111",
            start_date=date.today() + timedelta(days=60), days=2, region=region, guests=200,
            total_rwf=48000,
        )
        response = self.client.post(reverse("portal:quote_detail", args=[quote.pk]), {
            "status": QuoteRequest.Status.CONTACTED, "internal_notes": "Requested revised schedule.",
        })
        self.assertEqual(response.status_code, 302)
        quote.refresh_from_db()
        self.assertEqual(quote.status, QuoteRequest.Status.CONTACTED)
        self.assertEqual(quote.total_rwf, 48000)

    def test_add_service_to_existing_category(self):
        group = ServiceGroup.objects.create(title="Guest services")
        expected_order = (Service.objects.aggregate(value=Max("order"))["value"] or 0) + 1
        response = self.client.post(reverse("portal:service_add"), {
            "group": group.pk, "name": "Guest reception", "role": "", "occasion": "", "is_active": "on",
        })
        self.assertEqual(response.status_code, 302)
        service = Service.objects.get(group=group, name="Guest reception")
        self.assertEqual(service.order, expected_order)

    def test_service_card_photo_is_selected_from_its_own_category_gallery(self):
        group = ServiceGroup.objects.create(title="Card category")
        photo = GalleryImage.objects.create(
            alt_text="Category reception photo", image_url="https://example.test/photo.jpg", service_group=group,
        )
        service = Service.objects.create(group=group, name="Guest reception")
        response = self.client.post(reverse("portal:service_edit", args=[service.pk]), {
            "group": group.pk, "name": service.name, "role": "", "occasion": "",
            "card_title": "Guest welcome", "card_image": photo.pk, "is_active": "on",
        })
        self.assertEqual(response.status_code, 302)
        service.refresh_from_db()
        self.assertEqual(service.card_title, "Guest welcome")
        self.assertEqual(service.card_image_id, photo.pk)

    def test_staff_roles_and_regions_can_be_added_in_website_content(self):
        role_response = self.client.post(reverse("portal:content_add", args=["staff-roles"]), {
            "name": "Barista", "hourly_rate": "12000", "default_staff": "1", "default_hours": "5",
            "selected_by_default": "", "tooltip": "Coffee service", "is_active": "on",
        })
        self.assertEqual(role_response.status_code, 302)
        self.assertTrue(StaffRole.objects.filter(name="Barista").exists())
        region_response = self.client.post(reverse("portal:content_add", args=["regions"]), {
            "name": "Northern Province", "is_active": "on",
        })
        self.assertEqual(region_response.status_code, 302)
        self.assertTrue(Region.objects.filter(name="Northern Province").exists())

    def test_booking_excel_keeps_phone_as_text(self):
        booking = Booking.objects.create(
            full_name="Excel Contact", phone="+250 788 123 456", email="excel@example.test",
            event_date=date.today() + timedelta(days=90), guests=100,
        )
        response = self.client.get(reverse("portal:export_excel", args=["bookings"]))
        self.assertEqual(response.status_code, 200)
        workbook = load_workbook(BytesIO(response.content), data_only=False)
        sheet = workbook.active
        phone_column = [cell.value for cell in sheet[1]].index("Phone") + 1
        self.assertEqual(sheet.cell(row=2, column=phone_column).value, booking.phone)
        self.assertEqual(sheet.cell(row=2, column=phone_column).data_type, "s")

    def test_duplicate_service_submission_is_not_saved_twice(self):
        group = ServiceGroup.objects.create(title="Guest services")
        payload = {"group": group.pk, "name": "Guest reception", "role": "", "occasion": "", "is_active": "on"}
        first = self.client.post(reverse("portal:service_add"), payload)
        self.assertEqual(first.status_code, 302)
        second = self.client.post(reverse("portal:service_add"), payload)
        self.assertEqual(second.status_code, 200)
        self.assertContains(second, "already exists in that category")
        self.assertEqual(Service.objects.filter(group=group, name="Guest reception").count(), 1)

    def test_owner_can_add_event_type_and_sort_fields_are_hidden(self):
        group_response = self.client.get(reverse("portal:group_add"))
        service_response = self.client.get(reverse("portal:service_add"))
        event_response = self.client.get(reverse("portal:content_add", args=["event-types"]))
        self.assertNotIn("order", group_response.context["form"].fields)
        self.assertNotIn("column", group_response.context["form"].fields)
        self.assertNotIn("order", service_response.context["form"].fields)
        self.assertNotIn("order", event_response.context["form"].fields)

        expected_order = (EventType.objects.aggregate(value=Max("order"))["value"] or 0) + 1
        response = self.client.post(reverse("portal:content_add", args=["event-types"]), {
            "name": "Community gathering", "is_active": "on",
        })
        self.assertEqual(response.status_code, 302)
        event_type = EventType.objects.get(name="Community gathering")
        self.assertEqual(event_type.order, expected_order)

    def test_gallery_form_requires_a_service_category(self):
        existing_photos = GalleryImage.objects.count()
        response = self.client.post(reverse("portal:content_add", args=["gallery"]), {
            "alt_text": "Reception team", "image_url": "https://images.example.test/photo.jpg",
            "occasion": "", "order": 1, "is_active": "on",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(GalleryImage.objects.count(), existing_photos)
        self.assertContains(response, "Choose the service row")


class PortalDeletionTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_superuser("delete-admin", "delete@example.test", "local-test-password-123")
        self.client.force_login(self.staff)

    def htmx(self):
        return {"HTTP_HX_REQUEST": "true"}

    def test_booking_get_only_confirms_and_htmx_post_deletes_in_place(self):
        booking = Booking.objects.create(
            full_name="Delete Sample", phone="+250 788 222 222", email="delete@example.test",
            event_date=date.today() + timedelta(days=50), guests=100,
        )
        url = reverse("portal:booking_delete", args=[booking.pk])

        response = self.client.get(url, **self.htmx())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Delete permanently")
        self.assertTrue(Booking.objects.filter(pk=booking.pk).exists())

        response = self.client.post(url, **self.htmx())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["HX-Trigger"], '{"portalRecordDeleted":{"id":"booking-%s","message":"Booking %s was deleted."}}' % (booking.pk, booking.reference))
        self.assertFalse(Booking.objects.filter(pk=booking.pk).exists())

    def test_delete_requires_model_permission(self):
        booking = Booking.objects.create(
            full_name="Restricted Sample", phone="+250 788 333 333", email="restricted@example.test",
            event_date=date.today() + timedelta(days=55), guests=100,
        )
        user = User.objects.create_user("read-only", password="local-test-password-123", is_staff=True)
        permission = Permission.objects.get(content_type__app_label="bookings", codename="view_booking")
        user.user_permissions.add(permission)
        self.client.force_login(user)
        url = reverse("portal:booking_delete", args=[booking.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.assertTrue(Booking.objects.filter(pk=booking.pk).exists())

    def test_category_delete_cascades_services_but_preserves_photos_and_occasion(self):
        group = ServiceGroup.objects.create(title="Temporary category")
        service = Service.objects.create(group=group, name="Temporary service")
        photo = GalleryImage.objects.create(alt_text="Reception photo", image_url="https://example.test/photo.jpg",
                                            service_group=group)
        card = OccasionCard.objects.create(title="Conference", alt_text="Conference photo",
                                           image_url="https://example.test/card.jpg")
        card.gallery_group = group
        card.save()
        url = reverse("portal:group_delete", args=[group.pk])

        response = self.client.get(url, **self.htmx())
        self.assertContains(response, "1 service.")
        self.assertContains(response, "1 gallery photo will be kept")
        self.assertTrue(ServiceGroup.objects.filter(pk=group.pk).exists())

        response = self.client.post(url, **self.htmx())
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ServiceGroup.objects.filter(pk=group.pk).exists())
        self.assertFalse(Service.objects.filter(pk=service.pk).exists())
        photo.refresh_from_db()
        self.assertIsNone(photo.service_group_id)
        card.refresh_from_db()
        self.assertIsNone(card.gallery_group_id)

    def test_quote_delete_removes_attached_lines_only_after_post(self):
        region = Region.objects.create(name="Quote Delete")
        quote = QuoteRequest.objects.create(
            full_name="Quote Sample", email="quote@example.test", phone="+250 788 444 444",
            start_date=date.today() + timedelta(days=70), days=1, region=region, guests=100,
        )
        line = QuoteLine.objects.create(quote=quote, role_name="Ushers", staff=2, hours=5)
        url = reverse("portal:quote_delete", args=[quote.pk])
        self.assertEqual(self.client.get(url, **self.htmx()).status_code, 200)
        self.assertTrue(QuoteRequest.objects.filter(pk=quote.pk).exists())
        response = self.client.post(url, **self.htmx())
        self.assertEqual(response.status_code, 200)
        self.assertFalse(QuoteRequest.objects.filter(pk=quote.pk).exists())
        self.assertFalse(QuoteLine.objects.filter(pk=line.pk).exists())

    def test_blocked_date_deletion_requires_confirmed_post(self):
        blocked = BlockedDate.objects.create(date=date.today() + timedelta(days=80), reason="Team unavailable")
        url = reverse("portal:blocked_date_delete", args=[blocked.pk])
        self.assertEqual(self.client.get(url, **self.htmx()).status_code, 200)
        self.assertTrue(BlockedDate.objects.filter(pk=blocked.pk).exists())
        response = self.client.post(url, **self.htmx())
        self.assertEqual(response.status_code, 200)
        self.assertFalse(BlockedDate.objects.filter(pk=blocked.pk).exists())

    def test_content_item_delete_is_available_through_htmx_confirmation(self):
        photo = GalleryImage.objects.create(alt_text="Content photo", image_url="https://example.test/content.jpg")
        url = reverse("portal:content_delete", args=["gallery", photo.pk])
        response = self.client.get(url, **self.htmx())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Delete “Content photo”")
        self.assertTrue(GalleryImage.objects.filter(pk=photo.pk).exists())
        response = self.client.post(url, **self.htmx())
        self.assertEqual(response.status_code, 200)
        self.assertFalse(GalleryImage.objects.filter(pk=photo.pk).exists())
