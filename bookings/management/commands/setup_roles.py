from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create limited staff groups: 'Booking staff' and 'Content editors'."

    def handle(self, *args, **options):
        booking, _ = Group.objects.get_or_create(name="Booking staff")
        codes = [f"{a}_{m}" for m in ("booking", "quoterequest") for a in ("view", "change")]
        codes += [f"{a}_blockeddate" for a in ("view", "add", "change", "delete")]
        codes += ["add_booking", "view_quoteline", "view_eventtype", "view_region"]
        booking.permissions.set(Permission.objects.filter(content_type__app_label="bookings", codename__in=codes))
        editors, _ = Group.objects.get_or_create(name="Content editors")
        editor_models = ("sitesettings", "heroimage", "galleryimage", "partner", "occasioncard", "stat",
                         "servicegroup", "service", "whytile")
        editor_codes = [f"{action}_{model}" for model in editor_models for action in ("view", "add", "change", "delete")]
        editor_codes.remove("delete_sitesettings")
        editor_permissions = Permission.objects.filter(
            content_type__app_label="website", codename__in=editor_codes)
        event_type_permissions = Permission.objects.filter(
            content_type__app_label="bookings",
            codename__in=("view_eventtype", "add_eventtype", "change_eventtype"),
        )
        planning_permissions = Permission.objects.filter(
            content_type__app_label="bookings",
            codename__in=("view_staffrole", "add_staffrole", "change_staffrole", "delete_staffrole",
                          "view_region", "add_region", "change_region", "delete_region"),
        )
        editors.permissions.set(list(editor_permissions) + list(event_type_permissions) + list(planning_permissions))
        self.stdout.write(self.style.SUCCESS("Staff groups are ready."))
