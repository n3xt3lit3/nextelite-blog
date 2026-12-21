#!/usr/bin/env python3
"""Unit tests for tools/security-guardrails.py. Stdlib unittest only."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCANNER = ROOT / "tools" / "security-guardrails.py"


def run_git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def init_repo(repo: Path) -> None:
    run_git(repo, "init")
    run_git(repo, "config", "user.name", "Guardrail Test")
    run_git(repo, "config", "user.email", "guardrail-test@example.invalid")
    (repo / "README.md").write_text("clean blog\n", encoding="utf-8")
    (repo / "img").mkdir()
    (repo / "img" / ".gitkeep").write_text("", encoding="utf-8")
    (repo / "boxing" / "img").mkdir(parents=True)
    (repo / "boxing" / "img" / ".gitkeep").write_text("", encoding="utf-8")
    (repo / "neminee" / "images").mkdir(parents=True)
    (repo / "neminee" / "images" / ".gitkeep").write_text("", encoding="utf-8")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "base")
    run_git(repo, "branch", "-M", "main")


def commit_all(repo: Path, message: str) -> str:
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-m", message)
    return run_git(repo, "rev-parse", "HEAD")


def run_scan(repo: Path, base: str, head: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(SCANNER),
            "--root",
            str(repo),
            "--base",
            base,
            "--head",
            head,
        ],
        check=False,
        capture_output=True,
        text=True,
    )


class GuardrailTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        init_repo(self.repo)
        self.base = run_git(self.repo, "rev-parse", "HEAD")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write(self, rel: str, data: bytes | str) -> None:
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, str):
            path.write_text(data, encoding="utf-8")
        else:
            path.write_bytes(data)

    def test_clean_pr_passes(self) -> None:
        self._write("content/note.md", "A clean bilingual post draft.\n")
        head = commit_all(self.repo, "clean")
        result = run_scan(self.repo, self.base, head)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS", result.stdout)

    def test_blocked_sensitive_files(self) -> None:
        cases = {
            ".env": "TOKEN=abc\n",
            "certs/site.pem": "not-a-real-cert\n",
            "data/app.sqlite": b"SQLite format 3\x00",
            "dump.zip": b"PK\x03\x04fake",
            "img/shot.heic": b"heic-bytes",
        }
        for rel, data in cases.items():
            with self.subTest(rel=rel):
                repo_tmp = tempfile.TemporaryDirectory()
                repo = Path(repo_tmp.name)
                try:
                    init_repo(repo)
                    base = run_git(repo, "rev-parse", "HEAD")
                    path = repo / rel
                    path.parent.mkdir(parents=True, exist_ok=True)
                    if isinstance(data, str):
                        path.write_text(data, encoding="utf-8")
                    else:
                        path.write_bytes(data)
                    head = commit_all(repo, f"add {rel}")
                    result = run_scan(repo, base, head)
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertIn(rel, result.stdout)
                finally:
                    repo_tmp.cleanup()

    def test_secret_tokens_and_private_key_blocked(self) -> None:
        # Assemble markers at runtime so this test file is not itself a leak fixture.
        begin = "-----BEGIN " + "PRIVATE KEY-----"
        end = "-----END " + "PRIVATE KEY-----"
        fake_pat = "ghp_" + "abcdefghijklmnopqrstuvwxyz123456"
        self._write(
            "leak.md",
            "\n".join([begin, "MIIBOgIBAAJBAKfake", end, "token " + fake_pat, ""]),
        )
        head = commit_all(self.repo, "secrets")
        result = run_scan(self.repo, self.base, head)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("leak.md", result.stdout)
        self.assertTrue(
            "private key" in result.stdout.lower() or "GitHub token" in result.stdout
        )

    def test_private_email_and_norwegian_phone_blocked(self) -> None:
        self._write(
            "contact.md",
            "Reach me at hidden.person@gmail.com or +47 412 34 567.\n",
        )
        head = commit_all(self.repo, "pii")
        result = run_scan(self.repo, self.base, head)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("contact.md", result.stdout)
        self.assertTrue(
            "email" in result.stdout.lower() or "phone" in result.stdout.lower()
        )

    def test_image_outside_approved_folder_blocked(self) -> None:
        self._write("photo.jpg", b"\xff\xd8\xff" + b"\x00" * 64)
        head = commit_all(self.repo, "root image")
        result = run_scan(self.repo, self.base, head)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("photo.jpg", result.stdout)
        self.assertIn("approved blog asset folders", result.stdout)

    def test_oversized_image_blocked(self) -> None:
        self._write("img/huge.jpg", b"\xff\xd8\xff" + b"\x00" * (2 * 1024 * 1024))
        head = commit_all(self.repo, "huge image")
        result = run_scan(self.repo, self.base, head)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("img/huge.jpg", result.stdout)
        self.assertIn("2 MB", result.stdout)

    def test_camera_roll_filenames_blocked(self) -> None:
        self._write("img/IMG_1234.jpg", b"\xff\xd8\xff" + b"\x00" * 32)
        self._write("img/DCIM/photo.png", b"\x89PNG" + b"\x00" * 32)
        head = commit_all(self.repo, "camera roll")
        result = run_scan(self.repo, self.base, head)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("img/IMG_1234.jpg", result.stdout)
        self.assertIn("img/DCIM/photo.png", result.stdout)

    def test_photo_dump_more_than_fifteen_new_images_blocked(self) -> None:
        for i in range(16):
            self._write(f"img/blog-shot-{i:02d}.jpg", b"\xff\xd8\xff" + b"\x00" * 16)
        head = commit_all(self.repo, "dump")
        result = run_scan(self.repo, self.base, head)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("too many new image files", result.stdout)

    def test_valid_small_blog_image_passes(self) -> None:
        self._write("img/snake-oil-hero.jpg", b"\xff\xd8\xff" + b"\x00" * 128)
        head = commit_all(self.repo, "blog image")
        result = run_scan(self.repo, self.base, head)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS", result.stdout)

    def test_valid_small_neminee_image_passes(self) -> None:
        self._write("neminee/images/studio-plate.jpg", b"\xff\xd8\xff" + b"\x00" * 128)
        head = commit_all(self.repo, "neminee image")
        result = run_scan(self.repo, self.base, head)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS", result.stdout)

    def test_public_site_email_is_allowed(self) -> None:
        self._write("boxing/contact.html", "Mail <a href='mailto:nemine@nextelite.no'>us</a>\n")
        head = commit_all(self.repo, "public email")
        result = run_scan(self.repo, self.base, head)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    os.chdir(ROOT)
    unittest.main()
