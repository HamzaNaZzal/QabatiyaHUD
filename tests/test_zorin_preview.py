from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core.hud_engine import HudEngine, cache_directory, lookup_city


class HudEngineTests(unittest.TestCase):
    def test_offline_desktop_does_not_request_network_or_create_cache(self):
        with TemporaryDirectory() as directory, patch("update_hud.request_json") as request:
            cache = Path(directory) / "empty"
            engine = HudEngine(lookup_city("Jenin", online=False), cache_root=cache)
            now = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
            data = engine.display(now)
            self.assertEqual(data["clock"], "١٢:٠٠ م")
            self.assertEqual(len(data["prayers"]), 6)
            self.assertEqual(len(data["forecast"]), 5)
            request.assert_not_called()
            self.assertFalse(cache.exists())

    def test_online_desktop_uses_its_own_cache(self):
        with TemporaryDirectory() as directory, patch(
            "update_hud.request_json", side_effect=OSError("offline fixture"),
        ) as request:
            cache = Path(directory) / "cache"
            location = lookup_city("Jenin", online=False)
            now = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
            data = HudEngine(location, cache_root=cache, online=True).refresh(now)
            self.assertEqual(data["PrayerSource"], "Solar")
            request_count = request.call_count
            self.assertEqual(request_count, 3)
            HudEngine(location, cache_root=cache, online=True).refresh(now)
            self.assertEqual(request.call_count, request_count)
            self.assertTrue((location.cache_root(cache) / "weather_cache.json").is_file())
            self.assertTrue((location.cache_root(cache) / "prayer_cache.json").is_file())

    def test_cache_home_and_offline_city_validation(self):
        with TemporaryDirectory() as directory, patch.dict("os.environ", {"XDG_CACHE_HOME": directory}):
            self.assertEqual(cache_directory(), Path(directory) / "qabatiya-hud")
        with patch("core.hud_engine.request_json") as request:
            self.assertEqual(lookup_city("جنين", online=False).NameAr, "جنين")
            with self.assertRaises(ValueError):
                lookup_city("Fictional City", online=False)
            request.assert_not_called()
