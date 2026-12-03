"""Refresh QabatiyaHUD's atomic snapshot and persistent API caches."""
from dataclasses import replace
from datetime import date, datetime, timedelta
import json
import math
import re
import os
import sys
import subprocess
import time
import argparse
import shutil
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from location import DEFAULT, PRESETS, location_json, read_location, resolve_city, update_lock, zone_for
from extras import extras_snapshot, wallpaper_sample
from backdrop import run_sampler
from wallpaper_rotation import rotate
from preferences import read_preferences
from desktop_modes import low_activity, effective_appearance
from prayer_alerts import queue_alert, play_alert

RESOURCES = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(RESOURCES, "Cache")
STATE = os.path.join(RESOURCES, "State", "live_data.inc")
LOCATION = Path(RESOURCES) / "State" / "location.json"
CALENDAR = Path(RESOURCES) / "Calendar"

PRAYERS = ("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha")
IQAMAH = {"Fajr": 20, "Dhuhr": 15, "Asr": 15, "Maghrib": 10, "Isha": 15}
NAMES = dict(zip(PRAYERS, ("الفجر", "الشروق", "الظهر", "العصر", "المغرب", "العشاء")))
DIGITS = str.maketrans("0123456789-", "٠١٢٣٤٥٦٧٨٩−")
WEEKDAYS = "الاثنين الثلاثاء الأربعاء الخميس الجمعة السبت الأحد".split()
MONTHS = "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر".split()
HIJRI_MONTHS = (
    "محرم", "صفر", "ربيع الأول", "ربيع الآخر", "جمادى الأولى", "جمادى الآخرة",
    "رجب", "شعبان", "رمضان", "شوال", "ذو القعدة", "ذو الحجة",
)
WMO = {
    0: "صافي", 1: "صافي غالباً", 2: "غائم جزئياً", 3: "غائم",
    45: "ضباب", 48: "ضباب متجمد", 51: "رذاذ خفيف", 53: "رذاذ", 55: "رذاذ كثيف",
    56: "رذاذ متجمد", 57: "رذاذ متجمد", 61: "مطر خفيف", 63: "ماطر", 65: "مطر غزير",
    66: "مطر متجمد", 67: "مطر متجمد", 71: "ثلج خفيف", 73: "تساقط الثلوج",
    75: "ثلج كثيف", 77: "حبيبات ثلجية", 80: "زخات خفيفة", 81: "زخات مطر",
    82: "زخات غزيرة", 85: "زخات ثلجية", 86: "زخات ثلجية غزيرة",
    95: "عواصف رعدية", 96: "رعد وبَرَد", 99: "رعد وبَرَد غزير",
}
OFFLINE = os.environ.get("QABATIYAHUD_OFFLINE") == "1"


def eastern(value):
    return str(value).translate(DIGITS)


def display_time(value):
    hour, minute = map(int, value.split(":"))
    return f"{eastern(hour % 12 or 12)}:{eastern(f'{minute:02d}')} {'ص' if hour < 12 else 'م'}"


def load_json(path):
    try:
        with open(path, encoding="utf-8") as source:
            value = json.load(source)
            return value if isinstance(value, dict) else {}
    except (FileNotFoundError, ValueError):
        return {}


def atomic_write(path, value, encoding):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = f"{path}.{os.getpid()}.tmp"
    try:
        with open(temporary, "w", encoding=encoding, newline="\n") as target:
            target.write(value)
        os.replace(temporary, path)
        return True
    except PermissionError:
        # A renderer or scanner may have the old snapshot open on Windows.
        if not os.path.isfile(path):
            raise
        return False
    finally:
        if os.path.isfile(temporary):
            os.unlink(temporary)


def save_cache(path, value):
    atomic_write(path, json.dumps(value, ensure_ascii=False, separators=(",", ":")), "utf-8")


def request_json(url):
    request = Request(url, headers={"User-Agent": "QabatiyaHUD/1.0", "Accept": "application/json"})
    with urlopen(request, timeout=5) as response:
        payload = response.read(2_000_001)
        if len(payload) > 2_000_000:
            raise ValueError("Unexpectedly large data response")
        return json.loads(payload)


def minutes(value):
    hour, minute = map(int, value.split(":"))
    if not (0 <= hour < 24 and 0 <= minute < 60):
        raise ValueError("Invalid time")
    return hour * 60 + minute


