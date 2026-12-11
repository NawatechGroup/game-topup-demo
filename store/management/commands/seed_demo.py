from django.core.management.base import BaseCommand

from store import demo_data


class Command(BaseCommand):
    help = "Load or reset the dummy games, products, payment types and users. Safe to run again."

    def handle(self, *args, **options):
        demo_data.load(stdout=self.stdout)
