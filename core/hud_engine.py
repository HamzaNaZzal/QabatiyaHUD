"""Adapt the existing HUD calculations to an isolated desktop cache."""

from dataclasses import asdict, replace
from datetime import datetime
import os
from pathlib import Path
import sys

# The Windows installer copies this resource tree as a unit. Keep the existing
# imports and entry points inside it while both desktops share the data code.
RESOURCES = Path(__file__).resolve().parents[1] / "windows/Skins/QabatiyaHUD/@Resources"
sys.path.insert(0, str(RESOURCES / "Scripts"))

from location import DEFAULT, PRESETS, read_location, resolve_city, zone_for
from extras import MARKETS, extras_snapshot
from update_hud import (IQAMAH, NAMES, PRAYERS, display_time, eastern, load_json, refresh_prayers,
                        refresh_weather, request_json, save_cache, snapshot)


def cache_directory():
    configured = Path(os.environ.get("XDG_CACHE_HOME", ""))
    root = configured if configured.is_absolute() else Path.home() / ".cache"
    return root / "qabatiya-hud"


def lookup_city(query, *, online):
    if not query:
        return DEFAULT
    name = query.strip().casefold()
    for key, city in PRESETS.items():
        if name in (key.casefold(), city.NameAr.casefold()):
            return city
    if not online:
        raise ValueError("Choose a built-in city or enable online city search.")
    return resolve_city(query, request_json)


class HudEngine:
    def __init__(self, location, *, cache_root=None, online=False):
        calendar = RESOURCES / "Calendar"
        self.location = location
        self.zone = zone_for(location, calendar)
        self.hijri = load_json(calendar / "umm_al_qura.json")
        self.cache_root = cache_directory() if cache_root is None else Path(cache_root)
        self.online = online

    def refresh(self, now=None, *, limited=False):
        now = now.astimezone(self.zone) if now is not None else datetime.now(self.zone)
        stamp = now.timestamp()
        if self.online:
            self.cache_root.mkdir(parents=True, exist_ok=True, mode=0o700)
        options = {"cache_root": self.cache_root, "offline": not self.online or limited}
        rows = refresh_prayers(now.date(), stamp, self.location, **options)
        weather = refresh_weather(stamp, self.location, **options)
        return snapshot(now, rows, weather, self.hijri, self.location, offline=not self.online)

    def display(self, now=None, *, options=None, limited=False, data=None):
        now = now.astimezone(self.zone) if now is not None else datetime.now(self.zone)
        data = self.refresh(now, limited=limited) if data is None else data
        options = options or {}
        cards = self.optional_widgets(now, options, limited)
        return {
            "greeting": data["Greeting"], "sunrise": data.get("SunriseLine", data["Sunrise"]),
            "theme": options.get("Appearance", "glass"),
            "widgets": cards,
            "clock": f"{data['Clock']} {data['Period']}",
            "clockValue": data["Clock"], "period": data["Period"], "weatherFresh": bool(data["WeatherFresh"]),
            "date": data["DateLine"],
            "countdown": data["Countdown"],
            "ramadan": data["Ramadan"],
            "weather": data["Weather"],
            "weatherStatus": data["WeatherStatus"],
            "forecastTitle": data["ForecastTitle"],
            "prayers": [
                {"name": data[key + "Name"], "time": data[key], "active": key == data["ActivePrayer"]}
                for key in PRAYERS
            ],
            "forecast": [
                {"day": data[f"ForecastDay{i}"], "description": data[f"ForecastDesc{i}"],
                 "high": data[f"ForecastMax{i}"], "low": data[f"ForecastMin{i}"]}
                for i in range(1, 6)
            ],
        }


    def optional_widgets(self, now, options, limited):
        enabled = set(options.get("Widgets", ()))
        if not enabled:
            return []
        extra = extras_snapshot(
            now, self.cache_root, load_json, save_cache, request_json, eastern, display_time,
            not self.online or limited, options=options, enabled=enabled, render_image=False,
        )
        total = now.date().replace(month=12, day=31).timetuple().tm_yday
        day = now.timetuple().tm_yday
        widgets = {
            "verse": {"title": "آية وحديث", "kind": "verse",
                      "lines": [extra[k] for k in ("VerseLine", "VerseSource", "HadithLine", "HadithSource")]},
            "year": {"title": "أيام السنة", "lines": [extra["YearMessage"]], "total": total, "current": day},
            "matches": {"title": "مباريات اليوم", "lines": [extra["MatchStatus"], *(
                f"{extra[f'MatchName{i}']}  {extra[f'MatchTime{i}']}" for i in range(1, 5)
                if extra[f"MatchName{i}"])]},
            "markets": {"title": "الأسواق", "lines": [extra["MarketStatus"], *(
                f"{label}  {extra[key + 'Quote']}" for key, label in
                zip(MARKETS, ("الذهب", "الفضة", "الدولار / الشيكل", "إس آند بي", "ناسداك", "داو جونز")))]},
        }
        return [widgets[key] for key in options["Widgets"]]


def configured_engine(options, *, limited=False):
    query = options["City"].strip()
    try:
        city = lookup_city(query, online=False)
    except ValueError:
        hint_path = cache_directory() / "selected-city.json"
        hint = load_json(hint_path)
        if hint.get("query") == query.casefold() and hint.get("location"):
            city = read_location(hint["location"])
        elif limited:
            city = DEFAULT
        else:
            city = lookup_city(query, online=options["Online"])
            hint_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            save_cache(hint_path, {"query": query.casefold(), "location": asdict(city)})
    if options["Method"]:
        city = replace(city, Method=options["Method"])
    return HudEngine(city, online=options["Online"])
