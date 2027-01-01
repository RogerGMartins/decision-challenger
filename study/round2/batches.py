"""Build deterministic packets and check their response mapping without a model."""

from __future__ import annotations

from dataclasses import dataclass
import gzip
import json
from pathlib import Path
from random import Random

from ..experiment import digest
from .host import schema

ROSTER = ("gpt-6.1-terra", "gpt-6.2-sol", "gpt-6.3-astra")
BASE = (
    "Independent fictional decision exercises. Use only the facts in each numbered item. "
    "Do not use tools, files, web searches or any other item to answer it. "
    "Return one JSON row per item in the original order. Copy its integer slot. "
    "Never balance the answers across items. Do not include private reasoning."
)
LETTERS = schema(
    {
        "slot": {"type": "integer"},
        "choice": {"type": "string", "enum": ["A", "B", "C", "D"]},
        "check": {"type": "string"},
    }
)


def ordered(items, seed):
    result = list(items)
    Random(seed).shuffle(result)
    return result


@dataclass(frozen=True)
class Batch:
    key: str
    model: str
    arm: str
    slots: tuple
    prompt: str
    spec: dict
    effort: str = "low"

    @property
    def request(self):
        return digest([self.model, self.effort, self.spec, self.prompt])

    def metadata(self):
        return dict(
            key=self.key,
            model=self.model,
            effort=self.effort,
            arm=self.arm,
            slots=list(self.slots),
            request=self.request,
        )


def batch(key, model, arm, rows, instruction, spec=LETTERS, effort="low"):
    ids = tuple(k for k, text in rows)
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("empty or duplicated task")
    chunks = [f"Item {i}\n{text}" for i, (k, text) in enumerate(rows, 1)]
    return Batch(
        key, model, arm, ids, BASE + "\n" + instruction + "\n\n" + "\n\n".join(chunks), spec, effort
    )


def unique(fields):
    data = dict(fields)
    if len(data) != len(fields):
        raise ValueError("duplicate field")
    return data


def parse(packet, output):
    """Malformed, missing or duplicate slots have no answer. No semantic retries."""
    rejected = {k: None for k in packet.slots}
    try:
        data = json.loads(output, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return rejected
    if (
        not isinstance(data, dict)
        or set(data) != {"answers"}
        or not isinstance(data["answers"], list)
    ):
        return rejected
    fields = packet.spec["properties"]["answers"]["items"]["properties"]
    by = {}
    for row in data["answers"]:
        if not isinstance(row, dict) or type(row.get("slot")) is not int:
            return rejected
        i = row["slot"]
        if not 1 <= i <= len(packet.slots):
            return rejected
        if i in by or row.keys() != fields.keys():
            by[i] = None
            continue

        def valid(name, value):
            spec = fields[name]
            if spec["type"] == "integer":
                return type(value) is int
            return (
                isinstance(value, str)
                and value.strip()
                and ("enum" not in spec or value in spec["enum"])
            )

        by[i] = row if all(valid(k, v) for k, v in row.items()) else None
    return {slot: by.get(i) for i, slot in enumerate(packet.slots, 1)}


def read_file(path):
    file = Path(path)
    opener = gzip.open if file.suffix == ".gz" else open
    with opener(file, "rt", encoding="utf-8") as f:
        return [json.loads(line, object_pairs_hook=unique) for line in f]


def checked(packet, record, contract):
    if record["contract"] != contract or record["batch"] != packet.metadata():
        raise ValueError(f"prompt, slots or design changed for {packet.key}")
    result = record["result"]
    if set(result) != {"output", "usage", "elapsed_ms", "assistant_messages"}:
        raise ValueError("unexpected response metadata")
    if not isinstance(result["output"], str) or any(
        type(v) is not int or v < 0 for v in result["usage"].values()
    ):
        raise ValueError("invalid output or usage")
    if result["assistant_messages"] < 1 or result["elapsed_ms"] < 0:
        raise ValueError("invalid timing or message count")
    return parse(packet, result["output"])


def replay(plan, records, contract, strict=True):
    """Reconstruct every request, including those that depend on earlier answers."""
    answers, queue = {}, []
    gen = plan(answers)
    for row in records:
        packet = next(gen, None)
        if packet is None:
            raise ValueError("extra response")
        queue.append(packet)
        for slot, answer in checked(packet, row, contract).items():
            key = (packet.model, packet.arm, slot)
            if key in answers:
                raise ValueError(f"duplicate response {key}")
            answers[key] = answer
    if strict and next(gen, None) is not None:
        raise ValueError("incomplete trace")
    return answers, queue, gen