def next_month(day):
    return (day.replace(day=28) + timedelta(days=4)).replace(day=1)


def fetch_month(month, location):
    params = {"latitude": location.Lat, "longitude": location.Lon, "method": location.Method,
              "school": 0, "timezonestring": location.Timezone, "calendarMethod": "UAQ"}
    url = f"https://api.aladhan.com/v1/calendar/{month.year}/{month.month}?" + urlencode(params)
    result = {}
    payload = request_json(url)
    if payload["code"] != 200:
        raise ValueError("Aladhan calendar request failed")
    for item in payload["data"]:
        day = datetime.strptime(item["date"]["gregorian"]["date"], "%d-%m-%Y").date()
        timings = {name: item["timings"][name].split()[0] for name in PRAYERS}
        for value in timings.values():
            minutes(value)
        hijri = item["date"]["hijri"]
        result[day.isoformat()] = {
            "times": timings,
            "hijri": [int(hijri["year"]), int(hijri["month"]["number"]), int(hijri["day"])],
        }
    limit = next_month(month)
    if set(result) != {(month + timedelta(days=i)).isoformat() for i in range((limit - month).days)}:
        raise ValueError("Incomplete Aladhan month")
    return result


def refresh_prayers(today, timestamp, location, force=False, *, cache_root=None, offline=None):
    offline = OFFLINE if offline is None else offline
    path = location.cache_root(CACHE if cache_root is None else cache_root) / "prayer_cache.json"
    cache = load_json(path)
    months = cache.get("months", {})
    attempts = cache.get("attempts", {})
    changed = False
    current = today.replace(day=1)
    upcoming = next_month(current)
    for month in (current, upcoming):
        key = month.strftime("%Y-%m")
        if offline or (not force and (key in months or timestamp - attempts.get(key, 0) < 900)):
            continue
        attempts[key] = timestamp
        changed = True
        try:
            months[key] = fetch_month(month, location)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
    if changed:
        previous = (current - timedelta(days=1)).strftime("%Y-%m")
        keep = {previous, current.strftime("%Y-%m"), upcoming.strftime("%Y-%m")}
        save_cache(path, {
            "method": location.Method,
            "timezone": location.Timezone,
            "months": {key: value for key, value in months.items() if key in keep},
            "attempts": {key: value for key, value in attempts.items() if key in keep},
        })
    return {day: row for month in months.values() for day, row in month.items()}


def solar_times(day, location, zone):
    """NOAA solar declination and equation of time, standard shadow-length Asr."""
    offset = datetime(day.year, day.month, day.day, 12, tzinfo=zone).utcoffset()
    days_in_year = (date(day.year + 1, 1, 1) - date(day.year, 1, 1)).days
    gamma = 2 * math.pi * (day.timetuple().tm_yday - 1) / days_in_year
    eq_time = 229.18 * (
        0.000075 + 0.001868 * math.cos(gamma) - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2 * gamma) - 0.040849 * math.sin(2 * gamma)
    )
    declination = (
        0.006918 - 0.399912 * math.cos(gamma) + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2 * gamma) + 0.000907 * math.sin(2 * gamma)
        - 0.002697 * math.cos(3 * gamma) + 0.001480 * math.sin(3 * gamma)
    )
    latitude = math.radians(max(-89.99, min(89.99, location.Lat)))
    solar_noon = 720 - 4 * location.Lon - eq_time + offset.total_seconds() / 60

    def angle_minutes(elevation):
        cosine = (
            (math.sin(math.radians(elevation)) - math.sin(latitude) * math.sin(declination))
            / (math.cos(latitude) * math.cos(declination))
        )
        return 4 * math.degrees(math.acos(cosine))

    try:
        twilight = angle_minutes(-18)
        horizon = angle_minutes(-0.833)
    except ValueError:
        # Estimate missing polar twilight using a reference latitude in the same hemisphere.
        latitude = math.copysign(math.radians(45), latitude)
        twilight = angle_minutes(-18)
        horizon = angle_minutes(-0.833)
    asr_altitude = math.degrees(math.atan(1 / (1 + math.tan(abs(latitude - declination)))))
    values = (
        solar_noon - twilight, solar_noon - horizon, solar_noon,
        solar_noon + angle_minutes(asr_altitude), solar_noon + horizon + (5 if location.Method == 23 else 0), solar_noon + twilight,
    )
    result = {}
    for name, value in zip(PRAYERS, values):
        hour, minute = divmod(round(value) % 1440, 60)
        result[name] = f"{hour:02d}:{minute:02d}"
    return result


