"""Exercise the actual bundled data in an isolated directory, without downloads."""
from io import StringIO
from pathlib import Path
import json
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command, CommandError
from django.test import SimpleTestCase

from dashboard.management.commands.load_demo_data import ARCHIVE
from dashboard.map_data import data_dir, demo_dir, map_data_dir


class ViewerDemoTests(SimpleTestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name)
        self.archive = root / "sample-data" / ARCHIVE
        self.archive.parent.mkdir()
        for name in (ARCHIVE, "manifest.json"):
            shutil.copyfile(settings.BASE_DIR / "sample-data" / name, self.archive.parent / name)
        self.enterContext(self.settings(BASE_DIR=root, MAP_DATA_DIR=None))
        self.enterContext(patch("dashboard.views.log_activity"))

    def install(self):
        call_command("load_demo_data", stdout=StringIO())

    def test_install_and_serve_all_layers(self):
        self.install()
        self.install()
        self.assertEqual(map_data_dir(), demo_dir())
        self.assertContains(self.client.get("/map/daily/"), "2025 demo")
        self.assertContains(self.client.get("/export/"), "Demo files")
        self.assertEqual(len(self.client.get("/api/clarity-dates/").json()["dates"]), 7)
        sources = self.client.get("/api/data-status/").json()["sources"]
        self.assertEqual({s["type"]: s["file_count"] for s in sources},
                         {"clarity":25, "tempo":26, "fused":16})
        for kind, index, prefix in [("clarity","dates.json","daily_sensor_"),
                                    ("tempo","TEMPOdates.json","day_"),
                                    ("fused","dates.json","day_")]:
            with self.subTest(source=kind):
                dates = self.client.get(f"/data/{kind}/{index}").json()
                if kind == "fused":
                    self.assertNotIn("2025-09-03", dates["dates"])
                    dates = dates["dates"]
                self.assertIn("2025-09-04", dates)
                name = f"{prefix}2025-09-04.geojson"
                response = self.client.get(f"/data/{kind}/{name}")
                self.assertTrue(json.loads(response.content)["features"])
                listing = self.client.get("/api/list-data-files/", {"source":kind}).json()
                self.assertIn(name, {f["filename"] for f in listing["files"]})
                export = self.client.get("/api/export-data-file/", {"source":kind,"file":name})
                self.assertEqual(response.content, export.content)
        index = demo_dir() / "tempo" / "TEMPOdates.json"
        index.write_text("[]", encoding="utf-8")
        with self.assertRaisesMessage(CommandError, "Unexpected demo contents"):
            self.install()
        self.assertEqual(index.read_text(), "[]")
        index.unlink()
        with self.assertRaisesMessage(CommandError, "Unexpected demo contents"):
            self.install()

    def test_local_files_take_priority_without_mixing(self):
        live = data_dir() / "clarity"
        live.mkdir(parents=True)
        path = live / "dates.json"
        path.write_text('["2024-01-01"]')
        self.install()
        self.assertEqual(map_data_dir(), data_dir())
        self.assertEqual(self.client.get("/api/clarity-dates/").json()["dates"], ["2024-01-01"])
        self.assertEqual(self.client.get("/data/tempo/TEMPOdates.json").status_code, 404)
        self.assertNotContains(self.client.get("/map/daily/"), "2025 demo")
        with self.settings(MAP_DATA_DIR=str(demo_dir())):
            self.assertEqual(map_data_dir(), demo_dir())
        self.assertEqual(path.read_text(), '["2024-01-01"]')

    def test_external_directory_exposes_only_map_products(self):
        root = self.archive.parent / "custom"
        source = root / "tempo"
        source.mkdir(parents=True)
        (source / "notes.txt").write_text("private")
        (source / "TEMPOdates.json").write_text('["2025-09-04"]')
        with self.settings(MAP_DATA_DIR=str(root)):
            files = self.client.get("/api/list-data-files/", {"source":"tempo"}).json()["files"]
            self.assertEqual([f["filename"] for f in files], ["TEMPOdates.json"])
            self.assertEqual(self.client.get("/data/tempo/TEMPOdates.json").json(), ["2025-09-04"])
            self.assertEqual(self.client.get("/data/tempo/notes.txt").status_code, 404)
            response = self.client.get("/api/export-data-file/", {"source":"tempo","file":"notes.txt"})
            self.assertEqual(response.status_code, 404)

    def test_invalid_bundle_or_existing_folder(self):
        self.archive.write_bytes(b"bad archive")
        with self.assertRaisesMessage(CommandError, "checksum"):
            self.install()
        self.assertFalse(demo_dir().exists())
        demo_dir().mkdir()
        with self.assertRaisesMessage(CommandError, "left untouched"):
            self.install()

    def test_optional_downloads_are_explicit_and_inclusive(self):
        with patch("dashboard.management.commands.download_data.find_spec", return_value=True), \
                patch("dashboard.management.commands.download_data.subprocess.run") as run:
            with self.assertRaises(CommandError):
                call_command("download_data", "--start", "2025-09-07", "--end", "2025-09-01")
            run.assert_not_called()
            call_command("download_data", "--start", "2025-09-01", "--end", "2025-09-07",
                         "--source", "clarity", stdout=StringIO())
            run.assert_called_once()
            cmd = run.call_args.args[0]
            self.assertEqual(cmd[3].name, "download_clarity.py")
            self.assertEqual(cmd[-2:], ["--days", "7"])
