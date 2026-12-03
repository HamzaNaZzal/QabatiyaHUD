from contextlib import ExitStack
from datetime import date, datetime
from pathlib import Path
import copy
import json
import os
import re
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
RESOURCES = ROOT / "windows" / "Skins" / "QabatiyaHUD" / "@Resources"
sys.path.insert(0, str(RESOURCES / "Scripts"))
import update_hud as hud
import extras
import location
from preferences import read_preferences, normalize
from wallpaper_rotation import rotate
from backdrop import grid


class HudTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="Qabatiya test العربية ")
        self.addCleanup(self.tmp.cleanup)
        self.resources = Path(self.tmp.name)
        self.zone = location.zone_for(location.DEFAULT, RESOURCES / "Calendar")
        self.table = hud.load_json(RESOURCES / "Calendar" / "umm_al_qura.json")

    def test_offline_countdowns_and_dates(self):
        day = date(2026, 12, 3)
        entry = hud.day_state(day, {}, {}, self.table, location.DEFAULT, self.zone)
        self.assertEqual(entry["PrayerSource"], "Solar")
        self.assertIn("٢٠٢٦", entry["DateLine"])
        self.assertIn("هـ", entry["DateLine"])
        self.assertRegex(entry["Ramadan"], r"رمضان.+[٠-٩]")
        near = datetime.fromtimestamp(entry["MaghribEpoch"]-300, self.zone)
        now = datetime.fromtimestamp(entry["MaghribEpoch"], self.zone)
        self.assertEqual(hud.countdown_snapshot(near, [entry]), ("أذان المغرب بعد ٥ دقائق", "Maghrib"))
        self.assertTrue(hud.countdown_snapshot(now, [entry])[0].startswith("إقامة المغرب"))

    def test_ramadan_first_day(self):
        for offset in range(31):
            day = date(2027, 2, offset+1) if offset < 28 else date(2027, 3, offset-27)
            hijri = hud.hijri_for(day, self.table)
            if hijri[1:] == (9, 1):
                self.assertIn("١", hud.ramadan_message(day, hijri, self.table, {}))
                return
        self.fail("The bundled calendar lacks 1 Ramadan in the expected range")

    def test_city_fallback_and_separate_caches(self):
        oslo = {"name": "أوسلو", "latitude": 59.91, "longitude": 10.75,
                "timezone": "Europe/Oslo", "country_code": "NO"}
        requests = []
        def fetch(url):
            requests.append(url)
            return {"results": [] if "language=ar" in url else [oslo]}
        selected = location.resolve_city("Oslo", fetch)
        self.assertEqual(len(requests), 2)
        self.assertEqual(selected.Method, 3)
        self.assertNotEqual(selected.cache_root(self.resources), location.DEFAULT.cache_root(self.resources))
        zone = location.zone_for(selected, RESOURCES / "Calendar")
        day = date(2026, 6, 21)
        self.assertEqual(set(hud.solar_times(day, selected, zone)), set(hud.PRAYERS))

    def test_weather_failure_uses_cache(self):
        target = self.resources / "weather_cache.json"
        hud.save_cache(target, {"attempted": 1, "fetched": 1, "data": {"current": {"temperature_2m": 12}}})
        with patch.object(hud, "CACHE", self.resources), patch.object(hud, "OFFLINE", False), \
             patch.object(hud, "request_json", side_effect=OSError("offline")):
            data = hud.refresh_weather(2000, location.DEFAULT)
        self.assertEqual(data["data"]["current"]["temperature_2m"], 12)
        self.assertEqual(data["fetched"], 1)
        self.assertEqual(data["attempted"], 2000)

    def test_full_offline_snapshot_unicode_path(self):
        with ExitStack() as stack:
            for key, value in {
                "RESOURCES": self.resources, "CACHE": self.resources / "Cache", "CALENDAR": RESOURCES / "Calendar",
                "LOCATION": self.resources / "State/location.json", "STATE": self.resources / "State/live_data.inc",
                "OFFLINE": True,
            }.items():
                stack.enter_context(patch.object(hud, key, value))
            stack.enter_context(patch.object(hud, "wallpaper_sample", return_value={}))
            stack.enter_context(patch.object(hud, "rotate", return_value=None))
            net = stack.enter_context(patch.object(hud, "request_json", side_effect=AssertionError("network")))
            hud.main(location.DEFAULT)
        net.assert_not_called()
        data = (self.resources / "State/live_data.inc").read_text(encoding="utf-16")
        self.assertIn("WeatherFresh=0", data)
        self.assertIn("ForecastDay5=", data)
        self.assertIn("Ramadan=", data)
        self.assertIn("VerseLine=", data)
        self.assertIn("MarketStatus=", data)

    def test_rotation_interval_and_single_apply(self):
        import wallpaper_rotation as rotation
        state = self.resources / "State"
        state.mkdir()
        for name in ("a.jpg", "b.jpg"):
            (self.resources / name).write_bytes(b"fixture")
        hud.save_cache(state / "wallpaper_state.json", {"image":"a.jpg", "applied_at":1000, "interval_seconds":1200})
        with patch.object(rotation, "WALLPAPERS", self.resources), patch.object(rotation.time, "time", return_value=1500):
            self.assertEqual(rotate(self.resources, hud.load_json, hud.save_cache, hud.write_state, interval=1200).name, "a.jpg")
            with patch.object(rotation, "Wallpaper") as desktop, patch.object(rotation, "apply_picture") as set_picture:
                self.assertEqual(rotate(self.resources, hud.load_json, hud.save_cache, hud.write_state,
                                        advance=True, interval=1200).name, "b.jpg")
                set_picture.assert_called_once_with(desktop.return_value, self.resources / "b.jpg")

    def test_custom_wallpaper_ownership_excludes_unselected_files_in_same_folder(self):
        import wallpaper_recovery as recovery
        import wallpaper_rotation as rotation
        folder = self.resources / "صور مخصصة"
        folder.mkdir()
        folder = folder.resolve()
        for name in ("a.jpg", "b.jpg"):
            (folder / name).touch()
        desktop = unittest.mock.Mock()
        desktop.monitors = []
        with ExitStack() as stack:
            stack.enter_context(patch.object(rotation, "Wallpaper", return_value=desktop))
            apply = stack.enter_context(patch.object(rotation, "apply_picture"))
            chosen = rotate(self.resources, hud.load_json, hud.save_cache, hud.write_state, folder=str(folder))
        apply.assert_called_once_with(desktop, folder / "a.jpg")
        self.assertEqual(chosen, folder / "a.jpg")
        journal = self.resources / "State/wallpaper_state.json"
        desktop.monitors = [(None, str(chosen))]
        self.assertTrue(recovery.owned_picture(desktop, [str(chosen)], journal))
        desktop.monitors = [(None, str(folder / "b.jpg"))]
        self.assertFalse(recovery.owned_picture(desktop, [str(folder / "b.jpg")], journal))

    def test_alert_deduplicates_and_plays_local_wav_once(self):
        from prayer_alerts import queue_alert, play_alert
        journal = self.resources / "State/prayer-alert.json"
        wav = self.resources / "الأذان.wav"
        wav.touch()
        names = {"Fajr": "الفجر"}
        prefs = normalize({"AdhanWav": str(wav)}, strict=True)
        with patch("prayer_alerts.winsound") as sound:
            sound.SND_FILENAME = 1
            sound.SND_ASYNC = 2
            sound.SND_NODEFAULT = 4
            queue_alert(200, [{"FajrEpoch": 200}], names, "zone", hud.load_json, hud.save_cache, journal)
            queue_alert(210, [{"FajrEpoch": 200}], names, "zone", hud.load_json, hud.save_cache, journal)
            play_alert(self.resources, prefs, hud.load_json, hud.save_cache, 210)
            play_alert(self.resources, prefs, hud.load_json, hud.save_cache, 220)
            sound.PlaySound.assert_called_once_with(str(wav), 7)
        self.assertEqual(hud.load_json(journal)["id"], "zone:Fajr:200")

    def test_preferences_transfer_and_modes(self):
        from desktop_modes import low_activity
        saved = normalize({"Appearance": "auto", "BatterySaving": True}, strict=True)
        self.assertEqual(saved["Scale"], 1.0)
        self.assertFalse(low_activity(saved, lambda: False))
        self.assertTrue(low_activity(saved, lambda: True))
        self.assertTrue(low_activity(normalize({"GamingMode": True}), lambda: False))
        self.assertEqual(hud.glass_colors(145, appearance="light")["White"], "22,26,34,250")
        self.assertEqual(hud.glass_colors(145)["White"], "255,255,255,250")
        for bad in ({"WallpaperFolder": "relative"}, {"AdhanWav": "c:/test.mp3"}, {"GamingMode": 1}, {"bad": 0}):
            with self.assertRaises(ValueError):
                normalize(bad, strict=True)

    def test_year_image_and_settings_bounds(self):
        image = self.resources / "year.png"
        extras.year_png(image, 366, 366)
        self.assertEqual(struct.unpack_from(">II", image.read_bytes(), 16), (536, 109))
        hud.save_cache(self.resources / "State" / "preferences.json",
                       {"WallpaperSeconds": 999999, "Method": 100, "Language": "en", "WallpaperEnabled": False})
        settings = read_preferences(self.resources)
        self.assertEqual((settings["WallpaperSeconds"], settings["Method"], settings["Language"], settings["WallpaperEnabled"]),
                         (600, 0, "en", False))

    def test_optional_feed_parsers_and_palette(self):
        quote = extras.quote_feed("^GSPC", lambda _: {"chart": {"result": [{"meta": {
            "regularMarketPrice": 123.45, "regularMarketTime": 123456}}]}})
        self.assertEqual(quote["value"], 123.45)
        now = datetime(2026, 12, 3, 17, 0, tzinfo=self.zone)
        match = {"idEvent": "1", "strHomeTeam": "A", "strAwayTeam": "B", "strTimestamp": "2026-12-03T18:00:00Z"}
        self.assertEqual(len(extras.fixture_feed(now, {}, lambda _: {"events": [match]})), 1)
        self.assertEqual(hud.glass_colors(20)["Glass"], "255,255,255,22")
        self.assertEqual(hud.glass_colors(200)["Glass"], "255,255,255,34")

    def test_rainmeter_encodings_and_assets(self):
        for path in ROOT.joinpath("windows").rglob("*"):
            if path.suffix.lower() in (".ini", ".inc", ".lua"):
                self.assertTrue(path.read_bytes().startswith(b"\xff\xfe"), path.name)
        self.assertTrue((ROOT/"assets/preview.png").read_bytes().startswith(b"\x89PNG"))
        manifest = hud.load_json(ROOT/"wallpapers/manifest.json")
        self.assertEqual(len({row["file"] for row in manifest["wallpapers"]}), 85)
        for row in manifest["wallpapers"]:
            self.assertRegex(row["sha256"], r"^[0-9a-fA-F]{64}$")


if __name__ == "__main__":
    unittest.main()