def refresh_weather(timestamp, location, force=False, *, cache_root=None, offline=None):
    offline = OFFLINE if offline is None else offline
    path = location.cache_root(CACHE if cache_root is None else cache_root) / "weather_cache.json"
    cache = load_json(path)
    if not offline and (force or timestamp - cache.get("attempted", 0) >= 900):
        cache["attempted"] = timestamp
        try:
            params = {
                "latitude": location.Lat, "longitude": location.Lon, "timezone": location.Timezone,
                "current": "temperature_2m,weather_code,is_day",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,sunrise", "forecast_days": 5,
            }
            data = request_json("https://api.open-meteo.com/v1/forecast?" + urlencode(params))
            current = data["current"]
            daily = data["daily"]
            if current["temperature_2m"] is None or current["weather_code"] is None:
                raise ValueError("Incomplete current weather")
            if any(len(daily[key]) != 5 for key in (
                "time", "weather_code", "temperature_2m_max", "temperature_2m_min", "sunrise",
            )):
                raise ValueError("Incomplete weather forecast")
            cache.update(fetched=timestamp, data=data)
        except (OSError, ValueError, KeyError, TypeError):
            pass
        save_cache(path, cache)
    return cache


def civil_start(index):
    year, month = divmod(index, 12)
    year += 1
    return 227015 + (year - 1) * 354 + (3 + 11 * year) // 30 + (59 * month + 1) // 2


def calendar_start(index, table):
    if not isinstance(table.get("firstYear"), int) or not isinstance(table.get("starts"), list):
        return civil_start(index)
    first = (table["firstYear"] - 1) * 12
    position = index - first
    if 0 <= position < len(table["starts"]):
        return table["starts"][position]
    return civil_start(index)


def hijri_for(day, table):
    ordinal = day.toordinal()
    estimated_year = (30 * (ordinal - 227015) + 10646) // 10631
    index = (estimated_year - 1) * 12
    while calendar_start(index, table) > ordinal:
        index -= 1
    while calendar_start(index + 1, table) <= ordinal:
        index += 1
    year, month = divmod(index, 12)
    return year + 1, month + 1, ordinal - calendar_start(index, table) + 1


def ramadan_message(day, hijri, table, prayer_rows):
    year, month, day_of_month = hijri
    if month == 9:
        return f"رمضان مبارك • اليوم {eastern(day_of_month)}"
    target_year = year + (month > 9)
    first = next((
        date.fromisoformat(key).toordinal() for key, row in prayer_rows.items()
        if row["hijri"] == [target_year, 9, 1]
    ), calendar_start((target_year - 1) * 12 + 8, table))
    remaining = eastern(first - day.toordinal())
    return f"باقي على شهر رمضان {remaining} يوماً"


def day_state(day, weather, prayer_rows, table, location, zone):
    row = prayer_rows.get(day.isoformat())
    timings = row["times"] if row else solar_times(day, location, zone)
    hijri = row["hijri"] if row else hijri_for(day, table)
    year, month, hijri_day = hijri
    weekday, gregorian_month = WEEKDAYS[day.weekday()], MONTHS[day.month - 1]
    weather_days = weather.get("daily", {})
    sunrise = timings["Sunrise"]
    if day.isoformat() in weather_days.get("time", []):
        index = weather_days["time"].index(day.isoformat())
        weather_sunrise = weather_days["sunrise"][index]
        if weather_sunrise:
            sunrise = weather_sunrise.split("T")[1][:5]
    values = {
        "Date": day.isoformat(),
        "DateLine": eastern(f"{weekday}، {hijri_day} {HIJRI_MONTHS[month - 1]} {year} هـ") +
                    "  –  " + eastern(f"{day.day} {gregorian_month} {day.year}"),
        "Ramadan": ramadan_message(day, hijri, table, prayer_rows),
        "SunriseLine": f"الشروق {display_time(sunrise)}",
        "PrayerSource": "Aladhan" if row else "Solar",
    }
    calendar_day, preceding = day, -1
    for name, value in timings.items():
        clock_minutes = minutes(value)
        if clock_minutes < preceding:
            calendar_day += timedelta(days=1)
        preceding = clock_minutes
        moment = datetime.combine(calendar_day, datetime.strptime(value, "%H:%M").time(), zone)
        values[name] = display_time(value)
        values[name + "Epoch"] = int(moment.timestamp())
    return values


