#!/usr/bin/env python3
"""security-guardrails.py — 0 kr policy checks for secrets, PII, and assets.

Stdlib only. Exit 0 = pass, exit 1 = violation, exit 2 = usage error.

  python3 tools/security-guardrails.py --all
  python3 tools/security-guardrails.py --base <sha> --head <sha>

Diff mode inspects added/modified files between --base and --head.
--all inspects every file in the working tree (except .git).

Approved image folders on this repo (from main):
  img/              blog photos, share cards, and published derivatives
  boxing/img/       boxing-section photos
  neminee/images/   Neminee portfolio plates swapped in by the studio

Intentional public contact already published on main (not treated as a leak):
  nemine@nextelite.no
  Fjellveien 22B, 8430 Myre, Norge
  Neminee Steffensen ENK · org.nr. 926 490 486
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

MAX_IMAGE_BYTES = 2 * 1024 * 1024
MAX_BINARY_BYTES = 5 * 1024 * 1024
MAX_NEW_IMAGES = 15

APPROVED_IMAGE_PREFIXES = ("img/", "boxing/img/", "neminee/images/")

IMAGE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".svg",
    ".avif",
    ".ico",
}

BLOCKED_EXTENSIONS = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".jks",
    ".sqlite",
    ".sqlite3",
    ".db",
    ".zip",
    ".tar",
    ".tgz",
    ".rar",
    ".7z",
    ".dmg",
    ".heic",
    ".heif",
    ".raw",
    ".cr2",
    ".nef",
    ".dng",
}

BINARY_EXTENSIONS = IMAGE_EXTENSIONS | BLOCKED_EXTENSIONS | {
    ".mp4",
    ".webm",
    ".mov",
    ".mkv",
    ".avi",
    ".m4v",
    ".otf",
    ".ttf",
    ".woff",
    ".woff2",
    ".eot",
    ".pdf",
    ".gz",
    ".bin",
    ".exe",
    ".wasm",
    ".DS_Store",
}

TEXT_EXTENSIONS = {
    ".html",
    ".htm",
    ".md",
    ".txt",
    ".css",
    ".js",
    ".json",
    ".yml",
    ".yaml",
    ".xml",
    ".svg",
    ".py",
    ".sh",
    ".toml",
    ".csv",
    ".ini",
    ".cfg",
    ".env",
    ".example",
    ".sample",
}

# Detector sources contain the patterns they hunt for. Skip content rules there.
CONTENT_SCAN_ALLOWLIST = {
    ".github/workflows/security-guardrails.yml",
    "tools/security-guardrails.py",
    "tools/test-security-guardrails.py",
}

PUBLIC_EMAILS = {
    "nemine@nextelite.no",
}

PLACEHOLDER_VALUES = {
    "",
    "changeme",
    "change-me",
    "example",
    "placeholder",
    "password",
    "secret",
    "token",
    "your-api-key",
    "your_api_key",
    "xxx",
    "xxxx",
    "todo",
    "replace-me",
    "insert-key-here",
    "none",
    "null",
    "undefined",
    "dummy",
    "sample",
    "test",
}

CAMERA_ROLL_PATTERNS = (
    re.compile(r"(^|/)IMG_\d+", re.IGNORECASE),
    re.compile(r"(^|/)DSC_?\d+", re.IGNORECASE),
    re.compile(r"(^|/)PXL_\d+", re.IGNORECASE),
    re.compile(r"(^|/)DCIM(/|$)", re.IGNORECASE),
    re.compile(r"WhatsApp Image", re.IGNORECASE),
    re.compile(r"Screenshot \d{4}-\d{2}-\d{2}", re.IGNORECASE),
    re.compile(r"Photo \d{4}-", re.IGNORECASE),
)

SECRET_PATTERNS = (
    ("private key block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(ghp_|gho_|ghs_|ghu_|ghr_)[A-Za-z0-9]{20,}\b")),
    ("GitHub PAT", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("Stripe live secret", re.compile(r"\b(sk|rk)_live_[A-Za-z0-9]{16,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b")),
    ("OpenAI-style key", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b")),
)

ASSIGNMENT_RE = re.compile(
    r"""(?ix)
    \b(password|passwd|pwd|api[_-]?key|secret|token|access[_-]?key)\b
    \s*[:=]\s*
    ['"]?
    ([^\s'"]{6,})
    """
)

PERSONAL_EMAIL_RE = re.compile(
    r"""(?ix)
    \b[A-Z0-9._%+\-]+@
    (gmail|googlemail|hotmail|live|outlook|icloud|me|yahoo|ymail|msn|proton|protonmail|pm)
    \.[A-Z.]{2,}
    """
)

PHONE_PLUS47_RE = re.compile(
    r"""(?x)
    \+47[\s.\-]*
    (?:\d[\s.\-]*){8}
    """
)

PHONE_MOBILE_GROUPED_RE = re.compile(
    r"""(?x)
    (?<!\d)
    [49]\d{2}
    [\s.\-]
    \d{2}
    [\s.\-]
    \d{3}
    (?!\d)
    """
)

PHONE_MOBILE_BARE_RE = re.compile(r"(?<!\d)[49]\d{7}(?!\d)")

FODSELSNUMMER_RE = re.compile(r"(?<!\d)\d{6}[\s]?\d{5}(?!\d)")

EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
ZERO_SHA = "0" * 40


class Finding:
    def __init__(self, path: str, rule: str, detail: str = "") -> None:
        self.path = path
        self.rule = rule
        self.detail = detail

    def format(self) -> str:
        if self.detail:
            return f"BLOCKED {self.path}: {self.rule} — {self.detail}"
        return f"BLOCKED {self.path}: {self.rule}"


def posix(path: str) -> str:
    rel = path.replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    return rel


def suffix_of(path: str) -> str:
    name = Path(path).name
    lower = name.lower()
    if lower.endswith(".tar.gz"):
        return ".tar.gz"
    return Path(lower).suffix


def is_blocked_filename(path: str) -> str | None:
    rel = posix(path)
    name = Path(rel).name
    lower_name = name.lower()
    ext = suffix_of(rel)

    if lower_name == ".ds_store" or rel.lower().endswith("/.ds_store"):
        return "blocked filename .DS_Store"

    if lower_name == ".env" or (
        lower_name.startswith(".env.")
        and lower_name not in {".env.example", ".env.sample"}
    ):
        return "blocked environment file"

    if ext in BLOCKED_EXTENSIONS or ext == ".tar.gz":
        return f"blocked extension {ext}"

    if lower_name.startswith("id_rsa") or lower_name.startswith("id_ed25519"):
        return "blocked SSH private key filename"

    if "credentials" in lower_name and lower_name.endswith(".json"):
        return "blocked credentials JSON filename"

    if "secret" in lower_name and rel not in CONTENT_SCAN_ALLOWLIST:
        return "blocked filename containing 'secret'"

    return None


def is_approved_image_path(path: str) -> bool:
    rel = posix(path)
    return any(rel.startswith(prefix) for prefix in APPROVED_IMAGE_PREFIXES)


def camera_roll_reason(path: str) -> str | None:
    rel = posix(path)
    for pattern in CAMERA_ROLL_PATTERNS:
        if pattern.search(rel):
            return f"camera-roll / photo-dump filename ({pattern.pattern})"
    return None


def looks_binary(path: Path, ext: str) -> bool:
    if ext in BINARY_EXTENSIONS or ext == ".tar.gz":
        return True
    if ext in TEXT_EXTENSIONS:
        return False
    try:
        chunk = path.read_bytes()[:2048]
    except OSError:
        return True
    return b"\x00" in chunk


def read_text(path: Path) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:4096]:
        return None
    for encoding in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return None


def is_placeholder(value: str) -> bool:
    cleaned = value.strip().strip("'\"").lower()
    if cleaned in PLACEHOLDER_VALUES:
        return True
    if cleaned.startswith(("your-", "your_", "<", "${", "os.environ", "getenv")):
        return True
    if set(cleaned) <= {"x", "*", ".", "-"}:
        return True
    return False


def scan_text(path: str, text: str) -> list[Finding]:
    findings: list[Finding] = []
    rel = posix(path)
    if rel in CONTENT_SCAN_ALLOWLIST:
        return findings

    for label, pattern in SECRET_PATTERNS:
        match = pattern.search(text)
        if match:
            findings.append(Finding(rel, label, "secret/token pattern in file content"))

    for match in ASSIGNMENT_RE.finditer(text):
        value = match.group(2)
        if not is_placeholder(value):
            findings.append(
                Finding(
                    rel,
                    "high-confidence secret assignment",
                    f"{match.group(1)} assigned a non-placeholder value",
                )
            )
            break

    for match in PERSONAL_EMAIL_RE.finditer(text):
        email = match.group(0)
        if email.lower() not in PUBLIC_EMAILS:
            findings.append(Finding(rel, "private personal email", email))
            break

    if PHONE_PLUS47_RE.search(text) or PHONE_MOBILE_GROUPED_RE.search(text) or PHONE_MOBILE_BARE_RE.search(text):
        findings.append(Finding(rel, "private Norwegian phone number"))

    if FODSELSNUMMER_RE.search(text):
        findings.append(Finding(rel, "Norwegian 11-digit fødselsnummer pattern"))

    return findings


def scan_file(root: Path, rel: str, *, new_image: bool, enforce_image_count: bool) -> list[Finding]:
    findings: list[Finding] = []
    rel = posix(rel)
    full = root / rel

    blocked = is_blocked_filename(rel)
    if blocked:
        findings.append(Finding(rel, blocked))

    camera = camera_roll_reason(rel)
    if camera:
        findings.append(Finding(rel, camera))

    if not full.is_file():
        return findings

    size = full.stat().st_size
    ext = suffix_of(rel)
    is_image = ext in IMAGE_EXTENSIONS

    if is_image:
        if not is_approved_image_path(rel):
            findings.append(
                Finding(
                    rel,
                    "image outside approved blog asset folders",
                    "allowed folders: img/, boxing/img/, neminee/images/",
                )
            )
        if size > MAX_IMAGE_BYTES:
            findings.append(
                Finding(
                    rel,
                    "image exceeds 2 MB limit",
                    f"{size} bytes",
                )
            )
    elif looks_binary(full, ext) and size > MAX_BINARY_BYTES:
        findings.append(
            Finding(
                rel,
                "non-image binary exceeds 5 MB limit",
                f"{size} bytes",
            )
        )

    if not looks_binary(full, ext):
        text = read_text(full)
        if text is not None:
            findings.extend(scan_text(rel, text))

    # new_image / enforce_image_count are handled by the caller.
    _ = (new_image, enforce_image_count)
    return findings


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout


def resolve_base(base: str) -> str:
    if not base or base == ZERO_SHA:
        return EMPTY_TREE
    return base


def changed_files(root: Path, base: str, head: str) -> list[tuple[str, str]]:
    base = resolve_base(base)
    output = git(root, "diff", "--name-status", "--diff-filter=ACMR", f"{base}..{head}")
    rows: list[tuple[str, str]] = []
    for line in output.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        status = parts[0]
        path = parts[-1]
        rows.append((status[0], posix(path)))
    return rows


def iter_all_files(root: Path) -> list[str]:
    files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in filenames:
            full = Path(dirpath) / name
            rel = posix(str(full.relative_to(root)))
            files.append(rel)
    files.sort()
    return files


def scan_diff(root: Path, base: str, head: str) -> list[Finding]:
    findings: list[Finding] = []
    new_images = 0
    for status, rel in changed_files(root, base, head):
        ext = suffix_of(rel)
        is_new_image = status == "A" and ext in IMAGE_EXTENSIONS
        if is_new_image:
            new_images += 1
        findings.extend(scan_file(root, rel, new_image=is_new_image, enforce_image_count=True))
    if new_images > MAX_NEW_IMAGES:
        findings.append(
            Finding(
                "(pull request)",
                "too many new image files",
                f"{new_images} new images; limit is {MAX_NEW_IMAGES}",
            )
        )
    return findings


def scan_all(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    for rel in iter_all_files(root):
        findings.extend(scan_file(root, rel, new_image=False, enforce_image_count=False))
    return findings


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Secret, PII, and asset guardrails")
    parser.add_argument("--all", action="store_true", help="scan the full working tree")
    parser.add_argument("--base", help="git base SHA or ref")
    parser.add_argument("--head", help="git head SHA or ref")
    parser.add_argument("--root", default=".", help="repository root (default: cwd)")
    args = parser.parse_args(argv)
    if args.all and (args.base or args.head):
        parser.error("use either --all or --base/--head, not both")
    if not args.all and not (args.base and args.head):
        parser.error("provide --all or both --base and --head")
    if (args.base and not args.head) or (args.head and not args.base):
        parser.error("--base and --head must be used together")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    root = Path(args.root).resolve()
    try:
        if args.all:
            findings = scan_all(root)
            mode = "full-repo"
        else:
            findings = scan_diff(root, args.base, args.head)
            mode = f"diff {args.base}..{args.head}"
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if findings:
        print(f"security-guardrails: FAIL ({mode})")
        for finding in findings:
            print(finding.format())
        print(f"{len(findings)} violation(s)")
        return 1

    print(f"security-guardrails: PASS ({mode})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
