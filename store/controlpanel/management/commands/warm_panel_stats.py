from django.core.cache import cache
from django.core.management.base import BaseCommand
from django.utils import timezone

from store.controlpanel.views import dashboard_stats


class Command(BaseCommand):
    help = "Precompute the dashboard statistics for the current day."

    def handle(self, *args, **options):
        today = timezone.localdate()
        cache.set(f"panel-stats:v1:{today}", dashboard_stats(today), 120)
        self.stdout.write("Dashboard statistics refreshed.")
