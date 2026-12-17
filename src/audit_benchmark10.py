from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/benchmark10"


def main() -> None:
    cases = [json.loads(line) for line in (DATA / "cases.jsonl").read_text().splitlines()]
    inputs = [json.loads(line) for line in (DATA / "inputs.jsonl").read_text().splitlines()]
    assert len(cases) == len(inputs) == 10
    assert Counter(row["label"] for row in cases) == {"positive_screened": 5, "negative_control": 5}
    assert len({row["case_id"] for row in cases}) == 10
    assert [row["case_id"] for row in cases] == [row["case_id"] for row in inputs]
    assert all(re.fullmatch(r"task-[0-9a-f]{12}", row["case_id"]) for row in inputs)
    forbidden = {"label", "screening_summary", "screening_source", "doi", "paper_url", "title", "gold", "gold_label"}
    leaked_keys = sorted(forbidden.intersection(inputs[0]))
    assert not leaked_keys, leaked_keys
    assert all(row["abstract"].strip() for row in inputs)

    by_group = defaultdict(list)
    for case in cases:
        by_group[case["label"]].append(case)
    for field in ("abstract", "journal", "year"):
        pos = [len(str(row[field])) for row in by_group["positive_screened"]]
        neg = [len(str(row[field])) for row in by_group["negative_control"]]
        print(field, {"positive_mean": sum(pos) / len(pos), "negative_mean": sum(neg) / len(neg), "positive_missing": sum(x == 0 for x in pos), "negative_missing": sum(x == 0 for x in neg)})
    print(json.dumps({"status": "pass", "n": 10, "forbidden_input_keys": leaked_keys, "label_order": [row["label"] for row in cases]}, indent=2))


if __name__ == "__main__":
    main()
