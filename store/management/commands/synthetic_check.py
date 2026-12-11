import sys
import time

from django.core.management.base import BaseCommand, CommandError

from store import synthetic
from store.errors import StoreError


class Command(BaseCommand):
    help = (
        "Buy a top-up with the probe account for every partner × route × payment type and record the result. "
        "Opens an alert when something fails and closes it when everything passes again."
    )

    def add_arguments(self, parser):
        parser.add_argument("--base-url", help="Check a running server over HTTP, e.g. http://127.0.0.1:8000. "
                            "Without it the check runs inside this process.")
        parser.add_argument("--every", type=int, default=0, metavar="SECONDS",
                            help="Keep running, one check every SECONDS (e.g. 300 for every 5 minutes).")

    def handle(self, *args, base_url=None, every=0, **options):
        while True:
            try:
                run = synthetic.run_check(base_url=base_url)
            except StoreError as exc:
                raise CommandError(exc.message) from exc
            self.report(run)
            if not every:
                if not run.ok:
                    sys.exit(1)
                return
            time.sleep(every)

    def report(self, run):
        line = f"{run.finished_at:%Y-%m-%d %H:%M:%S} {run.target}: {run.checked} checked, {run.failed} failed"
        if run.ok:
            self.stdout.write(self.style.SUCCESS(line))
            return
        self.stdout.write(self.style.ERROR(line))
        for result in run.results.filter(outcome="failed").select_related("partner", "payment_method"):
            self.stdout.write(f"  FAILED {synthetic._label(result)}: {result.detail}")
