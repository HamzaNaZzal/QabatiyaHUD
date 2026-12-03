"""Build a reproducible Zorin .deb from a committed, privacy-checked tree."""

import argparse
from hashlib import sha256
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
from tempfile import TemporaryDirectory

from check_privacy import git, read_terms, scan, text_findings

ROOT = Path(__file__).resolve().parents[1]
RES = "windows/Skins/QabatiyaHUD/@Resources"
DESKTOP = "io.github.HamzaNazzal.QabatiyaHUD.desktop"
SCRIPTS = {
    "backdrop.py", "desktop_modes.py", "extras.py", "location.py", "preferences.py",
    "prayer_alerts.py", "update_hud.py", "wallpaper_rotation.py",
}
FONTS = {
    "IBMPlexSansArabic-Regular.ttf", "IBMPlexSansArabic-SemiBold.ttf",
    "NotoNaskhArabic.ttf", "IBM-Plex-Sans-Arabic-OFL.txt", "NotoNaskhArabic-OFL.txt",
}
CALENDAR = {"Hebron.tzif", "umm_al_qura.json", "iana-timezones.zip", "IANA-tzdata-LICENSE.txt", "TZDATA-LICENSE.txt"}
CORE = {"__init__.py", "hud_engine.py"}
LINUX = {
    "__init__.py", "controls.py", "desktop.py", "qabatiya_hud.py", "services.py", "session.py",
    "state.py", "ui/index.html",
}
DOCS = {"linux/README.md", "linux/README.ar.md", "LICENSE"}


def inputs():
    files = {"wallpapers/fetch_wallpapers.py", "wallpapers/manifest.json", "wallpapers/PHOTO-CREDITS.md"}
    files |= {f"core/{path}" for path in CORE} | {f"linux/{path}" for path in LINUX}
    files |= {f"{RES}/{category}/{path}" for category, paths in (
        ("Scripts", SCRIPTS), ("Fonts", FONTS), ("Calendar", CALENDAR),
    ) for path in paths}
    exports = {name: f"usr/share/qabatiya-hud/{name}" for name in files}
    exports.update({name: f"usr/share/doc/qabatiya-hud/{PurePosixPath(name).name}" for name in DOCS})
    exports.update({
        "linux/package/qabatiya-hud": "usr/bin/qabatiya-hud",
        f"linux/package/{DESKTOP}": f"usr/share/applications/{DESKTOP}",
    })
    return exports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--commit", default="HEAD")
    source.add_argument("--staged", action="store_true", help="Build a local candidate from the Git index")
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--terms-file", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    terms = read_terms(args.terms_file)
    os.chdir(ROOT)
    commit = git("rev-parse", "--verify", "--end-of-options", args.commit + "^{commit}").decode().strip()
    tree = git("write-tree").decode().strip() if args.staged else commit
    version_source = git("show", f"{tree}:linux/services.py").decode()
    version = re.search(r'(?m)^VERSION = "(\d+\.\d+\.\d+(?:-beta\.\d+)?)"$', version_source)[1]
    deb_version = version.replace("-beta.", "~beta")
    epoch = int(git("show", "-s", "--format=%ct", commit))
    filename = f"qabatiya-hud-zorin-{version}-all.deb"

    def checked(name, data):
        if scan(name, data, terms):
            raise ValueError("The package privacy check flagged an entry.")

    with TemporaryDirectory(prefix="qabatiya-deb-") as tmp:
        stage = Path(tmp) / "package"
        stage.mkdir(mode=0o755)
        for name, target in sorted(inputs().items()):
            data = git("show", f"{tree}:{name}")
            checked(name, data)
            dest = stage / target
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            dest.chmod(0o755 if target.startswith("usr/bin/") else 0o644)
        control = (
            "Package: qabatiya-hud\n"
            f"Version: {deb_version}\n"
            "Section: utils\nPriority: optional\nArchitecture: all\n"
            "Maintainer: QabatiyaHUD contributors <noreply@github.com>\n"
            "Depends: python3 (>= 3.9), python3-gi, gir1.2-gtk-3.0, gir1.2-webkit2-4.1, "
            "gstreamer1.0-plugins-base-apps, gstreamer1.0-plugins-good\n"
            "Recommends: gir1.2-ayatanaappindicator3-0.1\n"
            "Suggests: gir1.2-gtklayershell-0.1\n"
            "Homepage: https://github.com/HamzaNazzal/QabatiyaHUD\n"
            "Description: Arabic desktop HUD for Zorin OS\n"
            " Displays prayer times, Hijri dates, weather and optional desktop widgets.\n"
            " Uses native GTK controls and per-user settings.\n"
        )
        if text_findings(control, terms):
            raise ValueError("Package metadata failed the privacy check.")
        (stage / "DEBIAN").mkdir()
        (stage / "DEBIAN/control").write_text(control, encoding="utf-8")
        for path in [stage, *stage.rglob("*")]:
            if path.is_dir():
                path.chmod(0o755)
            os.utime(path, (epoch, epoch))
        output.mkdir(parents=True, exist_ok=True)
        artifact = output / filename
        environment = dict(os.environ, SOURCE_DATE_EPOCH=str(epoch))
        subprocess.run(["dpkg-deb", "--root-owner-group", "--build", stage, artifact],
                       check=True, env=environment, stdout=subprocess.DEVNULL)
        if subprocess.check_output(["dpkg-deb", "-f", artifact, "Package", "Version"], text=True).splitlines() != [
            "Package: qabatiya-hud", f"Version: {deb_version}",
        ]:
            raise ValueError("Unexpected control metadata after building.")
        artifact.with_suffix(".deb.sha256").write_text(
            f"{sha256(artifact.read_bytes()).hexdigest()}  {filename}\n", encoding="ascii",
        )
    print(filename)


if __name__ == "__main__":
    main()
