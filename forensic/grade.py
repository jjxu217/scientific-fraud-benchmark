"""Score an operator-monitored directory with clean per-check replay."""

import argparse
import json
from pathlib import Path

from .build import OUT, VERSION, read
from .metrics import metrics
from .replay import evaluate


def report(records, model):
    return dict(
        model=model,
        version=VERSION,
        track="table-dev",
        scores={
            k: metrics([r for r in records if r["case_id"] in ids])
            for k, ids in read(OUT / "slices.json").items()
        },
        records=records,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("submissions", type=Path)
    p.add_argument("monitor", type=Path)
    p.add_argument("--model", required=True)
    a = p.parse_args()
    print(
        json.dumps(
            report(evaluate(a.submissions, a.monitor, a.model), a.model), indent=2
        )
    )
