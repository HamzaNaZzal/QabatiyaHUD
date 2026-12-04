"""Check widget include graphs and local documentation targets."""
from configparser import ConfigParser
from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "windows/RainmeterData"
SKIN = ROOT / "windows/Skins/QabatiyaHUD"


def read_ini(path):
    payload = path.read_bytes()
    if not payload.startswith(b"\xff\xfe"):
        raise ValueError(f"Missing UTF-16 LE BOM: {path}")
    text = payload.decode("utf-16")
    config = ConfigParser(interpolation=None)
    config.read_string(text, source=str(path))
    return config


def all_sections(path, parents=()):
    if path in parents:
        raise ValueError(f"Recursive include: {path}")
    config = read_ini(path)
    for section, values in config.items():
        yield section, values
        for key, include in values.items():
            if key.startswith("@include"):
                if not include.startswith("#@#"):
                    raise ValueError(f"Unsupported include in {path}: {include}")
                target = SKIN / "@Resources" / include[3:].replace("\\", "/")
                yield from all_sections(target, (*parents, path))


class PackageTests(unittest.TestCase):
    def test_all_widget_configs(self):
        for skin in SKIN.rglob("*.ini"):
            with self.subTest(skin=skin.relative_to(SKIN)):
                sections = list(all_sections(skin))
                names = {name.casefold() for name, _ in sections}
                self.assertIn("rainmeter", names)
                for _, values in sections:
                    for style in values.get("meterstyle", "").split("|"):
                        if style:
                            self.assertIn(style.casefold(), names)
                    if "plugin" in values:
                        self.assertIn(values["plugin"], {"RunCommand", "InputText", "FrostBehind", "WebParser"})
        for layout in BUNDLE.rglob("Rainmeter.ini"):
            for section, values in read_ini(layout).items():
                if section.startswith("QabatiyaHUD\\"):
                    folder = SKIN / section.partition("\\")[2].replace("\\", "/")
                    self.assertTrue(list(folder.glob("*.ini")), section)

    def test_readme_links_and_arabic_wrapper(self):
        guides = sorted((ROOT / "docs").glob("README-Windows*.md"))
        pages = [ROOT / name for name in ("README.md", "README.ar.md", "RELEASE.md",
                                         "SECURITY.md", "CONTRIBUTING.md")]
        for doc in pages + guides:
            source = doc.read_text(encoding="utf-8")
            if doc.name.endswith(".ar.md"):
                self.assertIn('<div dir="rtl" lang="ar">', source)
                self.assertIn("</div>", source)
                self.assertNotIn("\ufffd", source)
            for link in re.findall(r'\]\(([^)]+)\)|(?:href|src)="([^"]+)"', source):
                target = urlsplit(next(part for part in link if part))
                if not target.scheme and not target.netloc and target.path:
                    self.assertTrue((doc.parent / unquote(target.path)).is_file(), (doc, target.path))
