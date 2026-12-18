"""Optional raw data download, separate from installing or serving maps."""
from datetime import date
from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Download Chicago measurements and/or NASA subsets for an inclusive UTC date range."
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("--start", type=date.fromisoformat, required=True, metavar="YYYY-MM-DD")
        parser.add_argument("--end", type=date.fromisoformat, required=True, metavar="YYYY-MM-DD")
        parser.add_argument("--source", choices=("all", "clarity", "tempo", "merra2"), default="all")
        parser.add_argument("--output", type=Path, default=Path.home() / "ChicagoHAQ-data",
                            help="Parent of raw/ (default: ~/ChicagoHAQ-data)")

    def handle(self, *args, **options):
        start, end = options["start"], options["end"]
        if start > end:
            raise CommandError("--start must be on or before --end.")
        if find_spec("requests") is None:
            raise CommandError("Run python -m pip install -r requirements-processing.txt first.")
        output = options["output"].expanduser().resolve()
        scripts = Path(settings.BASE_DIR) / "data-acquisition"
        sources = ("clarity", "tempo", "merra2") if options["source"] == "all" else [options["source"]]
        for source in sources:
            self.stdout.write(f"Downloading {source} for {start} through {end} UTC")
            if source == "clarity":
                command = [scripts / "download_clarity.py", output]
            else:
                command = [scripts / "download_earthdata.py", output, source]
            try:
                subprocess.run([sys.executable, "-X", "utf8", *command, "--start", str(start),
                                "--days", str((end - start).days + 1)], check=True)
            except subprocess.CalledProcessError as exc:
                raise CommandError(f"{source} download failed. Rerun to resume completed days and scans.") from exc
        self.stdout.write(self.style.SUCCESS(f"Raw data saved under {output / 'raw'}. Viewer files unchanged."))
