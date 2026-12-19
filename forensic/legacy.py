"""Read-only independent reconstruction. No imports from the original pipeline."""

import hashlib
import json
import math
import random
import re
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data/benchmark10"
OUT = ROOT / "data/audit50"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    return list(map(json.loads, path.read_text().splitlines()))


def save(path, obj):
    path.write_text(
        json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
        + "\n"
    )


def check(condition, message):
    if not condition:
        raise ValueError(message)


def inspect(g, x):
    check(len(g) == len(x) == 10, "cardinality")
    for k in ["doi", "case_id", "abstract"]:
        check(len({r[k].strip().casefold() for r in g}) == 10, k)
    for a, b in zip(g, x):
        check(
            b == {k: a[k] for k in ("case_id", "abstract", "journal", "year")},
            "non-public field, order or value drift",
        )
        check(
            b["abstract"].strip() and re.fullmatch("task-[0-9a-f]{12}", b["case_id"]),
            "empty or bad ID",
        )
        check(
            not re.search(
                r"blacklight|positive_screened|negative_control|pubpeer|retract(ed|ion)|expression of concern|10\.\d{4,9}/",
                str(b),
                re.I,
            ),
            "possible leak",
        )
        check(a["title"].lower() not in b["abstract"].lower(), "title leak")


def run():
    g = rows(D / "cases.jsonl")
    x = rows(D / "inputs.jsonl")
    y = rows(D / "model_outputs.jsonl")
    inspect(g, x)
    pos = "positive_screened"
    neg = "negative_control"
    old = rows(ROOT / "data/processed/screened-500.jsonl")
    flagged = {r["paper_id"][4:].lower() for r in old}
    check(
        len(flagged) == 500 and Counter(r["label"] for r in g) == {pos: 5, neg: 5},
        "labels",
    )
    check(all((r["doi"] in flagged) == (r["label"] == pos) for r in g), "membership")
    check(
        Counter(r["case_id"] for r in y) == Counter(r["case_id"] for r in g),
        "output IDs",
    )
    check(
        {r["model"] for r in y} == {"gpt-6-luna"}
        and {r["dataset_version"] for r in y} == {"benchmark10-track-s-v1"},
        "versions",
    )
    index = {r["case_id"]: r for r in g}
    matrix = Counter()
    quotes = 0
    loss = []
    brier = []
    for r in y:
        a = index[r["case_id"]]
        p = r["probabilities"]
        check(
            set(p) == {pos, neg, "abstain"}
            and r["prediction"] in p
            and all(
                type(v) in (float, int) and 0 <= v <= 1
                for v in [*p.values(), r["confidence"]]
            )
            and abs(sum(p.values()) - 1) < 1e-5,
            "probabilities",
        )
        matrix[a["label"], r["prediction"]] += 1
        loss.append(-math.log(max(p[a["label"]], 1e-15)))
        brier.append((p[pos] - (a["label"] == pos)) ** 2)
        for q in r["evidence"]:
            check(q.strip() and q.strip() in a["abstract"], "quote mismatch")
            quotes += 1
    score = json.loads((D / "score.json").read_text())
    check(
        all(
            matrix[l, h] == score["confusion_matrix"][l][h]
            for l in [pos, neg]
            for h in [pos, neg, "abstain"]
        ),
        "confusion",
    )
    hits = sum(matrix[l, l] for l in (pos, neg))
    covered = 10 - sum(matrix[l, "abstain"] for l in [pos, neg])
    f1 = mean(
        2 * matrix[l, l] / (5 + sum(matrix[t, l] for t in [pos, neg]))
        for l in [pos, neg]
    )
    values = dict(
        accuracy=hits / 10,
        balanced_accuracy=hits / 10,
        macro_f1=f1,
        coverage=covered / 10,
        selective_accuracy=hits / covered,
        brier_score=mean(brier),
        log_loss=mean(loss),
    )
    check(
        all(math.isclose(v, score[k]) for k, v in values.items())
        and quotes
        == score["evidence_grounding"]["total_quotes"]
        == score["evidence_grounding"]["grounded_quotes"],
        "metric drift",
    )
    order = list(range(10))
    random.Random(20261217).shuffle(order)
    check([i < 5 for i in order] == [r["label"] == pos for r in g], "order replay")
    pilot = sha(ROOT / "data/processed/pilot-10.jsonl")
    return dict(
        upstream="e3f3cfb3a3d22a26b78e188a2ca1ce161865f79b",
        hashes={f.name: sha(f) for f in D.glob("*") if f.is_file()},
        recomputed=values,
        exact_quotes=quotes,
        n=10,
        projection_and_marker_checks="pass",
        screened500_membership_matches=10,
        abstract_length={
            l: mean(len(r["abstract"]) for r in g if r["label"] == l)
            for l in (pos, neg)
        },
        pilot_hash_used_as_raw_manifest=pilot
        == json.loads((D / "source_manifest.json").read_text())[
            "blacklight_manifest_sha256"
        ],
        fallback_controls=sum("fallback" in r.get("matched_to_journal", "") for r in g),
        public_shuffle_inversion_hits=10,
        titlecase_predicts_screened_hits=sum(
            r["journal"].istitle() == (r["label"] == pos) for r in g
        ),
        original_control_pool_frozen=False,
        closed_forensic_gate="BLOCKED",
        families_with_closed_runs=0,
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
