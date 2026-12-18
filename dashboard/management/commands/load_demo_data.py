"""Install a local copy of the bundled map week without altering study data."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import tarfile
from tempfile import TemporaryDirectory

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from dashboard.map_data import SOURCES, demo_dir, map_data_dir

ARCHIVE = "chicago-2025-09-01_07.tar.xz"
SHA256 = "8329ca4118b74243714621af8f26d60b23c0bcfaad22926723be62e1291d5d36"


def unpack(bundle, folder):
    with tarfile.open(fileobj=bundle, mode="r|xz") as archive:
        for member in archive:
            source, _, name = member.name.partition("/")
            if (not member.isfile() or source not in SOURCES
                    or not re.fullmatch(r"[A-Za-z0-9_-]+\.(?:geojson|json|csv)", name)):
                raise CommandError(f"Unexpected sample file: {member.name}")
            target = folder / source / name
            target.parent.mkdir(exist_ok=True)
            with archive.extractfile(member) as src, target.open("xb") as dest:
                shutil.copyfileobj(src, dest)


def verify_files(folder):
    """Check names and contents, including installs that already have a marker."""
    path = Path(settings.BASE_DIR) / "sample-data" / "manifest.json"
    expected = json.loads(path.read_text(encoding="utf-8"))
    actual = {}
    for source in SOURCES:
        directory = folder / source
        if directory.is_symlink():
            raise CommandError(f"Unexpected demo contents: {directory}")
        for item in directory.glob("*"):
            if item.is_symlink() or not item.is_file():
                raise CommandError(f"Unexpected demo contents: {item}")
            with item.open("rb") as stream:
                actual[f"{source}/{item.name}"] = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise CommandError(f"Unexpected demo contents. Move {folder} aside and run again.")


class Command(BaseCommand):
    help = "Install the bundled September 1-7, 2025 map demo without downloading anything."
    requires_system_checks = []

    def handle(self, *args, **options):
        target = demo_dir()
        try:
            if target.exists():
                marker = target / ".installed"
                if not marker.is_file() or marker.read_text(encoding="ascii") != SHA256:
                    raise CommandError(f"Existing folder left untouched: {target}")
                verify_files(target)
                self.stdout.write("Demo already installed.")
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                path = Path(settings.BASE_DIR) / "sample-data" / ARCHIVE
                with path.open("rb") as bundle:
                    if hashlib.file_digest(bundle, "sha256").hexdigest() != SHA256:
                        raise CommandError("Demo archive checksum mismatch. Restore it from Git.")
                    bundle.seek(0)
                    # Publish only after every file has been unpacked successfully.
                    with TemporaryDirectory(dir=target.parent) as tmp:
                        staging = Path(tmp) / "demo"
                        staging.mkdir()
                        unpack(bundle, staging)
                        verify_files(staging)
                        (staging / ".installed").write_text(SHA256, encoding="ascii")
                        staging.rename(target)
                self.stdout.write(self.style.SUCCESS(f"Installed demo in {target}"))
        except (OSError, tarfile.TarError) as exc:
            raise CommandError(f"Could not install demo: {exc}") from exc
        if map_data_dir() != target:
            self.stdout.write(self.style.WARNING(
                f"Existing maps in {map_data_dir()} still take priority. "
                f"Set CHICAGO_HAQ_MAP_DATA to {target} to preview the demo."
            ))
        else:
            self.stdout.write("Run python manage.py runserver and open /map/daily/.")
