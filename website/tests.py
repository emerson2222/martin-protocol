import re
from importlib import import_module

from django.db import IntegrityError, transaction
from django.test import TestCase

from bookings.models import EventType, StaffRole

from .models import GalleryImage, OccasionCard, Service, ServiceGroup
from .selectors import get_homepage_quote_data, get_homepage_service_data


class HomepageSelectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.role = StaffRole.objects.create(name="Selector test role", hourly_rate=40)
        left = ServiceGroup.objects.create(title="Selector left", column=1, default_role=cls.role)
        right = ServiceGroup.objects.create(title="Selector right", column=3)
        Service.objects.create(group=left, name="Selector schema service")
        Service.objects.create(group=right, name="Selector right-only service", role=cls.role)
        event_type = EventType.objects.create(name="Selector occasion")
        OccasionCard.objects.create(
            title="Selector occasion", alt_text="Selector image", image_url="https://example.com/image.jpg",
            event_type=event_type,
        )

    def test_service_data_uses_prefetch_and_includes_all_columns_in_schema(self):
        with self.assertNumQueries(2):
            data = get_homepage_service_data()
            selected_role_names = [
                service.effective_role.name
                for column in data.columns
                for group in column
                for service in group.services.all()
                if service.name == "Selector schema service"
            ]

        self.assertEqual(selected_role_names, ["Selector test role"])
        self.assertIn("Selector schema service", data.schema_service_names)
        self.assertIn("Selector right-only service", data.schema_service_names)
        self.assertEqual(len(data.columns), 4)

    def test_quote_data_and_role_ids_are_loaded_in_one_query(self):
        with self.assertNumQueries(1):
            data = get_homepage_quote_data()

        role = next(role for role in data.positions if role["id"] == self.role.pk)
        self.assertEqual(role["name"], "Selector test role")
        self.assertEqual(role["rate"], self.role.hourly_rate)
        self.assertEqual(data.role_ids_by_code["selector_test_role"], self.role.pk)

    def test_homepage_model_bound_triggers_use_related_role_ids(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn(f'data-role-id="{self.role.pk}"', html)
        self.assertIn("Selector schema service", html)
        self.assertIn("Selector occasion", html)
        self.assertNotIn('data-role="', html)

    def test_static_navigation_and_footer_triggers_survive_role_rename(self):
        role = StaffRole.objects.get(name="Protocol Officers")
        original_code = role.code
        role.name = "Renamed protocol team"
        role.save(update_fields=["name"])
        role.refresh_from_db()

        self.assertEqual(role.code, original_code)
        response = self.client.get("/")
        html = response.content.decode()
        self.assertRegex(html, re.compile(rf'<button type="button" data-quote data-role-id="{role.pk}"'))
        self.assertIn("Renamed protocol team", html)
        self.assertNotIn('data-role="Protocol Officers"', html)

    def test_inactive_or_deleted_roles_are_omitted_from_quote_choices(self):
        role = StaffRole.objects.get(name="Protocol Officers")
        stable_code = role.code.replace("-", "_")
        role.is_active = False
        role.save(update_fields=["is_active"])

        inactive_data = get_homepage_quote_data()
        self.assertNotIn(stable_code, inactive_data.role_ids_by_code)
        self.assertNotIn(role.pk, [position["id"] for position in inactive_data.positions])
        self.assertEqual(self.client.get("/").status_code, 200)

        role.delete()
        self.assertEqual(self.client.get("/").status_code, 200)


class GalleryPageTests(TestCase):
    def test_configured_service_card_uses_its_selected_photo_and_category_gallery(self):
        group = ServiceGroup.objects.create(title="Card service category")
        photo = GalleryImage.objects.create(
            alt_text="Card gallery photo", image_url="https://example.com/card.jpg", service_group=group,
        )
        service = Service.objects.create(group=group, name="Guest reception")
        service.card_title = "Guest welcome"
        service.card_image = photo
        service.full_clean()
        service.save()

        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Our Services in Action", html)
        self.assertIn("Guest welcome", html)
        self.assertIn("Card gallery photo", html)
        self.assertIn(f'href="/gallery/#gallery-service-{group.pk}"', html)
        self.assertNotIn("Available Across All Occasions", html)

    def test_gallery_rows_show_photos_under_their_active_service_category(self):
        group = ServiceGroup.objects.create(title="Gallery test service")
        event_type = EventType.objects.create(name="Gallery test occasion")
        occasion = OccasionCard.objects.create(
            title="Gallery test occasion", alt_text="A test occasion", image_url="https://example.com/occasion.jpg",
            event_type=event_type,
        )
        occasion.gallery_group = group
        occasion.save()
        GalleryImage.objects.create(
            alt_text="A tagged gallery photo", image_url="https://example.com/gallery.jpg",
            service_group=group,
        )

        gallery_response = self.client.get("/gallery/")
        self.assertEqual(gallery_response.status_code, 200)
        gallery_html = gallery_response.content.decode()
        self.assertIn(f'id="gallery-service-{group.pk}"', gallery_html)
        self.assertIn('class="gallery-rail"', gallery_html)
        self.assertIn("A tagged gallery photo", gallery_html)
        self.assertIn("/gallery/", gallery_html)
        self.assertContains(gallery_response, "Martin Protocol")

        home_html = self.client.get("/").content.decode()
        self.assertIn("Available Across All Occasions", home_html)
        self.assertIn("grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5", home_html)
        self.assertNotIn("occasion-photo-rail", home_html)
        self.assertIn(f'href="/gallery/#gallery-service-{group.pk}"', home_html)
        self.assertNotIn('data-occasion="Gallery test occasion"', home_html)

        sitemap = self.client.get("/sitemap.xml").content.decode()
        self.assertIn("/gallery/", sitemap)


class OccasionGalleryMigrationTests(TestCase):
    def test_gallery_mapping_prefers_active_group_with_most_active_photos(self):
        one_photo = ServiceGroup.objects.create(title="Migration gallery one")
        two_photos = ServiceGroup.objects.create(title="Migration gallery two")
        hidden_group = ServiceGroup.objects.create(title="Migration hidden gallery", is_active=False)
        for group, count in ((one_photo, 1), (two_photos, 2), (hidden_group, 5)):
            for number in range(count):
                GalleryImage.objects.create(
                    alt_text=f"Migration photo {group.pk}-{number}",
                    image_url="https://example.com/migration.jpg",
                    service_group=group,
                )

        migration = import_module("website.migrations.0008_remove_galleryimage_occasion_and_more")
        chosen = migration.choose_gallery_group(
            [one_photo.pk, two_photos.pk, hidden_group.pk], ServiceGroup, GalleryImage, "default"
        )

        self.assertEqual(chosen, two_photos.pk)


class ServiceUniquenessTests(TestCase):
    def test_inactive_service_prevents_duplicate_name_in_same_category(self):
        group = ServiceGroup.objects.create(title="Unique service category")
        Service.objects.create(group=group, name="Duplicate guard", is_active=False)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Service.objects.create(group=group, name="Duplicate guard", is_active=True)
