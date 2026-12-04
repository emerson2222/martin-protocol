"""Database selectors for data-heavy homepage sections."""
from typing import NamedTuple

from django.db.models import Prefetch

from bookings.models import StaffRole
from .models import Service, ServiceGroup


class HomepageServiceData(NamedTuple):
    columns: list[list[ServiceGroup]]
    schema_service_names: list[str]


def get_homepage_service_data() -> HomepageServiceData:
    """Load active service groups once, with the services/roles used by the template."""
    groups = list(ServiceGroup.objects.filter(is_active=True).prefetch_related(
        Prefetch(
            "services",
            queryset=Service.objects.filter(is_active=True).select_related("role"),
        )
    ))
    columns = [[group for group in groups if group.column == number] for number in (1, 2, 3)]
    schema_service_names = [
        service.name
        for group in groups if group.column != 3
        for service in group.services.all()
    ]
    return HomepageServiceData(columns, schema_service_names)


def get_active_quote_roles() -> list[dict[str, object]]:
    """Return the JSON-safe role data used to initialize the homepage quote calculator."""
    return [
        {
            "id": role.pk,
            "name": role.name,
            "rate": role.hourly_rate,
            "staff": role.default_staff,
            "hours": role.default_hours,
            "checked": role.selected_by_default,
            "tooltip": role.tooltip,
        }
        for role in StaffRole.objects.filter(is_active=True)
    ]
