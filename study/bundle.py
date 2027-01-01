"""Package only the reviewed paths listed in SHA256SUMS. Never sweep the working directory."""

from __future__ import annotations

import argparse
import hashlib
import re
import zipfile
from pathlib import Path, PurePosixPath

from .run import ROOT

TOP_LEVEL = {
    "README.md",
    "SECURITY.md",
    "RELEASE.md",
    "pyproject.toml",
    ".gitignore",
    ".gitattributes",
    ".github",
    "decision_challenger",
    "docs",
    "examples",
    "evidence",
    "THIRD_PARTY_NOTICES.md",
    "report",
    "results",
    "skills",
    "study",
    "tests",
    "LICENSE",
    "LICENSE.md",
    "NOTICE",
    "CITATION.cff",
}
EXCLUDED = {
    "__pycache__",
    ".git",
    ".env",
    "private",
    "responses",
    "packets",
    "allocation.json",
    ".codex",
    ".agents",
    ".ssh",
    ".netrc",
    ".npmrc",
    "auth.json",
    "credentials.json",
    "local-runs",
    "human-responses",
    "requests",
    "private-exports",
}
FORBIDDEN_SUFFIXES = (
    ".pyc",
    ".pyo",
    ".gguf",
    ".whl",
    ".safetensors",
    ".local.json",
    ".log",
    ".env",
    ".pem",
    ".key",
    ".pfx",
    ".p12",
    ".har",
    ".sqlite",
    ".sqlite3",
    ".bak",
    ".zip",
    ".gz",
    ".pdf",
    ".ndjson",
    ".tar",
    ".db",
    ".raw",
    ".bin",
)
PUBLIC_DATA = {
    "results/" + f
    for f in "primary.json extensions.json diagnostics.json followup.json schedules.json paired.csv blocks.csv".split()
}
PAGES = {"report/" + f + ".html" for f in "index practice review order worksheet licenses".split()}
CHECKSUMS = "SHA256SUMS"
PREFIX = "decision-challenger/"


def validate_name(root: Path, name: str):
    """Inventory names are portable relative paths with no aliases or link traversal."""
    rel = PurePosixPath(name)
    if (
        not re.fullmatch(r"[.A-Za-z0-9_/-]+", name)
        or rel.is_absolute()
        or not rel.parts
        or str(rel) != name
        or rel.parts[0] not in TOP_LEVEL
        or name.lower().endswith(FORBIDDEN_SUFFIXES)
        or (name.lower().endswith(".jsonl") and name != "examples/outcomes.jsonl")
        or (rel.parts[0] == "evidence" and name != "evidence/design.json")
        or (rel.parts[0] == "results" and name not in PUBLIC_DATA)
        or (rel.parts[0] == "report" and name not in PAGES)
        or (name.lower().endswith(".csv") and name not in PUBLIC_DATA)
    ):
        raise ValueError(f"invalid release path {name!r}")
    path = root
    for part in rel.parts:
        low = part.casefold()
        if (
            part in (".", "..")
            or part.endswith(".")
            or low in EXCLUDED
            or low.startswith((".env.", "credentials", "decision-brief", "dc-"))
            or low.endswith(("-pieces", "-packets"))
            or ".local.json" in low
        ):
            raise ValueError(f"private or invalid release path {name!r}")
        path = path / part
        if (
            not path.exists()
            or path.is_symlink()
            or getattr(path.lstat(), "st_file_attributes", 0) & 0x400
        ):
            raise ValueError(f"symbolic links are not release files: {name}")
    if root.resolve() not in path.resolve().parents or not path.is_file():
        raise ValueError(f"not a regular file in the release: {name}")
    return path


def checked_files(root: Path):
    """Read the verified bytes once, including the exact manifest."""
    checksum = root / CHECKSUMS
    if checksum.is_symlink() or not checksum.is_file():
        raise FileNotFoundError("missing regular checksum file")
    manifest = checksum.read_bytes()
    paths = set()
    for line in manifest.decode("utf-8").splitlines():
        expected, sep, name = line.partition("  ")
        if not sep or not re.fullmatch(r"[0-9a-f]{64}", expected) or name.casefold() in paths:
            raise ValueError("invalid digest or duplicate manifest path")
        path = validate_name(root, name)
        paths.add(name.casefold())
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != expected:
            raise ValueError(f"checksum mismatch in {name}")
        yield name, content
    if not paths:
        raise ValueError("empty checksum file")
    yield CHECKSUMS, manifest


def make_archive(root: Path, target: Path):
    """A new ZIP with fixed timestamps, permissions and no machine-specific path metadata."""
    if target.suffix.lower() != ".zip" or root.resolve() in target.resolve().parents:
        raise ValueError("create a ZIP outside the public project")
    entries = dict(checked_files(root))
    if root.resolve() == ROOT.resolve():
        from .preflight import validate

        validate(entries)
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, content in sorted(entries.items()):
            info = zipfile.ZipInfo(PREFIX + name, date_time=(2026, 12, 31, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            method = zipfile.ZIP_STORED if name.endswith(".gz") else zipfile.ZIP_DEFLATED
            archive.writestr(info, content, compress_type=method, compresslevel=9)
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None or archive.namelist() != [
            PREFIX + k for k in sorted(entries)
        ]:
            raise ValueError("archive validation failed")
        for name, blob in entries.items():
            if archive.read(PREFIX + name) != blob:
                raise ValueError(f"archive entry mismatch in {name}")
    return len(entries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, required=True, help="New ZIP file outside the source tree"
    )
    args = parser.parse_args()
    print(make_archive(ROOT, args.out), "reviewed files packaged and read back")


if __name__ == "__main__":
    main()
