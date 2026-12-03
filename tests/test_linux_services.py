from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from core.hud_engine import DEFAULT, HudEngine
from linux.services import PrayerAlerts, Wallpaper, version_key
from linux.session import session_kind
from linux.state import UserState, normalize, write


class Adapter:
    def __init__(self):
        self.current = ("old-light", "old-dark")

    def get(self):
        return self.current

    def set(self, values):
        self.current = values


class LinuxServicesTests(unittest.TestCase):
    def test_portable_backup_excludes_local_fields_and_validates(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = UserState(root / "config", root / "state")
            original = normalize({"City": "Fixture", "AdhanWav": str(root / "fixture.wav"),
                                  "WallpaperFolder": str(root), "Widgets": ["year", "year"]})
            state.save(original)
            self.assertEqual(state.load(), original)
            target = root / "settings-backup.json"
            state.export(target)
            transfer = state.import_file(target)
            self.assertEqual(transfer["Widgets"], ["year"])
            self.assertEqual([transfer[key] for key in ("City", "AdhanWav", "WallpaperFolder")], ["", "", ""])
            with self.assertRaises(ValueError):
                state.save({"WallpaperSeconds": -1})

    def test_corrupt_config_leaves_backup_recovery_available(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings = root / "qabatiya-hud/settings.json"
            settings.parent.mkdir()
            settings.write_text("{", encoding="utf-8")
            with patch.dict("os.environ", {"XDG_CONFIG_HOME": directory, "PYTHONIOENCODING": "utf-8"}):
                process = subprocess.run([sys.executable, "-B", "-m", "linux.qabatiya_hud", "--snapshot"],
                                         capture_output=True, encoding="utf-8")
            self.assertEqual(process.returncode, 0)
            self.assertIn("Defaults are active", process.stderr)
            self.assertEqual(settings.read_text(encoding="utf-8"), "{")

    def test_startup_only_changes_the_managed_launcher(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = UserState(root / "config" / "hud", root / "state")
            state.save({"AutoStart": True})
            launcher, = (root / "config/autostart").glob("*.desktop")
            self.assertIn("TryExec=qabatiya-hud", launcher.read_text(encoding="utf-8"))
            state.save({"AutoStart": False})
            self.assertFalse(launcher.exists())
            launcher.write_text("independent launcher", encoding="utf-8")
            with self.assertRaises(ValueError):
                state.save({"AutoStart": True})
            self.assertEqual(launcher.read_text(encoding="utf-8"), "independent launcher")

    def test_wallpaper_pair_cadence_and_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            picture = root / "a.png"
            picture.touch()
            (root / "b.png").touch()
            adapter = Adapter()
            wall = Wallpaper(adapter, root / "journal.json")
            self.assertTrue(wall.tick(root, 600, 1200))
            expected_uri = picture.resolve().as_uri()
            self.assertEqual(adapter.get(), (expected_uri, expected_uri))
            self.assertFalse(wall.tick(root, 600, 1700))
            self.assertTrue(wall.tick(root, 600, 1800))
            self.assertTrue(wall.recover())
            self.assertEqual(adapter.get(), ("old-light", "old-dark"))
            self.assertFalse(wall.recover())

    def test_wallpaper_external_change_suspends_until_override(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.png").touch()
            adapter = Adapter()
            wall = Wallpaper(adapter, root / "journal.json")
            wall.tick(root, 120, 1000)
            adapter.set(("manual", "manual"))
            self.assertFalse(wall.tick(root, 120, 1300))
            self.assertFalse(wall.tick(root, 120, 1600))
            self.assertEqual(adapter.get(), ("manual", "manual"))
            self.assertTrue(wall.tick(root, 120, 1800, advance=True))
            self.assertTrue(wall.recover())
            self.assertEqual(adapter.get(), ("manual", "manual"))

    def test_pending_wallpaper_recovery_and_manual_override_safety(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = Path(directory) / "journal.json"
            adapter = Adapter()
            wall = Wallpaper(adapter, journal)
            record = {"prior": ["old-light", "old-dark"], "previous": ["last", "last"],
                      "target": "next", "pending": True}
            write(journal, record)
            adapter.set(("next", "last"))
            self.assertTrue(wall.recover())
            write(journal, {**record, "pending": False})
            adapter.set(("next", "last"))
            self.assertFalse(wall.recover())
            self.assertEqual(adapter.get(), ("next", "last"))

    def test_notifications_and_audio_are_deduplicated_separately(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.json"
            snapshot = {"Day1FajrEpoch": 1000, "LocationZone": "Etc/UTC"}
            options = normalize({"Language": "en", "PrayerNotifications": True,
                                 "AdhanWav": str(Path(directory) / "fixture.wav")})
            notify, audio = Mock(), Mock()
            for stamp in (1005, 1020, 2205, 2220):
                PrayerAlerts(path, notify, audio).update(snapshot, options, stamp)
            self.assertEqual([call.args for call in notify.call_args_list], [("Adhan", "Fajr"), ("Iqamah", "Fajr")])
            audio.assert_called_once()

    def test_offline_optional_cards_and_versions(self):
        with patch("update_hud.request_json") as network:
            cards = HudEngine(DEFAULT).display(options=normalize({"Widgets": ["verse", "year", "matches", "markets"]}))["widgets"]
            self.assertEqual(len(cards), 4)
            self.assertIn(cards[1]["total"], (365, 366))
            self.assertEqual(len(cards[3]["lines"]), 7)
            network.assert_not_called()
        self.assertLess(version_key("zorin-v0.1.0-beta.2"), version_key("zorin-v0.1.0"))
        self.assertIsNone(version_key("v0.2.0-beta"))
        with patch.dict("os.environ", {"XDG_SESSION_TYPE": "wayland"}):
            self.assertEqual(session_kind(), "wayland")