def countdown_snapshot(now, days):
    epoch = int(now.timestamp())
    candidates = sorted(
        (day[name + "Epoch"], name, day[name])
        for day in days for name in IQAMAH
    )
    for start, name, label in candidates:
        if start <= epoch < start + IQAMAH[name] * 60:
            count = math.ceil((start + IQAMAH[name] * 60 - epoch) / 60)
            return countdown_text("إقامة", name, count), name
        if start > epoch:
            count = math.ceil((start - epoch) / 60)
            if count <= 60:
                return countdown_text("أذان", name, count), name
            return f"الصلاة القادمة: {NAMES[name]} {label}", name
    return "مواقيت الصلاة", ""


def countdown_text(event, name, count):
    if count == 1:
        suffix = "دقيقة"
    elif count == 2:
        suffix = "دقيقتين"
    else:
        unit = "دقائق" if 3 <= count <= 10 else "دقيقة"
        suffix = f"{eastern(count)} {unit}"
    return f"{event} {NAMES[name]} بعد {suffix}"


def temperature(value):
    return "—" if value is None else f"{eastern(round(value))}°"


def snapshot(now, rows, weather, table, location, on_days=None, *, offline=None):
    offline = OFFLINE if offline is None else offline
    current_day = now.date()
    data = weather.get("data", {})
    zone = now.tzinfo
    days = [day_state(current_day + timedelta(days=i), data, rows, table, location, zone)
            for i in (-1, 0, 1, 2)]
    if on_days:
        on_days(days[:2])
    local_offsets = [
        int(datetime.fromtimestamp(now.timestamp() + seconds, zone).utcoffset().total_seconds())
        for seconds in (0, 86400)
    ]
    offset_transition = 0
    if local_offsets[0] != local_offsets[1]:
        start = int(now.timestamp())
        end = start + 86400
        while end - start > 1:
            mid = (start + end) // 2
            offset = datetime.fromtimestamp(mid, zone).utcoffset().total_seconds()
            if offset == local_offsets[0]:
                start = mid
            else:
                end = mid
        offset_transition = end
    current_weather = data.get("current", {})
    number = temperature(current_weather.get("temperature_2m"))
    weather_line = (
        f"{WMO.get(current_weather.get('weather_code'), 'طقس متغير')} في {location.NameAr}، \u202a{number}\u202c"
        if current_weather else f"الطقس في {location.NameAr} غير متاح"
    )
    fresh = (
        weather.get("fetched", 0) >= weather.get("attempted", 0)
        and now.timestamp() - weather.get("fetched", 0) < 1320 and not offline
    )
    countdown, active = countdown_snapshot(now, days)
    values = {
        **days[1], "Countdown": countdown, "ActivePrayer": active,
        "Greeting": "صباح الخير" if now.hour < 12 else "مساء الخير",
        "Clock": display_time(now.strftime("%H:%M")).split()[0],
        "Period": "ص" if now.hour < 12 else "م",
        "Offset": local_offsets[0], "NextOffset": local_offsets[1],
        "OffsetTransition": offset_transition,
        "Weather": weather_line, "WeatherTemperature": number,
        "LocationName": location.NameAr, "LocationZone": location.Timezone,
        "LocationMethod": location.Method, "LocationCountry": location.CountryCode,
        "ForecastTitle": f"طقس {location.NameAr} للأيام الخمسة القادمة",
        "WeatherFresh": int(fresh),
        "WeatherStatus": "متزامن" if fresh else "بيانات محفوظة" if current_weather else "غير متاح",
        "WeatherCode": current_weather.get("weather_code", ""),
        "WeatherIsDay": current_weather.get("is_day", ""),
    }
    for key, name in NAMES.items():
        values[key + "Name"] = name
        if key in IQAMAH:
            values[key + "Iqamah"] = IQAMAH[key]
    for index, day in enumerate(days):
        values.update({f"Day{index}{key}": value for key, value in day.items()})
    daily = data.get("daily", {})
    dates = daily.get("time", [])
    for day_number in range(1, 6):
        day = current_day + timedelta(days=day_number - 1)
        key = day.isoformat()
        label = WEEKDAYS[day.weekday()]
        description, high, low = "غير متاح", "—", "—"
        if key in dates:
            index = dates.index(key)
            description = WMO.get(daily["weather_code"][index], "طقس متغير")
            high = temperature(daily["temperature_2m_max"][index])
            low = temperature(daily["temperature_2m_min"][index])
        values.update({
            f"ForecastDay{day_number}": label, f"ForecastDesc{day_number}": description,
            f"ForecastMax{day_number}": high, f"ForecastMin{day_number}": low,
        })
    return values


