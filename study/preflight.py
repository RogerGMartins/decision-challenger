"""Verify the reviewed public-only tree without printing matched content."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from .bundle import checked_files, PUBLIC_DATA, PAGES
from .run import ROOT
from .html_policy import verify

PATTERNS = {
    "provider token": rb"(?:sk-(?:proj-|svcacct-)?|gh[pousr]_|github_pat_|xox[baprs]-|hf_)[\w-]{19,}",
    "cloud key": rb"\b(?:AKIA|ASIA)[A-Z\d]{16}\b",
    "private key": rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
    "bearer credential": rb"\bbearer\s+[\w.~/+-]{12,}",
    "signed token": rb"\beyJ[\w-]{8,}\.eyJ[\w-]{8,}\.[\w-]{8,}",
    "credential URL": rb"https?://[^\s/@]+:[^\s/@]+@",
    "identity or credential field": (
        rb"""\b(?:access_token|id_token|refresh_token|session_id|account_id|thread_id|"""
        rb"""openai_api_key|codex_api_key|client_secret|password|api_key)\b["']?\s*[:=]\s*["']?[\w.-]{5,}"""
    ),
    "local profile path": rb"(?:[a-z]:[\\/]+users[\\/]+|/(?:home|users)/)[^\s\\/]+[\\/]",
    "email address": rb"\b[\w.%+-]+@[\w.-]+\.[a-z]{2,}\b",
    "session-shaped identifier": rb"\b[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}\b",
}
CHECKS = {key: re.compile(value, re.I) for key, value in PATTERNS.items()}


def clean_tree(root: Path, paths):
    """Catch stray files even when ignored by Git. Do not follow junctions."""
    todo = [root]
    while todo:
        folder = todo.pop()
        for item in folder.iterdir():
            if folder == root and item.name == ".git":
                continue
            if item.is_symlink() or getattr(item.lstat(), "st_file_attributes", 0) & 0x400:
                raise ValueError("Unexpected filesystem link in release tree")
            if item.is_dir():
                todo.append(item)
            elif item.relative_to(root).as_posix() not in paths:
                raise ValueError(
                    "Unlisted file in release tree. Compare locally against SHA256SUMS."
                )


# Freeze the reviewed statistical inputs separately from the general inventory.
PINNED = {
    "evidence/design.json": "c7a2e8a26b6262cb57e38daff8a89546b837a52c6e521f64a1aec23daabed388",
    "examples/outcomes.jsonl": "7765debe30bf25d6eab42ef654e34f3657686e34630526487d2205ea59a6068d",
    "results/blocks.csv": "41e6c4807ab8f3e86de9eff137480ab67206d794e987e1bbbf9196e8f46ecab0",
    "results/diagnostics.json": "12d6cc7125e6cafcfdf69c6bbb4b6b7897ecfc87e540ec28723b982ac77fdd37",
    "results/extensions.json": "946e75a644c4b4fc09341ad000a7dbdbc19154e16d48252a8bde7d22c482ceb4",
    "results/followup.json": "d012961df268f041a6227995a872e824ca8e828dc18fe85c3fd60da8ec56473c",
    "results/paired.csv": "7586c50615d47b41b3a196238f6abf48355417d7b95d85191c59fb60a4d8d7d6",
    "results/primary.json": "e39d4247d8bbc9343652968f476738880d7600ad8966f9b1719bf0c9d0f2fd18",
    "results/schedules.json": "256483aae8007f664e06de9490164fbf551200e8ae33431983ffaad87b32e2e9",
}


def validate(entries):
    from .publish import render

    for path, expected in PINNED.items():
        if path not in entries or hashlib.sha256(entries[path]).hexdigest() != expected:
            raise ValueError("Unreviewed data. Compare against the public release inputs.")
    for path, blob in entries.items():
        blob.decode("utf-8")
        for category, pattern in CHECKS.items():
            if pattern.search(blob):
                raise ValueError(f"Possible {category} in {path}")
    for name, html in render().items():
        key = "report/" + name
        if key not in PAGES or entries.get(key) != html.encode("utf8"):
            raise ValueError("Report differs from public generator")
        if name != "licenses.html":
            verify(html)
    return entries


def scan(strict=False):
    entries = dict(checked_files(ROOT))
    if strict:
        clean_tree(ROOT, entries)
    validate(entries)
    print(len(entries), "reviewed files. Public data and regenerated report match.")
    return entries


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--clean-tree", action="store_true")
    scan(ap.parse_args().clean_tree)
