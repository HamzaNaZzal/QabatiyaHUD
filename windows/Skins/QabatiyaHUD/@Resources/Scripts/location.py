"""Location profiles, Open-Meteo search, and IANA time zones for Windows."""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import time
from urllib.parse import urlencode
from zipfile import ZipFile
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

GEOCODING = "https://geocoding-api.open-meteo.com/v1/search?"
METHODS = {"PS": 23, "JO": 23, "SA": 4, "EG": 5, "AE": 8, "KW": 8,
           "QA": 8, "BH": 8, "OM": 8, "US": 2, "CA": 2}
ALIASES = {
    "قباطية": ("Qabatiya", "PS"), "qabatiya": ("Qabatiya", "PS"),
    "جنين": ("Jenin", "PS"), "jenin": ("Jenin", "PS"),
    "القدس": ("Jerusalem", ""), "jerusalem": ("Jerusalem", ""),
    "رام الله": ("Ramallah", "PS"), "ramallah": ("Ramallah", "PS"),
    "نابلس": ("Nablus", "PS"), "nablus": ("Nablus", "PS"),
    "عمان": ("Amman", "JO"), "amman": ("Amman", "JO"),
    "الرياض": ("Riyadh", "SA"), "riyadh": ("Riyadh", "SA"),
}


@dataclass(frozen=True)
class Location:
    NameAr: str
    Lat: float
    Lon: float
    Timezone: str
    Method: int
    CountryCode: str

    def __post_init__(self):
        if not self.NameAr or re.search(r"[\x00-\x1f#\[\]]", self.NameAr):
            raise ValueError("Invalid city name")
        if not (math.isfinite(self.Lat) and -90 <= self.Lat <= 90
                and math.isfinite(self.Lon) and -180 <= self.Lon <= 180):
            raise ValueError("Invalid coordinates")
        if not re.fullmatch(r"[A-Za-z0-9_+.-]+(?:/[A-Za-z0-9_+.-]+)*", self.Timezone):
            raise ValueError("Invalid time zone")
        if any(part in (".", "..") for part in self.Timezone.split("/")):
            raise ValueError("Invalid time zone")
        if not re.fullmatch(r"[A-Z]{2}", self.CountryCode) or self.Method not in (2, 3, 4, 5, 8, 23):
            raise ValueError("Invalid country or prayer method")

    def cache_root(self, root):
        if (self.Lat, self.Lon, self.Timezone, self.Method) == (
            DEFAULT.Lat, DEFAULT.Lon, DEFAULT.Timezone, DEFAULT.Method
        ):
            return Path(root)
        identity = f"{self.Lat:.6f}|{self.Lon:.6f}|{self.Timezone}|{self.Method}"
        return Path(root) / "Locations" / sha256(identity.encode()).hexdigest()[:16]


DEFAULT = Location("قباطية", 32.4097, 35.2806, "Asia/Hebron", 23, "PS")
PRESETS = {
    "Qabatiya": DEFAULT,
    "Jenin": Location("جنين", 32.45943, 35.30086, "Asia/Hebron", 23, "PS"),
    "Jerusalem": Location("القدس", 31.76904, 35.21633, "Asia/Jerusalem", 3, "IL"),
    "Ramallah": Location("رام الله", 31.89964, 35.20422, "Asia/Hebron", 23, "PS"),
    "Nablus": Location("نابلس", 32.22111, 35.25444, "Asia/Hebron", 23, "PS"),
}


def read_location(data):
    return Location(**data) if data else DEFAULT


def location_json(location):
    return json.dumps(asdict(location), ensure_ascii=False, indent=2) + "\n"


def zone_for(location, calendar):
    key = location.Timezone
    if key == DEFAULT.Timezone:
        with (Path(calendar) / "Hebron.tzif").open("rb") as source:
            return ZoneInfo.from_file(source, key)
    try:
        return ZoneInfo(key)
    except ZoneInfoNotFoundError:
        try:
            with ZipFile(Path(calendar) / "iana-timezones.zip") as archive:
                with archive.open("tzdata/zoneinfo/" + key) as source:
                    return ZoneInfo.from_file(source, key)
        except KeyError as error:
            raise ZoneInfoNotFoundError(key) from error


def resolve_city(query, fetch):
    query = " ".join(query.strip().split())
    if not 2 <= len(query) <= 100 or any(character in query for character in '\x00[]#"'):
        raise ValueError("أدخل اسم مدينة صالحاً")
    normalized = re.sub(r"[\u0640\u064b-\u065f]", "", query).casefold()
    alias, country = ALIASES.get(normalized, (query, ""))
    for language in ("ar", "en"):
        parameters = {"name": alias, "count": 1, "language": language, "format": "json"}
        if country:
            parameters["countryCode"] = country
        result = fetch(GEOCODING + urlencode(parameters)).get("results") or []
        if result:
            city = result[0]
            if alias == "Qabatiya" and city.get("country_code") == "PS":
                return DEFAULT
            code = city["country_code"].upper()
            name = " ".join(city["name"].split())
            return Location(name, float(city["latitude"]), float(city["longitude"]),
                            city["timezone"], METHODS.get(code, 3), code)
    raise ValueError("لم يتم العثور على المدينة")


@contextmanager
def update_lock(path, wait):
    """Serialize periodic and manual updates across Windows processes."""
    from msvcrt import LK_NBLCK, LK_UNLCK, locking

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + wait
    with path.open("a+b") as lock:
        locked = False
        while not locked:
            lock.seek(0)
            try:
                locking(lock.fileno(), LK_NBLCK, 1)
                locked = True
            except OSError:
                if time.monotonic() >= deadline:
                    break
                time.sleep(.1)
        try:
            yield locked
        finally:
            if locked:
                lock.seek(0)
                locking(lock.fileno(), LK_UNLCK, 1)
