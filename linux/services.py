"""Native GNOME services with testable state and conservative wallpaper ownership."""

import json
from pathlib import Path
import re
from subprocess import DEVNULL, Popen, run
import sys
from urllib.request import Request, urlopen

from core.hud_engine import IQAMAH, NAMES
from linux.state import read, write, xdg_root

VERSION = "0.1.0-beta.1"
RELEASES = "https://api.github.com/repos/HamzaNazzal/QabatiyaHUD/releases?per_page=100"
IMAGES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
RELEASE_TAG = re.compile(r"zorin-v(\d+)\.(\d+)\.(\d+)(?:-beta\.(\d+))?")


def state_or_empty(path):
    try:
        return read(path)
    except (OSError, ValueError):
        return {}


class Wallpaper:
    def __init__(self, adapter, journal):
        self.adapter = adapter
        self.journal = journal

    def recover(self):
        record = state_or_empty(self.journal)
        prior, target, previous = record.get("prior"), record.get("target"), record.get("previous")
        if not prior or not target:
            self.journal.unlink(missing_ok=True)
            return False
        actual = self.adapter.get()
        owned = actual == (target, target)
        interrupted = record.get("pending") and all(
            value in {target, old} for value, old in zip(actual, previous or prior)
        )
        if owned or interrupted:
            self.adapter.set(tuple(prior))
        self.journal.unlink(missing_ok=True)
        return owned or interrupted

    def tick(self, folder, interval, timestamp, *, advance=False):
        images = sorted(
            (path.resolve().as_uri() for path in Path(folder).iterdir()
             if path.is_file() and path.suffix.lower() in IMAGES),
            key=str.casefold,
        ) if folder and Path(folder).is_dir() else []
        if not images:
            return False
        actual = self.adapter.get()
        record = state_or_empty(self.journal)
        last = record.get("target")
        prior = tuple(record.get("prior", actual))
        if record.get("suspended") and not advance:
            return False
        if last and actual != (last, last):
            partial = record.get("pending") and all(
                value in {last, previous} for value, previous in zip(actual, record["previous"])
            )
            if partial:
                self.adapter.set((last, last))
                record["pending"] = False
                write(self.journal, record)
                actual = (last, last)
            elif not advance:
                write(self.journal, {"suspended": True})
                return False
            else:
                prior, last = actual, None
        if not advance and last in images and timestamp - record.get("applied", 0) < interval:
            return False
        current = last or actual[0]
        index = images.index(current) + 1 if current in images else 0
        target = images[index % len(images)]
        record = {"prior": prior, "previous": actual, "target": target,
                  "applied": timestamp, "pending": True}
        write(self.journal, record)
        self.adapter.set((target, target))
        record["pending"] = False
        write(self.journal, record)
        return True


class GnomeWallpaper:
    KEYS = ("picture-uri", "picture-uri-dark")

    def __init__(self, settings):
        self.settings = settings

    def get(self):
        return tuple(self.settings.get_string(key) for key in self.KEYS)

    def set(self, values):
        self.settings.delay()
        for key, value in zip(self.KEYS, values):
            if not self.settings.set_string(key, value):
                self.settings.revert()
                raise OSError("The desktop rejected its wallpaper preference.")
        self.settings.apply()


class PrayerAlerts:
    def __init__(self, state_path, notify, audio):
        self.state_path = state_path
        self.notify = notify
        self.audio = audio

    def update(self, snapshot, options, timestamp):
        if not (options["PrayerNotifications"] or options["AdhanWav"]):
            return
        recent = state_or_empty(self.state_path)
        due = []
        for name, delay in IQAMAH.items():
            for day in (0, 1):
                epoch = snapshot.get(f"Day{day}{name}Epoch")
                if not isinstance(epoch, int):
                    continue
                due.append((epoch, "adhan", name))
                if options["PrayerNotifications"]:
                    due.append((epoch + delay * 60, "iqamah", name))
        for epoch, event, name in sorted(due):
            key = f"{snapshot['LocationZone']}:{epoch}:{event}:{name}"
            if not 0 <= timestamp - epoch <= 90 or key in recent:
                continue
            recent = {k: v for k, v in recent.items() if type(v) is int and timestamp - v < 86400}
            recent[key] = epoch
            write(self.state_path, recent)
            if options["PrayerNotifications"]:
                if options["Language"] == "ar":
                    title = "أذان" if event == "adhan" else "إقامة"
                    label = NAMES[name]
                else:
                    title = "Adhan" if event == "adhan" else "Iqamah"
                    label = name
                self.notify(title, label)
            if event == "adhan" and options["AdhanWav"]:
                self.audio(options["AdhanWav"])


def play_wav(path):
    source = Path(path)
    if source.is_file() and source.suffix.lower() == ".wav":
        return Popen(["gst-play-1.0", "--no-interactive", "--", str(source)],
                     stdin=DEVNULL, stdout=DEVNULL, stderr=DEVNULL)


def version_key(tag):
    match = RELEASE_TAG.fullmatch(tag)
    if match is None:
        return None
    major, minor, patch, beta = match.groups()
    return int(major), int(minor), int(patch), beta is None, int(beta or 0)


def check_update():
    request = Request(RELEASES, headers={"Accept": "application/vnd.github+json", "User-Agent": "QabatiyaHUD"})
    with urlopen(request, timeout=8) as response:
        data = json.loads(response.read(2_000_001))
    candidates = [(key, release["tag_name"]) for release in data if not release.get("draft")
                  if (key := version_key(release.get("tag_name", ""))) is not None]
    current = version_key("zorin-v" + VERSION)
    return max(candidates)[1] if candidates and max(candidates)[0] > current else None


def gallery_dir():
    return xdg_root("XDG_DATA_HOME", ".local/share") / "wallpapers"


def fetch_gallery():
    # Use the shared pinned manifest and byte-level checks without echoing local paths.
    downloader = Path(__file__).resolve().parents[1] / "wallpapers/fetch_wallpapers.py"
    result = run([sys.executable, "-EB", str(downloader), "--output", str(gallery_dir())],
                 stdin=DEVNULL, stdout=DEVNULL, stderr=DEVNULL, timeout=300)
    if result.returncode:
        raise OSError("The verified wallpaper collection could not be downloaded.")
