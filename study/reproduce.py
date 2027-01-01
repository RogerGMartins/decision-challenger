"""Recompute estimates from released paired differences and block counts. Requires no responses."""

from collections import Counter, defaultdict
import csv
import json
from math import isclose
from random import Random
import sys
from .run import ROOT, check_design
from .statistics import percentile, paired_bootstrap

DATA = ROOT / "results"
# Blocks, presentations per policy, sound starts, bootstrap seed, reference, challengers.
DESIGNS = {
    "confirm": (12, 576, 288, 861504, "nudge", ("compact", "check_list")),
    "revision": (16, 384, 192, 726051, "nudge", ("compact", "screen_compact", "solve")),
    "signal": (12, 216, 72, 641829, "nudge", ("change", "ledger", "solve")),
    "sequence": (12, 432, 144, 732602, "first", ("last",)),
    "panel": (12, 96, 48, 726338, "sol", ("majority",)),
}
FIELDS = "n sound improved damaged flawed_worse".split()


def require(ok, label):
    if not ok:
        raise ValueError(label)


def table(name, names):
    with (DATA / name).open(encoding="utf8", newline="") as f:
        rows = csv.DictReader(f)
        require(rows.fieldnames == names, "Unexpected columns")
        for r in rows:
            require(None not in r and None not in r.values(), "Malformed row")
            yield r


def local(summary):
    values, cells = {}, {}
    for r in table("paired.csv", ["stratum", "unit", "correct_difference"]):
        i, c, v = map(int, r.values())
        require(c not in values and abs(v) <= 4, "Duplicate unit or impossible difference")
        cells[c] = i
        values[c] = {"difference": v / 4}
    require(
        set(values) == set(range(1, 289))
        and Counter(cells.values()) == {i: 6 for i in range(1, 49)},
        "Bad strata",
    )
    result = paired_bootstrap(values, cells)["difference"]
    expected = summary["primary"]
    for v, w in zip(
        [result["estimate"], *result["ci95"]],
        [expected["estimate"], *expected["ci95"]],
        strict=True,
    ):
        require(isclose(v, w, abs_tol=0.000000006), "Local estimate differs")
    policies = summary["policies"]
    diff = policies["selective"]["all"]["correct"] - policies["nudge"]["all"]["correct"]
    require(isclose(diff / 1152, result["estimate"]), "Local totals differ")
    return result


def blocks():
    out = defaultdict(dict)
    for row in table("blocks.csv", ["stage", "block", "method", *FIELDS]):
        name, arm, i = row["stage"], row["method"], int(row["block"])
        require(name in DESIGNS and (i, arm) not in out[name], "Unknown or duplicate group")
        v = Counter({k: int(row[k]) for k in FIELDS})
        require(
            min(v.values()) >= 0
            and v["damaged"] <= v["sound"]
            and v["sound"] + v["improved"] + v["flawed_worse"] <= v["n"],
            "Impossible counts",
        )
        v["net"] = v["improved"] - v["damaged"] - v["flawed_worse"]
        out[name][i, arm] = v
    return out


def policies(name, section):
    if name == "sequence":
        return {m: section["overall"][m] for m in ("first", "last")}
    return section.get("primary", section)["policies"]


def contrasts(name, rows, section):
    b, n, sound, seed, reference, arms = DESIGNS[name]
    expected = policies(name, section)
    expect_keys = {(i, m) for i in range(b) for m in expected}
    require(set(rows) == expect_keys, "Incomplete schedule: " + name)
    totals = defaultdict(Counter)
    for (i, m), v in rows.items():
        require(v["n"] == n // b and v["sound"] == rows[i, reference]["sound"], "Unpaired group")
        totals[m].update(v)
    for m, v in totals.items():
        require(
            v["sound"] == sound
            and all(
                v[k] == expected[m][k] for k in ("n", "improved", "damaged", "flawed_worse", "net")
            ),
            "Count mismatch: " + name + "/" + m,
        )
    rng = Random(seed)
    differences = [[rows[i, m]["net"] - rows[i, reference]["net"] for m in arms] for i in range(b)]
    samples = [[] for _ in arms]
    for _ in range(20000):
        draw = rng.choices(differences, k=b)
        for vec, sample in zip(zip(*draw), samples, strict=True):
            sample.append(sum(vec) * (100 / n))
    tail = 0.025 / len(arms)
    for m, sample in zip(arms, samples, strict=True):
        sample.sort()
        bounds = [percentile(sample, p) for p in (tail, 1 - tail)]
        v, base = totals[m], totals[reference]
        point = (v["net"] - base["net"]) * (100 / n)
        checks = dict(
            positive_lower=bounds[0] > 0,
            gain_at_least_five=point >= 5,
            no_material_upside_loss=base["improved"] - v["improved"] <= 0.02 * (n - sound),
            protect_sound=v["damaged"] <= 0.02 * sound,
        )
        original = section["planned"]
        if len(arms) > 1:
            original = original[m]
        published = [
            original.get("estimate", original.get("net_per_100_difference")),
            *original.get("interval", original.get("ci975")),
        ]
        require(
            all(
                isclose(x, y, abs_tol=1e-9)
                for x, y in zip([point, *bounds], published, strict=True)
            ),
            "Contrast differs: " + name + "/" + m,
        )
        require(
            checks == original["checks"] and all(checks.values()) == original["passes"],
            "Practical criteria differ",
        )
        yield {
            "stage": name,
            "method": m,
            "estimate": point,
            "interval": bounds,
            "passes": all(checks.values()),
        }


def offline(event, args):
    if event.startswith(
        ("socket.", "subprocess.", "os.spawn", "os.exec", "os.posix_spawn")
    ) or event in ("os.system", "os.startfile"):
        raise RuntimeError("Offline analysis cannot use external programs or sockets")


def main():
    from .preflight import scan
    from .round2.rerun import STAGES, schedule
    from .publish import render

    scan()
    check_design()
    print(
        sum(len(schedule(k)) for k in STAGES),
        "original request identities checked across nine independent schedules.",
    )
    first = local(json.loads((DATA / "primary.json").read_bytes()))
    print(
        f"Local accuracy difference {100*first['estimate']:+.2f} percentage points. 288 paired briefs."
    )
    s = json.loads((DATA / "followup.json").read_bytes())
    counts = blocks()
    results = [item for k in DESIGNS for item in contrasts(k, counts[k], s[k])]
    for r in results:
        lo, hi = r["interval"]
        print(f"{r['stage']:10} {r['method']:15} {r['estimate']:+.2f} [{lo:+.2f}, {hi:+.2f}]")
    require(len(results) == 10, "Unexpected contrast count")
    for name, page in render().items():
        require(
            (ROOT / "report" / name).read_bytes() == page.encode("utf8"), "Report differs: " + name
        )
    print(
        "PASS. Primary interval, ten planned comparisons and HTML reproduced from public statistics."
    )
    print("Raw response parsing and judgments cannot be verified from this release.")


if __name__ == "__main__":
    sys.addaudithook(offline)
    main()
