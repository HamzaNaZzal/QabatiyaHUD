#!/usr/bin/env python3
"""Scan Git content without logging matching text or potentially sensitive filenames."""

import argparse
from io import BytesIO
import os
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import sys
from urllib.parse import unquote
from zipfile import BadZipFile, ZipFile
from zlib import error as DecompressionError

WINDOWS_PATH = re.compile(
    r"""(?i)(?:\b[a-z]:[\\/]+|[\\]{2,}[^\\/"'\r\n]+[\\/]+)(?:Users|Documents and Settings)[\\/]+([^\\/"'<>|:\r\n]+)"""
)
LINUX_PATH = re.compile(
    r"""(?i)(?:(?<![\w/:])/(?:home|Users|run/user/[0-9]+|media|run/media)/[\w.@-]+|/root/[\w.@-]+)"""
)
GENERIC_PROFILES = {"public", "default", "default user", "all users"}
PRIVATE_REFERENCE = re.compile(
    r"(?i)\b(?:https?://|[\w.-]+@)[\w.-]+\.(?:internal|local|corp|lan)(?=[:/\s]|$)"
    r"""|\b(?:private[_ -](?:project|repo(?:sitory)?))["']?\s*[:=]\s*["'][^"']+["']"""
)
CREDENTIAL = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"
    r"|\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"
    r"|(?:AKIA|ASIA)[A-Z0-9]{16}|xox[baprs]-[\w-]{12,}|(?:sk|rk)_live_[A-Za-z0-9]{20,}"
    r"|AIza[A-Za-z0-9_-]{35}|sk-(?:proj-)?[A-Za-z0-9_-]{32,})\b"
    r"""|(?i:\bauthorization[\"']?\s*[:=]\s*["']?bearer\s+)([A-Za-z0-9_.~+/-]{16,})"""
    r"""|https?://[^\s/:"'@]+:[^\s/"'@]+@"""
    r"""|(?i:\b(?:password|passwd|api[_-]?key|client[_-]?secret|access[_-]?token|auth[_-]?token)["']?\s*[:=]\s*["'])([A-Za-z0-9+/=_.~!-]{8,})["']"""
)
PLACEHOLDER = re.compile(r"(?i)^(?:example|placeholder|changeme|your[_-]|dummy|redacted|\*+)")
SENSITIVE_SUFFIXES = {".kdbx", ".key", ".p12", ".pem", ".pfx", ".wsb"}
MAX_ZIP_BYTES = 64 * 1024 * 1024


def text_findings(value, terms=()):
    # Decode URL escapes and normalize JSON/Markdown-escaped path separators.
    value = unquote(value.replace(r"\/", "/"))
    value = re.sub(r"(?i)\bfile://(?=/)", "", value)
    value = re.sub(r"/{2,}(?=(?:home|Users|media|run)/)", "/", value)
    found = set()
    if any(m[1].strip().casefold() not in GENERIC_PROFILES for m in WINDOWS_PATH.finditer(value)):
        found.add("Windows personal path")
    if LINUX_PATH.search(value):
        found.add("Linux/macOS personal path")
    if PRIVATE_REFERENCE.search(value):
        found.add("private project reference")
    if any(term in variant for term in terms for variant in term_variants(value)):
        found.add("private term")
    if any(not m.lastindex or not PLACEHOLDER.match(m[m.lastindex]) for m in CREDENTIAL.finditer(value)):
        found.add("credential pattern")
    return found


def term_variants(value):
    literal = value.casefold()
    path = re.sub(r"[\\/]+", "/", literal)
    return literal, path


