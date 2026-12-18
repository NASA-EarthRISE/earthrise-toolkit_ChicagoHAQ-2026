"""Choose one complete source for map files. Never mix live and demo layers."""
from pathlib import Path

from django.conf import settings

SOURCES = ("clarity", "tempo", "fused")


def data_dir():
    return Path(settings.BASE_DIR) / "dashboard" / "data"


def demo_dir():
    return data_dir() / "demo"


def map_data_dir():
    if settings.MAP_DATA_DIR:
        return Path(settings.MAP_DATA_DIR).expanduser().resolve()
    root = data_dir()
    if any((root / source).exists() for source in SOURCES):
        return root
    if (demo_dir() / ".installed").is_file():
        return demo_dir()
    return root


def map_context(request):
    root = map_data_dir()
    return {"demo_mode": root == demo_dir() or (root / ".pilot").is_file()}
