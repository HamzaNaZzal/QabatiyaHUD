"""Cached companion feeds and lightweight wallpaper-aware theme for QabatiyaHUD."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlencode
import ctypes as ct
import math
import os
import re
import struct
import zlib

VERSES = (
    ("94:5", "الشرح", "فَإِنَّ مَعَ الْعُسْرِ يُسْرًا"),
    ("94:6", "الشرح", "إِنَّ مَعَ الْعُسْرِ يُسْرًا"),
    ("2:152", "البقرة", "فَاذْكُرُونِي أَذْكُرْكُمْ وَاشْكُرُوا لِي وَلَا تَكْفُرُونِ"),
    ("93:5", "الضحى", "وَلَسَوْفَ يُعْطِيكَ رَبُّكَ فَتَرْضَىٰ"),
    ("55:13", "الرحمن", "فَبِأَيِّ آلَاءِ رَبِّكُمَا تُكَذِّبَانِ"),
    ("112:1", "الإخلاص", "قُلْ هُوَ اللَّهُ أَحَدٌ"),
    ("112:2", "الإخلاص", "اللَّهُ الصَّمَدُ"),
    ("87:1", "الأعلى", "سَبِّحِ اسْمَ رَبِّكَ الْأَعْلَى"),
)
HADITHS = (
    (1, "إِنَّمَا الأَعْمَالُ بِالنِّيَّاتِ، وَإِنَّمَا لِكُلِّ امْرِئٍ مَا نَوَى"),
    (10, "الْمُسْلِمُ مَنْ سَلِمَ الْمُسْلِمُونَ مِنْ لِسَانِهِ وَيَدِهِ"),
    (13, "لَا يُؤْمِنُ أَحَدُكُمْ حَتَّى يُحِبَّ لِأَخِيهِ مَا يُحِبُّ لِنَفْسِهِ"),
    (6114, "لَيْسَ الشَّدِيدُ بِالصُّرَعَةِ، إِنَّمَا الشَّدِيدُ الَّذِي يَمْلِكُ نَفْسَهُ عِنْدَ الْغَضَبِ"),
)
MARKETS = {
    "Gold": "GC=F", "Silver": "SI=F", "DollarShekel": "ILS=X",
    "SP500": "^GSPC", "Nasdaq": "^IXIC", "Dow": "^DJI",
}
FEED_ERRORS = (OSError, ValueError, KeyError, IndexError, TypeError, OverflowError)


def text(value):
    return " ".join(str(value or "").split()).replace("#", "＃").replace("[", "〔").replace("]", "〕")


def settings(resources):
    path = resources / "Variables.inc"
    try:
        return dict(re.findall(r"(?m)^(VerseMode|MatchTeams|SportsDBKey)=(.*)$", path.read_text("utf-16")))
    except (OSError, UnicodeError):
        return {}


def fixture_feed(now, options, fetch):
    local_day = now.date()
    utc_first = now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc).date()
    utc_last = (now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
                - timedelta(microseconds=1)).astimezone(timezone.utc).date()
    key = options.get("SportsDBKey", "123").strip() or "123"
    events = {}
    for day in sorted({utc_first, utc_last}):
        url = f"https://www.thesportsdb.com/api/v1/json/{quote(key, safe='')}/eventsday.php?"
        payload = fetch(url + urlencode({"d": day.isoformat(), "s": "Soccer"}))
        for event in payload["events"] or ():
            if not event.get("strHomeTeam") or not event.get("strAwayTeam"):
                continue
            start = event.get("strTimestamp")
            if start:
                match = datetime.fromisoformat(start.replace("Z", "+00:00"))
            elif event.get("strTime"):
                match = datetime.fromisoformat(f"{event['dateEvent']}T{event['strTime']}")
            else:
                continue
            if match.tzinfo is None:
                match = match.replace(tzinfo=timezone.utc)
            local = match.astimezone(now.tzinfo)
            if local.date() != local_day:
                continue
            events[event["idEvent"]] = {
                "epoch": int(match.timestamp()), "home": event["strHomeTeam"], "away": event["strAwayTeam"],
                "home_id": str(event.get("idHomeTeam", "")), "away_id": str(event.get("idAwayTeam", "")),
            }
    return sorted(events.values(), key=lambda event: event["epoch"])


def quote_feed(ticker, fetch):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker, safe='')}?range=5d&interval=1d"
    meta = fetch(url)["chart"]["result"][0]["meta"]
    price, timestamp = float(meta["regularMarketPrice"]), int(meta["regularMarketTime"])
    if not math.isfinite(price) or timestamp <= 0:
        raise ValueError(f"Invalid quote for {ticker}")
    return {"value": price, "time": timestamp}


def refresh_feeds(now, options, verse_code, cache, fetch, offline, enabled=None):
    enabled = {'verse', 'matches', 'markets'} if enabled is None else enabled
    if offline:
        return False
    when = int(now.timestamp())
    attempts = cache.setdefault("attempts", {})
    verses = cache.setdefault("verses", {})
    quotes = cache.setdefault("quotes", {})
    date_key = now.date().isoformat()
    timezone_key = now.tzinfo.key
    fixture_attempt = f"matches:{timezone_key}:{date_key}"
    changed = False

    def allow(key, interval):
        if when - attempts.get(key, 0) < interval:
            return False
        attempts[key] = when
        return True

    with ThreadPoolExecutor(max_workers=8) as workers:
        pending = {}
        if "verse" in enabled and verse_code not in verses and allow("verse", 900 if cache.get("verseError") else 150):
            url = f"https://api.alquran.cloud/v1/ayah/{verse_code}/quran-uthmani"
            pending["verse"] = workers.submit(fetch, url)
        if "matches" in enabled and allow(fixture_attempt, 1200):
            pending["matches"] = workers.submit(fixture_feed, now, options, fetch)
        for key, ticker in MARKETS.items():
            if "markets" in enabled and allow(key, 900):
                pending[key] = workers.submit(quote_feed, ticker, fetch)
        for key, job in pending.items():
            changed = True
            try:
                value = job.result()
                if key == "verse":
                    chapter, item = map(int, verse_code.split(":"))
                    row = value["data"]
                    if (row["surah"]["number"], row["numberInSurah"]) != (chapter, item):
                        raise ValueError("Quran API returned another verse")
                    verses[verse_code] = text(row["text"])
                    cache["verseError"] = False
                elif key == "matches":
                    cache["matches"] = {"date": date_key, "timezone": timezone_key, "events": value}
                else:
                    quotes[key] = value
            except FEED_ERRORS:
                if key == "verse":
                    cache["verseError"] = True
    cache["attempts"] = {key: value for key, value in attempts.items() if not key.startswith("matches:") or key == fixture_attempt}
    return changed


def jpeg_zones(path):
    """GDI+ decodes the wallpaper file. This never captures the desktop."""
    class Startup(ct.Structure):
        _fields_ = [("version", ct.c_uint), ("callback", ct.c_void_p),
                    ("suppress_background", ct.c_int), ("suppress_codecs", ct.c_int)]

    lib = ct.WinDLL("gdiplus")
    token = ct.c_size_t()
    bitmap = ct.c_void_p()
    if lib.GdiplusStartup(ct.byref(token), ct.byref(Startup(1, None, 0, 0)), None):
        raise OSError("GDI+ startup failed")
    try:
        if lib.GdipCreateBitmapFromFile(ct.c_wchar_p(str(path)), ct.byref(bitmap)):
            raise OSError("GDI+ could not decode the cached wallpaper")
        w, h = ct.c_uint(), ct.c_uint()
        if lib.GdipGetImageWidth(bitmap, ct.byref(w)) or lib.GdipGetImageHeight(bitmap, ct.byref(h)):
            raise OSError("Wallpaper dimensions unavailable")
        result = {}
        for n, name in enumerate(("Left", "Center", "Right")):
            luminance = []
            for y in (0.04, 0.10, 0.17, 0.24):
                for x in (0.10, 0.28, 0.50, 0.72, 0.90):
                    pixel = ct.c_uint()
                    if lib.GdipBitmapGetPixel(bitmap, int(w.value * (n + x) / 3), int(h.value * y), ct.byref(pixel)):
                        continue
                    rgb = tuple((pixel.value >> shift) & 255 for shift in (16, 8, 0))
                    luminance.append(sum(a * b for a, b in zip((.2126, .7152, .0722), rgb)))
            if not luminance:
                raise OSError("No wallpaper pixels sampled")
            luminance.sort()
            result[name] = round(luminance[(len(luminance) * 2) // 3])
        return result
    finally:
        if bitmap.value:
            lib.GdipDisposeImage(bitmap)
        lib.GdiplusShutdown(token)


def wallpaper_sample(resources, load_json, save_cache, picture=None):
    if not os.environ.get("APPDATA"):
        return {}
    theme = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Themes"
    path = Path(picture) if picture is not None else theme / "TranscodedWallpaper"
    if not path.is_file():
        files = list(theme.glob("Transcoded_*")) + list((theme / "CachedFiles").glob("*.jpg"))
        path = max(files, key=lambda entry: entry.stat().st_mtime, default=path)
    dest = resources / "Cache" / "glass_cache.json"
    try:
        stat = path.stat()
        signature = [str(path), stat.st_mtime_ns, stat.st_size]
        saved = load_json(dest)
        if saved.get("file") == signature:
            return saved["zones"]
        zones = jpeg_zones(path)
        save_cache(dest, {"file": signature, "zones": zones})
        return zones
    except (OSError, KeyError):
        return {}


def year_png(target, count, today):
    """Small RGBA matrix generated once per local day. Pure standard library."""
    w, h = 536, 109
    dots = bytearray(w * h * 4)
    for i in range(1, count + 1):
        row, col = divmod(i - 1, 53)
        x, y = w - 9 - col * 10, 11 + row * 14
        if i == today:
            rgb, opacity, radius = (255, 233, 183), 255, 4.2
        elif i < today:
            progress = i / count
            rgb = (round(149 + 102 * progress), round(133 + 73 * progress), round(104 + 28 * progress))
            opacity, radius = 231, 3.05
        else:
            rgb, opacity, radius = (227, 231, 242), 107, 2.6
        for py in range(y - 4, y + 5):
            for px in range(x - 4, x + 5):
                edge = max(0, min(1, radius + 0.5 - math.hypot(px - x, py - y)))
                offset = (py * w + px) * 4
                dots[offset:offset + 4] = bytes((*rgb, round(opacity * edge)))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    scan = b"".join(b"\0" + dots[start:start + w * 4] for start in range(0, len(dots), w * 4))
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(scan)) + chunk(b"IEND", b"")
    temporary = target.with_suffix(f".{os.getpid()}.tmp")
    temporary.write_bytes(png)
    temporary.replace(target)


def extras_snapshot(now, resources, load_json, save_cache, fetch, eastern, display_time, offline,
                    *, options=None, enabled=None, render_image=True):
    resources = Path(resources)
    options = settings(resources) if options is None else options
    day = now.date()
    slot = day.toordinal()
    if options.get("VerseMode", "").strip().lower() == "3min":
        slot = slot * 480 + (now.hour * 60 + now.minute) // 3
    code, surah, verse = VERSES[slot % len(VERSES)]
    hadith_number, hadith = HADITHS[slot % len(HADITHS)]
    cache_path = resources / "Cache" / "companion_cache.json"
    cache = load_json(cache_path)
    if refresh_feeds(now, options, code, cache, fetch, offline, enabled):
        save_cache(cache_path, cache)
    verse = cache.get("verses", {}).get(code) or verse
    total = day.replace(month=12, day=31).timetuple().tm_yday
    current = day.timetuple().tm_yday
    image = f"YearDots-{total}-{current}.png"
    state_dir = resources / "State"
    target = state_dir / image
    if render_image:
        state_dir.mkdir(exist_ok=True)
    if render_image and not target.exists():
        year_png(target, total, current)
        for old in state_dir.glob("YearDots-*.png"):
            if old != target:
                try:
                    old.unlink()
                except OSError:
                    pass

    values = {}
    _, verse_number = code.split(":")
    values.update({
        "VerseLine": f"﴿{verse}﴾",
        "VerseSource": f"سورة {surah} · الآية {eastern(verse_number)}",
        "HadithLine": hadith,
        "HadithSource": f"مقتطف من صحيح البخاري · {eastern(hadith_number)}",
        "YearDotsFile": image,
        "YearMessage": f"اليوم {eastern(current)} من {eastern(total)} · {eastern(round(current / total * 100))}٪",
    })
    fixtures = cache.get("matches", {})
    if fixtures.get("date") == day.isoformat() and fixtures.get("timezone") == now.tzinfo.key:
        teams = {team.strip().casefold() for team in options.get("MatchTeams", "").split("|") if team.strip()}
        matches = [
            event for event in fixtures["events"] if not teams or teams.intersection((
                event["home"].casefold(), event["away"].casefold(), event["home_id"], event["away_id"],
            ))
        ]
        values["MatchStatus"] = f"{eastern(len(matches))} مباريات اليوم" if matches else "لا مباريات اليوم"
    else:
        matches = []
        values["MatchStatus"] = "جدول اليوم غير متاح"
    for i in range(4):
        name, kickoff = "", ""
        if i < len(matches):
            match = matches[i]
            name = eastern(f"{text(match['home'])}  ×  {text(match['away'])}")
            kickoff = display_time(datetime.fromtimestamp(match["epoch"], now.tzinfo).strftime("%H:%M"))
        values.update({f"MatchName{i+1}": name, f"MatchTime{i+1}": kickoff})

    quotes = cache.get("quotes", {})
    for name in MARKETS:
        if name not in quotes:
            values[name + "Quote"] = "—"
            continue
        precision = 4 if name == "DollarShekel" else 2
        price = f"{quotes[name]['value']:,.{precision}f}".replace(",", "٬").replace(".", "٫")
        values[name + "Quote"] = eastern(price)
    if quotes:
        latest = datetime.fromtimestamp(max(row["time"] for row in quotes.values()), now.tzinfo)
        stamp = eastern(latest.strftime("%d/%m")) + " · " + display_time(latest.strftime("%H:%M"))
        values["MarketStatus"] = f"آخر سعر متاح {stamp}"
    else:
        values["MarketStatus"] = "الأسعار غير متاحة"
    return values
