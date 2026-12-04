from django.test import TestCase

from bookings.models import StaffRole

from .models import Service, ServiceGroup
from .selectors import get_active_quote_roles, get_homepage_service_data


class HomepageSelectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.role = StaffRole.objects.create(name="Selector test role", hourly_rate=40)
        left = ServiceGroup.objects.create(title="Selector left", column=1)
        right = ServiceGroup.objects.create(title="Selector right", column=3)
        Service.objects.create(group=left, name="Selector schema service", role=cls.role)
        Service.objects.create(group=right, name="Selector right-only service", role=cls.role)

    def test_service_data_uses_prefetch_and_excludes_right_column_from_schema(self):
        with self.assertNumQueries(2):
            data = get_homepage_service_data()
            selected_role_names = [
                service.role.name
                for column in data.columns
                for group in column
                for service in group.services.all()
                if service.name == "Selector schema service"
            ]

        self.assertEqual(selected_role_names, ["Selector test role"])
        self.assertIn("Selector schema service", data.schema_service_names)
        self.assertNotIn("Selector right-only service", data.schema_service_names)
        self.assertEqual(len(data.columns), 3)

    def test_quote_role_data_is_loaded_in_one_query(self):
        with self.assertNumQueries(1):
            roles = get_active_quote_roles()

        role = next(role for role in roles if role["id"] == self.role.pk)
        self.assertEqual(role["name"], "Selector test role")
        self.assertEqual(role["rate"], self.role.hourly_rate)
