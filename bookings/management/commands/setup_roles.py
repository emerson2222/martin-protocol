from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create limited staff groups: 'Booking staff' and 'Content editors'."

    def handle(self, *args, **options):
        booking, _ = Group.objects.get_or_create(name="Booking staff")
        codes = [f"{a}_{m}" for m in ("booking", "quoterequest", "subscriber") for a in ("view", "change")]
        codes += [f"{a}_blockeddate" for a in ("view", "add", "change", "delete")]
        codes += ["add_booking", "view_quoteline", "view_eventtype", "view_region"]
        booking.permissions.set(Permission.objects.filter(content_type__app_label="bookings", codename__in=codes))
        editors, _ = Group.objects.get_or_create(name="Content editors")
        editors.permissions.set(Permission.objects.filter(content_type__app_label="website"))
        self.stdout.write(self.style.SUCCESS("Staff groups are ready."))
