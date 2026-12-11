from django.core.management.base import BaseCommand

from claims import demo_data


class Command(BaseCommand):
    help = "Load the dummy categories and users used by the demo. Safe to run more than once."

    def handle(self, *args, **options):
        demo_data.load(stdout=self.stdout)
