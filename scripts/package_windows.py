"""Build and verify exact Windows source exports for GitHub prereleases."""
import argparse
import codecs
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile


ROOT = Path(__file__).resolve().parents[1]
SCOPE = (
    "Install-Windows.cmd", "Restore-Windows.cmd", "Settings-Windows.cmd", "Tray-Windows.cmd",
    "Diagnose-Windows.cmd", "Uninstall-Windows.cmd", "windows", "wallpapers", "assets", "skill",
    "README.md", "README.ar.md", "CHANGELOG.md", "FINAL_REPORT.md", "RELEASE.md",
    "LICENSE", "SECURITY.md", "CONTRIBUTING.md",
    "docs/README-Windows.md", "docs/README-Windows.ar.md",
)
REQUIRED = {
    *[path for path in SCOPE if "." in path and not path.startswith("docs/")],
    "windows/version.txt", "windows/dependencies.json", "windows/settings_windows.ps1",
    "windows/restore_windows.ps1", "windows/install_wizard.ps1", "windows/uninstall_windows.ps1",
    "windows/app_common.ps1", "windows/tray_windows.ps1", "windows/layout_runtime.ps1",
    "windows/diagnose_windows.ps1", "windows/update_check.ps1",
    "wallpapers/manifest.json", "wallpapers/fetch_wallpapers.py",
    "windows/RainmeterData/Layouts/QabatiyaHUD_Dual/Rainmeter.ini",
}
FROST = "windows/RainmeterData/Plugins/FrostBehind.dll"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def verify(commit, archive, names, prefix):
    checksum, basename = archive.with_suffix(".zip.sha256").read_text(encoding="ascii").split()
    if basename != archive.name or checksum != digest(archive.read_bytes()):
        raise ValueError("ZIP filename or SHA-256 does not match.")
    with zipfile.ZipFile(archive) as package:
        entries = [entry.filename for entry in package.infolist() if not entry.is_dir()]
        if len(entries) != len(names) or set(entries) != {prefix + name for name in names} or package.testzip():
            raise ValueError("ZIP CRC or file list does not match the committed tree.")
        for name in names:
            payload = package.read(prefix + name)
            source = git("show", f"{commit}:{name}")
            if payload != source:
                text = payload.decode("utf-8")
                if "\0" in text or text.replace("\r\n", "\n") != source.decode("utf-8").replace("\r\n", "\n"):
                    raise ValueError(f"Archive contents differ from commit: {name}")
            if name.lower().endswith((".ini", ".inc")) and not payload.startswith(codecs.BOM_UTF16_LE):
                raise ValueError(f"Missing UTF-16 LE BOM: {name}")
        expected = json.loads(package.read(prefix + "windows/dependencies.json"))["frost"]["sha256"]
        if digest(package.read(prefix + FROST)) != expected.lower():
            raise ValueError("Bundled FrostBehind checksum failed.")
    print(f"{archive.name}: {len(names)} files, SHA-256 {checksum}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    commit = git("rev-parse", "--verify", f"{args.commit}^{{commit}}").decode().strip()
    version = git("show", f"{commit}:windows/version.txt").decode().strip()
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+-beta(?:\.[0-9]+)?", version):
        raise ValueError("This packager accepts a beta version from windows/version.txt.")
    names = set(git("ls-tree", "-r", "--name-only", commit, "--", *SCOPE).decode().splitlines())
    if missing := REQUIRED - names:
        raise ValueError(f"Missing release files: {sorted(missing)}")
    prefix = f"QabatiyaHUD-{version}/"
    archive = args.output.resolve() / f"QabatiyaHUD-{version}-windows.zip"
    if not args.verify_only:
        archive.parent.mkdir(parents=True, exist_ok=True)
        git("archive", "--format=zip", f"--prefix={prefix}", "-o", str(archive), commit, "--", *SCOPE)
        with archive.with_suffix(".zip.sha256").open("w", encoding="ascii", newline="\n") as checksum:
            checksum.write(f"{digest(archive.read_bytes())}  {archive.name}\n")
    verify(commit, archive, names, prefix)


if __name__ == "__main__":
    main()
