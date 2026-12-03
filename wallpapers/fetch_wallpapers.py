
"""Download and verify the 85 images in the pinned wallpaper collection."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import shutil
from tempfile import NamedTemporaryFile, TemporaryFile
from urllib.request import Request, urlopen
from zipfile import ZipFile

MANIFEST = Path(__file__).with_name("manifest.json")
DEFAULT_FOLDER = Path(os.environ.get("USERPROFILE") or Path.home()) / "Pictures" / "QabatiyaHUD-Wallpapers"


def matches(path, checksum):
    return path.is_file() and sha256(path.read_bytes()).hexdigest() == checksum


def download_missing(folder, manifest, missing):
    revision = manifest["revision"]
    collection = manifest["collection_id"]
    url = f"https://api.github.com/repositories/{collection}/zipball/{revision}"
    request = Request(url, headers={"User-Agent": "QabatiyaHUD wallpaper installer"})
    with TemporaryFile() as download:
        with urlopen(request, timeout=30) as response:
            shutil.copyfileobj(response, download, length=1024 * 1024)
        download.seek(0)
        with ZipFile(download) as archive:
            photos = {}
            for entry in archive.infolist():
                parts = PurePosixPath(entry.filename).parts
                if len(parts) == 3 and parts[1] == "photos" and parts[2] in missing:
                    photos[parts[2]] = entry
            if photos.keys() != missing.keys():
                raise ValueError("The pinned archive is missing wallpaper files.")
            for name, checksum in missing.items():
                with archive.open(photos[name]) as source:
                    data = source.read(12_000_001)
                if not data.startswith(b"\xff\xd8") or sha256(data).hexdigest() != checksum:
                    raise ValueError(f"Checksum mismatch for {name}")
                temporary = None
                try:
                    with NamedTemporaryFile(dir=folder, suffix=".download", delete=False) as stream:
                        temporary = Path(stream.name)
                        stream.write(data)
                    temporary.replace(folder / name)
                finally:
                    if temporary is not None:
                        temporary.unlink(missing_ok=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_FOLDER)
    folder = parser.parse_args().output
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = manifest["wallpapers"]
    checksums = {row["file"]: row["sha256"] for row in rows}
    if len(rows) != 85 or len(checksums) != 85 or any(
        PurePosixPath(name).name != name or "\\" in name or not name.lower().endswith(".jpg")
        for name in checksums
    ):
        raise SystemExit("Expected 85 distinct local JPEG filenames in the manifest.")
    folder.mkdir(parents=True, exist_ok=True)
    missing = {name: checksum for name, checksum in checksums.items() if not matches(folder / name, checksum)}
    if missing:
        download_missing(folder, manifest, missing)
    print(f"Wallpapers verified: {len(checksums)} ({len(missing)} downloaded)")


if __name__ == "__main__":
    main()
