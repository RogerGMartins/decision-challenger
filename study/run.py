"""Execute a locked set of cases against a local model and resume at case boundaries."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import http.client
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from decision_challenger.local import LocalModel
from .cases import generate
from .experiment import canonical, digest, play, replay

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "evidence" / "design.json"
FILES = (
    "study/protocol.md",
    "study/contexts.py",
    "study/cases.py",
    "study/experiment.py",
    "study/run.py",
    "decision_challenger/core.py",
    "decision_challenger/local.py",
)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fingerprint() -> dict:
    return {
        "source_sha256_lf": {
            name: hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for name in FILES
        },
        "casebook_sha256": digest([case.export() for case in generate()]),
    }


def freeze() -> None:
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with LOCK.open("x", encoding="utf-8", newline="\n") as out:
        json.dump({"created_utc": now(), **fingerprint()}, out, indent=2)
        out.write("\n")


def check_design() -> dict:
    expected = json.loads(LOCK.read_text(encoding="utf-8"))
    if any(expected.get(k) != v for k, v in fingerprint().items()):
        raise ValueError("the study differs from the local design record")
    return expected


def read_lines(path: Path):
    op = gzip.open if path.suffix == ".gz" else open
    with op(path, "rt", encoding="utf-8") as records:
        for line in records:
            yield json.loads(line)


def execute(cases, model: LocalModel, output: Path, design: dict) -> None:
    if output.suffix != ".jsonl":
        raise ValueError("use an uncompressed .jsonl working file")
    model.verify()
    output.parent.mkdir(parents=True, exist_ok=True)
    contract = digest(design)
    done = 0
    if output.exists():
        for i, row in enumerate(read_lines(output)):
            if row["contract"] != contract or row["trace"]["model"] != model.model:
                raise ValueError("cannot mix model or design records")
            replay(cases[i], row["trace"])
            done += 1
        if output.stat().st_size:
            with output.open("rb") as fh:
                fh.seek(-1, 2)
                if fh.read(1) != b"\n":
                    raise ValueError("verify the last record and its newline before resuming")

    def ask(node, text):
        for attempt in range(3):
            try:
                return model.generate(text)
            except (OSError, http.client.HTTPException, RuntimeError):
                if attempt == 2:
                    raise
                print(f"Transport retry {attempt + 1} on {node}", flush=True)
                time.sleep(2**attempt)
                model.verify()

    start = time.monotonic()
    print(now(), model.model, "complete cases at start", done, flush=True)
    with output.open("ab") as out:
        for i, case in enumerate(cases[done:], done + 1):
            t0 = now()
            trace = play(case, model.model, ask)
            record = {"contract": contract, "start": t0, "end": now(), "trace": trace}
            out.write(canonical(record) + b"\n")
            out.flush()
            os.fsync(out.fileno())
            if i == done + 1 or i % 8 == 0 or i == len(cases):
                rate = (time.monotonic() - start) / (i - done)
                print(now(), f"{i}/{len(cases)}", f"{rate:.1f}s/case", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", choices=("qwen", "phi"), required=True)
    ap.add_argument("--port", type=int, default=18581)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    execute(generate(), LocalModel(args.model, args.port), args.out, check_design())


if __name__ == "__main__":
    main()