def glass_colors(luminance, blend=None, appearance="glass"):
    # White glass throughout. Crossfade its alpha as the background brightens.
    progress = (1 if luminance > 155 else 0) if blend is None else blend
    frost = f"255,255,255,{round(22 + 12 * progress)}"
    rim = "255,255,255,70"
    text = "255,255,255,250"
    shadow = "0,0,0,165"
    gold = "245,205,110,255"
    active = "255,255,255,62"
    if appearance == "light":
        frost, active, rim = "255,255,255,115", "255,255,255,175", "255,255,255,130"
        text, shadow, gold = "22,26,34,250", "255,255,255,100", "125,73,7,255"
    elif appearance == "dark":
        frost, active, rim = "20,25,35,74", "26,32,44,120", "255,255,255,85"
    return {
        "Glass": frost, "PillGlass": frost, "QuietFill": frost,
        "GlassBorder": rim, "PillBorder": rim, "QuietBorder": rim,
        "ActiveFill": active, "ActiveBorder": rim,
        "White": text, "Secondary": text, "QuietText": text, "ActiveText": text,
        "Warm": gold, "TextShadow": shadow,
    }


def main(location, force=False, next_wallpaper=False):
    preferences = read_preferences(RESOURCES)
    limited = low_activity(preferences)
    appearance = effective_appearance(preferences["Appearance"])
    effective = replace(location, Method=preferences["Method"]) if preferences["Method"] else location
    try:
        if next_wallpaper and not preferences["WallpaperEnabled"]:
            raise OSError("Wallpaper integration is disabled in settings.")
        picture = (rotate(RESOURCES, load_json, save_cache, write_state, advance=next_wallpaper,
                          interval=preferences["WallpaperSeconds"], folder=preferences["WallpaperFolder"])
                   if preferences["WallpaperEnabled"] and (not limited or next_wallpaper) else None)
    except (OSError, ValueError) as error:
        if next_wallpaper:
            raise
        print(f"Wallpaper rotation delayed: {error}", file=sys.stderr)
        picture = None
    now = datetime.now(zone_for(location, CALENDAR))
    timestamp = int(now.timestamp())
    rows = refresh_prayers(now.date(), timestamp, effective, force=force)
    weather = refresh_weather(timestamp, location, force=force)
    table = load_json(CALENDAR / "umm_al_qura.json")
    def alert(days):
        if preferences["PrayerNotifications"] or preferences["AdhanWav"]:
            try:
                queue_alert(timestamp, days, {key: NAMES[key] for key in IQAMAH}, location.Timezone,
                            load_json, save_cache, LOCATION.with_name("prayer-alert.json"))
            except OSError as error:
                print(f"Prayer alert delayed: {error}", file=sys.stderr)

    values = snapshot(now, rows, weather, table, effective, on_days=alert)
    zones = {} if limited else wallpaper_sample(Path(RESOURCES), load_json, save_cache, picture=picture)
    for zone in ("Left", "Center", "Right"):
        values.update({zone + key: value for key, value in glass_colors(zones.get(zone, 104), appearance=appearance).items()})
    values.update(extras_snapshot(
        now, RESOURCES, load_json, save_cache, request_json, eastern, display_time, OFFLINE or limited
    ))
    output = "[Variables]\n; QabatiyaHUD snapshot. Replaced atomically by update_hud.py.\n"
    output += "".join(f"{key}={value}\n" for key, value in values.items())
    if force or not LOCATION.exists():
        write_state(LOCATION, location_json(location), "utf-8")
    write_state(STATE, output, "utf-16")
    for monitor in (1, 2):
        for role in ("ClockWeather", "PrayerGrid"):
            request = LOCATION.with_name(f"city-input-Monitor{monitor}{role}.ini")
            if not request.is_file():
                write_state(request, "[Request]\n", "utf-16")
    print(f'Prayer={values["PrayerSource"]} WeatherFresh={values["WeatherFresh"]} '
          f'MonthlyDays={len(rows)} Date={now.date()}')