def decode_text(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    if b"\0" in data:
        if data[1::2].count(0) > len(data) // 4:
            return data.decode("utf-16-le", errors="replace")
        if data[::2].count(0) > len(data) // 4:
            return data.decode("utf-16-be", errors="replace")
        return ""
    return data.decode("utf-8", errors="replace")


def image_metadata(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        offset = 8
        while offset + 12 <= len(data):
            size, kind = struct.unpack_from(">I4s", data, offset)
            if kind in {b"eXIf", b"iTXt", b"tEXt", b"zTXt", b"tIME"}:
                return True
            if kind == b"IEND":
                return False
            offset += size + 12
    elif data.startswith(b"\xff\xd8"):
        offset = 2
        while data[offset:offset + 1] == b"\xff":
            while data[offset:offset + 1] == b"\xff":
                offset += 1
            marker = data[offset:offset + 1]
            if marker in {b"\xe1", b"\xed", b"\xfe"}:
                return True
            if marker in {b"\xda", b"\xd9"} or offset + 3 > len(data):
                return False
            size = int.from_bytes(data[offset + 1:offset + 3], "big")
            if size < 2:
                return False
            offset += size + 1
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        offset = 12
        while offset + 8 <= len(data):
            kind, size = struct.unpack_from("<4sI", data, offset)
            if kind in {b"EXIF", b"XMP "}:
                return True
            offset += 8 + size + (size % 2)
    elif data.startswith((b"GIF87a", b"GIF89a")):
        return b"\x21\xfe" in data or b"XMP DataXMP" in data
    else:
        return data.startswith((b"II*\0", b"MM\0*", b"II+\0", b"MM\0+"))
    return False


def scan(name, data, terms=(), depth=0):
    findings = text_findings(name, terms)
    filename = PurePosixPath(name.replace(chr(92), "/")).name.lower()
    if ((filename == ".env" or filename.startswith(".env.")) and filename != ".env.example"
            or PurePosixPath(filename).suffix in SENSITIVE_SUFFIXES
            or filename in {"id_rsa", "id_ed25519", ".netrc", "_netrc", ".git-credentials", ".privacy-terms"}):
        findings.add("sensitive file type")
    if image_metadata(data):
        findings.add("image metadata requires review")
    if data.startswith((b"PK\x03\x04", b"PK\x05\x06")) or filename.endswith(".zip"):
        if depth >= 3:
            return findings | {"archive depth limit exceeded"}
        try:
            with ZipFile(BytesIO(data)) as archive:
                members = archive.infolist()
                if sum(entry.file_size for entry in members) > MAX_ZIP_BYTES:
                    return findings | {"archive size limit exceeded"}
                # git archive records the source commit as its ZIP comment.
                comment = archive.comment
                if (comment and not re.fullmatch(rb"[0-9a-f]{40}|[0-9a-f]{64}", comment)
                        or any(entry.comment for entry in members)):
                    findings.update(text_findings(decode_text(comment), terms))
                    for entry in members:
                        findings.update(text_findings(decode_text(entry.comment), terms))
                    findings.add("archive comments require review")
                for entry in members:
                    if entry.is_dir():
                        findings.update(text_findings(entry.filename, terms))
                    else:
                        findings.update(scan(entry.filename, archive.read(entry), terms, depth + 1))
        except (BadZipFile, DecompressionError, NotImplementedError, RuntimeError, OSError):
            findings.add("unreadable archive")
    else:
        findings.update(text_findings(decode_text(data), terms))
    return findings


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)


def tracked_files(commit=None, staged=False):
    if commit:
        commit = git("rev-parse", "--verify", "--end-of-options", commit + "^{commit}").decode().strip()
        entries = git("ls-tree", "-rz", "--full-tree", commit).split(b"\0")
        for entry in filter(None, entries):
            header, name = entry.split(b"\t", 1)
            _, kind, oid = header.split()
            if kind == b"blob":
                yield os.fsdecode(name), git("cat-file", "blob", oid.decode("ascii"))
        return
    for entry in filter(None, git("ls-files", "--cached", "--deduplicate", "-z").split(b"\0")):
        name = os.fsdecode(entry)
        if staged:
            yield name, git("show", ":" + name)
        else:
            path = Path(name)
            if path.is_symlink():
                yield name, os.fsencode(os.readlink(path))
            elif path.is_file():
                yield name, path.read_bytes()


def read_terms(path):
    if not path:
        return ()
    return tuple({variant for line in path.read_text(encoding="utf-8").splitlines()
                  if line.strip() and not line.lstrip().startswith("#")
                  for variant in term_variants(line.strip())})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--staged", action="store_true", help="Scan the Git index instead of the worktree")
    mode.add_argument("--commit", help="Scan a committed snapshot")
    parser.add_argument("--file", type=Path, help="Scan a standalone file or ZIP instead of the repository")
    parser.add_argument("--terms-file", type=Path, help="Private line-delimited project names or URLs")
    args = parser.parse_args()
    if args.file and (args.staged or args.commit):
        parser.error("--file cannot be combined with a Git snapshot")
    try:
        terms = read_terms(args.terms_file)
        files = ([(args.file.name, args.file.read_bytes())] if args.file
                 else tracked_files(args.commit, args.staged))
        count = 0
        for index, (name, data) in enumerate(files, start=1):
            findings = scan(name, data, terms)
            if findings:
                count += 1
                print(f"Entry {index}: {', '.join(sorted(findings))}")
    except (OSError, ValueError, subprocess.CalledProcessError):
        print("Privacy check could not read its input.", file=sys.stderr)
        return 2
    if count:
        print(f"Privacy check flagged {count} entries. Review locally before publishing.")
        return 1
    print("Privacy check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
