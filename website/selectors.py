"""Database selectors for data-heavy homepage sections."""
from typing import NamedTuple

from django.db.models import Prefetch

from bookings.models import StaffRole
from .models import Service, ServiceGroup


class HomepageServiceData(NamedTuple):
    columns: list[list[ServiceGroup]]
    schema_service_names: list[str]
    groups: list[ServiceGroup]
    cards: list[Service]


class HomepageQuoteData(NamedTuple):
    positions: list[dict[str, object]]
    role_ids_by_code: dict[str, int]


def get_homepage_service_data() -> HomepageServiceData:
    """Load active service groups once, with the services/roles used by the template."""
    groups = list(ServiceGroup.objects.filter(is_active=True).prefetch_related(
        Prefetch(
            "services",
            queryset=Service.objects.filter(is_active=True).select_related(
                "role", "group__default_role", "card_image"
            ),
        )
    ))
    groups = [group for group in groups if group.services.all()]
    columns = [[group for group in groups if group.column == number] for number in (1, 2, 3, 4)]
    schema_service_names = [
        service.name
        for group in groups
        for service in group.services.all()
    ]
    cards = [
        service
        for group in groups
        for service in group.services.all()
        if service.card_title and service.card_image_id and service.card_image.is_active
        and service.card_image.service_group_id == service.group_id
    ]
    return HomepageServiceData(columns, schema_service_names, groups, cards)


def get_homepage_quote_data() -> HomepageQuoteData:
    """Return quote positions and IDs for active roles in one query."""
    roles = list(StaffRole.objects.filter(is_active=True))
    positions = [
        {
            "id": role.pk,
            "name": role.name,
            "rate": role.hourly_rate,
            "staff": role.default_staff,
            "hours": role.default_hours,
            "checked": role.selected_by_default,
            "tooltip": role.tooltip,
        }
        for role in roles
    ]
    role_ids_by_code = {role.code.replace("-", "_"): role.pk for role in roles}
    return HomepageQuoteData(positions, role_ids_by_code)