def write_state(path, value, encoding):
    for _ in range(12):
        if atomic_write(path, value, encoding):
            return
        time.sleep(.04)
    raise OSError(f"Could not replace {Path(path).name}")


def refresh_rainmeter(executable=None):
    if os.environ.get("QABATIYAHUD_NO_RAINMETER") == "1":
        return
    installed = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Rainmeter" / "Rainmeter.exe"
    executable = executable or (str(installed) if installed.is_file() else shutil.which("Rainmeter.exe"))
    if executable:
        subprocess.Popen([executable, "!RefreshApp"], creationflags=subprocess.CREATE_NO_WINDOW)


def cli():
    parser = argparse.ArgumentParser(description="Refresh QabatiyaHUD or select a city.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--set-city", metavar="QUERY")
    mode.add_argument("--set-city-file", type=Path, help=argparse.SUPPRESS)
    mode.add_argument("--next-wallpaper", action="store_true")
    mode.add_argument("--glass-live", action="store_true")
    mode.add_argument("--glass-once", action="store_true")
    parser.add_argument("--rainmeter", help=argparse.SUPPRESS)
    parser.add_argument("--show-errors", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.glass_live or args.glass_once:
        def options():
            prefs = read_preferences(RESOURCES)
            if prefs["AdhanWav"]:
                try:
                    play_alert(RESOURCES, prefs, load_json, save_cache, int(time.time()))
                except OSError as error:
                    print(f"Adhan audio delayed: {error}", flush=True)
            return low_activity(prefs), effective_appearance(prefs["Appearance"])
        run_sampler(RESOURCES, atomic_write, load_json, save_cache, glass_colors, options, once=args.glass_once)
        return
    selecting = args.set_city is not None or args.set_city_file is not None
    immediate = selecting or args.next_wallpaper
    try:
        location = None
        if args.set_city_file is not None:
            query = args.set_city_file.read_text(encoding="utf-16")
            write_state(args.set_city_file, "[Request]\n", "utf-16")
            kind = re.search(r"(?m)^Preset=([01])$", query)
            value = re.search(r"(?m)^Query=([^\r\n]+)$", query)
            if not kind or not value:
                raise ValueError("Invalid city request.")
            query = ("preset\n" if kind[1] == "1" else "") + value[1]
            if query.startswith("preset\n"):
                location = PRESETS[query.split("\n", 1)[1]]
            else:
                location = resolve_city(query, request_json)
        elif args.set_city is not None:
            location = resolve_city(args.set_city, request_json)
        with update_lock(LOCATION.with_name(".location-update.lock"), wait=40 if immediate else 0) as locked:
            if not locked:
                if immediate:
                    raise OSError("الموقع قيد التحديث، أعد المحاولة")
                return
            main(location or read_location(load_json(LOCATION)),
                 force=selecting, next_wallpaper=args.next_wallpaper)
        if immediate:
            refresh_rainmeter(args.rainmeter)
    except (OSError, ValueError, KeyError, TypeError) as error:
        if args.show_errors:
            import ctypes
            if args.next_wallpaper:
                message = "تعذّر تغيير الخلفية. تحقّق من صور wallpaper collection وحاول مجدداً."
            else:
                message = str(error) if isinstance(error, ValueError) else "تعذّر تغيير المدينة. تحقق من الاتصال وحاول مجدداً."
            title = "تغيير الخلفية" if args.next_wallpaper else "تغيير المدينة"
            if read_preferences(RESOURCES)["Language"] == "en":
                title = "Wallpaper" if args.next_wallpaper else "City"
                message = "The wallpaper could not be changed." if args.next_wallpaper else "The city could not be changed. Check the name and connection."
            ctypes.windll.user32.MessageBoxW(None, message, title, 0x30 | 0x10000)
        print(str(error), file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    cli()
