"""Standalone reference. Uses only the exposed files and independent arithmetic."""

import argparse
import hashlib
import json
import re
from fractions import Fraction as F
from pathlib import Path


def solve(bundle):
    raw = {
        k: (bundle / k).read_bytes() for k in ("paper.txt", "table.json", "scope.json")
    }
    table = json.loads(raw["table.json"])
    scope = json.loads(raw["scope.json"])
    results = {}
    for loc in scope["locations"]:
        r, c = map(int, re.findall(r"\d+", loc))
        row = table["rows"][r - 1]
        item = row[c - 1]
        if scope["kind"] == "interval":
            est, low, high = map(F, re.findall(r"(?:\d*\.\d+|\d+)", item))
            status = (
                "reversed_limits"
                if high < low
                else ("outside_interval" if est < low or est > high else "ok")
            )
        else:
            total = int(
                re.search(r"(?i)\bn\s*[=:]\s*([0-9,]+)", table["caption"])[1].replace(
                    ",", ""
                )
            )
            error = abs(F(100 * int(item), total) - F(row[c].rstrip("%")))
            status = "percentage_mismatch" if error > F(11, 20) else "ok"
        results[loc] = status
    return {
        "read": {k: hashlib.sha256(v).hexdigest() for k, v in raw.items()},
        "results": results,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.write_text(json.dumps(solve(a.bundle), sort_keys=True) + "\n")
