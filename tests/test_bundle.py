"""Release boundaries and deterministic package checks."""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from study.bundle import ROOT, checked_files, make_archive, validate_name


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.scratch = TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        base = Path(self.scratch.name)
        self.folder = base / "candidate"
        self.folder.mkdir()
        self.content = b"Read this published item.\n"
        (self.folder / "README.md").write_bytes(self.content)
        (self.folder / "private-notes.txt").write_bytes(b"unlisted")
        self.manifest = self.folder / "SHA256SUMS"
        self.line = hashlib.sha256(self.content).hexdigest() + "  README.md\n"
        self.manifest.write_text(self.line, encoding="utf-8", newline="\n")
        self.target = base / "public.zip"

    def test_deterministic_and_excludes_unlisted_files(self):
        self.assertEqual(len(list(checked_files(self.folder))), 2)
        self.assertEqual(make_archive(self.folder, self.target), 2)
        with ZipFile(self.target) as archive:
            self.assertEqual(
                archive.namelist(),
                ["decision-challenger/README.md", "decision-challenger/SHA256SUMS"],
            )
            self.assertEqual(archive.read(archive.namelist()[0]), self.content)
        other = self.target.with_name("replica.zip")
        make_archive(self.folder, other)
        self.assertEqual(self.target.read_bytes(), other.read_bytes())
        with self.assertRaises(FileExistsError):
            make_archive(self.folder, self.target)
        with self.assertRaises(ValueError):
            make_archive(self.folder, self.folder / "inside.zip")

    def test_reject_modified_missing_and_duplicate_entries(self):
        for line in (
            "",
            self.line + self.line,
            self.line.replace("README", "MISSING"),
            "xyz  README.md\n",
        ):
            self.manifest.write_text(line, encoding="utf-8")
            with self.assertRaises(ValueError):
                list(checked_files(self.folder))
        self.manifest.write_text(self.line, encoding="utf-8")
        (self.folder / "README.md").write_bytes(b"Changed")
        with self.assertRaises(ValueError):
            make_archive(self.folder, self.target)
        self.assertFalse(self.target.exists())

    def test_reject_relative_aliases_responses_and_local_artifacts(self):
        for name in (
            "./README.md",
            "docs/../README.md",
            "/README.md",
            "..",
            "docs//guide.md",
            "private-notes.txt",
            "human/responses/record.json",
            "human/allocation.json",
            "docs/book.local.json",
            "study/model.gguf",
            "tests/__pycache__/case.pyc",
        ):
            with self.assertRaises(ValueError):
                validate_name(self.folder, name)

    def test_public_file_endings_survive_checkout(self):
        if not (ROOT / "SHA256SUMS").is_file():
            self.skipTest("only relevant with a release inventory")
        attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
        self.assertIn("* text=auto eol=lf", attributes)
        for name, content in checked_files(ROOT):
            if Path(name).suffix in (".gz", ".png", ".pdf", ".zip"):
                continue
            if b"\r\n" in content:
                self.assertIn(name + " -text !eol", attributes, name)
