"""Run deterministic privacy checks with synthetic data only."""

import importlib.util
from io import BytesIO
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check_privacy.py"
SPEC = importlib.util.spec_from_file_location("check_privacy", SCRIPT)
privacy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(privacy)

PROFILE = "fictional-test-profile"
WINDOWS = "Q:" + chr(92) + "Users" + chr(92) + PROFILE + chr(92) + "Documents"
UNIX = "/" + "home/" + PROFILE + "/notes"
TERM = "fictional-catalogue" + "-fixture"
TOKEN = "ghp_" + "Z9" * 20


def png(kind):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sI", 0, kind, 0)


def zip_bytes(entries, comment=b""):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
        archive.comment = comment
    return buffer.getvalue()


class PrivacyTests(unittest.TestCase):
    def test_personal_paths_and_encodings(self):
        cases = (
            (WINDOWS, "Windows personal path"),
            (WINDOWS.replace(chr(92), "/"), "Windows personal path"),
            (WINDOWS.replace(chr(92), chr(92) * 2), "Windows personal path"),
            (chr(92) * 2 + "fixturehost" + WINDOWS[2:], "Windows personal path"),
            (UNIX, "Linux/macOS personal path"),
            ("file://" + UNIX.replace(PROFILE, "%" + "66" + PROFILE[1:]), "Linux/macOS personal path"),
        )
        for value, category in cases:
            for encoding in ("utf-8", "utf-16", "utf-16-le", "utf-16-be"):
                with self.subTest(category=category, encoding=encoding):
                    self.assertEqual(privacy.scan("fixture.txt", value.encode(encoding)), {category})

    def test_lookalikes_and_private_terms(self):
        public = WINDOWS.replace(PROFILE, "Public")
        documentation = "https://example.org/docs" + UNIX
        self.assertFalse(privacy.text_findings(public))
        self.assertFalse(privacy.text_findings(documentation))
        self.assertFalse(privacy.text_findings('api_key="' + 'example_fixture"'))
        self.assertFalse(privacy.text_findings(TERM))
        terms = privacy.term_variants(WINDOWS)
        self.assertIn("private term", privacy.text_findings(WINDOWS.replace(chr(92), "/"), terms))
        self.assertIn("private term", privacy.text_findings(TERM.upper(), (TERM,)))
        internal = "https://fixture." + "internal/project"
        self.assertEqual(privacy.text_findings(internal), {"private project reference"})

    def test_credentials_and_sensitive_filenames(self):
        for data in (
            TOKEN,
            "Authorization: " + "Bearer " + "T9" * 20,
            'api_key="' + 'fictionalFixtureKey1234"',
            "https://fixture:" + "fictionalpass@host.example/",
        ):
            self.assertEqual(privacy.text_findings(data), {"credential pattern"})
        for name in (".privacy-terms", ".env.backup", "copy.pfx", "keys/id_ed25519"):
            self.assertEqual(privacy.scan(name, b""), {"sensitive file type"})
        self.assertFalse(privacy.scan(".env.example", b""))

    def test_image_and_archive_metadata(self):
        self.assertFalse(privacy.image_metadata(png(b"IEND")))
        for kind in (b"eXIf", b"iTXt", b"tEXt", b"zTXt", b"tIME"):
            self.assertTrue(privacy.image_metadata(png(kind)))
        self.assertTrue(privacy.image_metadata(b"\xff\xd8\xff\xe1\0\x02"))
        webp = b"RIFF" + bytes(4) + b"WEBP" + struct.pack("<4sI", b"XMP ", 0)
        self.assertTrue(privacy.image_metadata(webp))
        self.assertEqual(privacy.scan("broken.zip", b"bad"), {"unreadable archive"})
        git_archive = zip_bytes({"fixture.txt": b"clean"}, b"a" * 40)
        self.assertFalse(privacy.scan("clean.zip", git_archive))
        payload = zip_bytes({"fixture.png": png(b"tEXt")}, TOKEN.encode())
        nested = zip_bytes({"inner.zip": payload})
        self.assertEqual(privacy.scan("outer.zip", nested), {
            "credential pattern", "image metadata requires review", "archive comments require review",
        })

    def test_cli_reports_categories_without_values_or_filenames(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            subprocess.run(["git", "init", "-q", folder], check=True, capture_output=True)
            (folder / ".git/info/exclude").write_text("/.privacy-terms\n", encoding="utf-8")
            terms = folder / ".privacy-terms"
            terms.write_text("# synthetic fixture\n" + TERM + "\n", encoding="utf-8")
            name = TERM + ".txt"
            path = folder / name
            path.write_text(TOKEN, encoding="utf-8")
            subprocess.run(["git", "-C", folder, "add", "--", name], check=True, capture_output=True)
            path.rename(folder / "ignored-worktree-file.txt")
            result = subprocess.run(
                [sys.executable, "-B", SCRIPT, "--staged", "--terms-file", terms.name],
                cwd=folder, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("private term", result.stdout)
            self.assertIn("credential pattern", result.stdout)
            self.assertFalse(result.stderr)
            for value in (TOKEN, TERM, name, directory):
                self.assertNotIn(value, result.stdout)
            failure = subprocess.run(
                [sys.executable, "-B", SCRIPT, "--terms-file", str(folder / "absent")],
                cwd=folder, capture_output=True, text=True,
            )
            self.assertEqual(failure.returncode, 2)
            self.assertNotIn(directory, failure.stderr)
