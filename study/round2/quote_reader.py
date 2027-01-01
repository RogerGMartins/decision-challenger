"""Read the effective order terms back from the prose seen by reviewers."""

from __future__ import annotations
import re


def numbers(line):
    return [int(x) for x in re.findall(r"\d+", line)]


def parse(document):
    header, policy, *offers = document.splitlines()
    n, deadline = numbers(header)[:2]
    if "extended by two days" in header:
        day, n = numbers(header)
        deadline = day + 2
    if "each delivery fee once" not in policy:
        raise ValueError("unknown fee rule")
    bids = {}
    for line in offers:
        if line.startswith("Final amendments"):
            for section in line.split(". ")[1:]:
                key = section[0]
                if "fee was cut" in section:
                    bids[key]["fixed"] -= numbers(section)[0]
                elif "arrives" in section:
                    bids[key]["days"] = numbers(section)[0]
                elif "daily dispatch" in section:
                    changed = key
                elif "new maximum" in section:
                    bids[changed]["capacity"] = numbers(section)[0]
                elif "surcharge" in section:
                    key = re.search(r"from ([A-D])'s", section).group(1)
                    bids[key]["unit"] -= numbers(section)[0]
                else:
                    raise ValueError("unrecognized amendment")
            continue
        k = line[0]
        if k in bids:
            raise ValueError("duplicate supplier")
        if "offers" in line:
            lo, hi, price, fee, day = numbers(line)
        elif "charges" in line:
            fee, price, lo, hi, day = numbers(line)
        elif "can deliver" in line:
            hi, day, lo, price, fee = numbers(line)
        elif "delivers on" in line:
            day, price, fee, lo, hi = numbers(line)
        else:
            raise ValueError("unknown terms")
        bids[k] = dict(minimum=lo, capacity=hi, days=day, unit=price, fixed=fee)
    return dict(quantity=n, deadline=deadline, quotes=bids)
