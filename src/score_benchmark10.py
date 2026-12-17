from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/benchmark10"
LABELS = ["positive_screened", "negative_control"]
PREDICTIONS = LABELS + ["abstain"]


def finite01(value: object) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(value) and 0 <= value <= 1


def main() -> None:
    gold_rows = [json.loads(line) for line in (DATA / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
    input_rows = {row["case_id"]: row for row in (json.loads(line) for line in (DATA / "inputs.jsonl").read_text(encoding="utf-8").splitlines())}
    outputs = [json.loads(line) for line in (DATA / "model_outputs.jsonl").read_text(encoding="utf-8").splitlines()]
    gold = {row["case_id"]: row for row in gold_rows}
    errors: list[str] = []
    expected_ids = set(gold)
    output_ids = [row.get("case_id") for row in outputs]
    if len(outputs) != len(expected_ids): errors.append(f"expected {len(expected_ids)} outputs, got {len(outputs)}")
    if len(set(output_ids)) != len(output_ids): errors.append("duplicate output case_id")
    if set(output_ids) != expected_ids: errors.append("output case set does not exactly match gold case set")
    models = {row.get("model") for row in outputs}
    versions = {row.get("dataset_version") for row in outputs}
    if len(models) != 1: errors.append(f"model/version inconsistency: models={models}")
    if versions != {"benchmark10-track-s-v1"}: errors.append(f"dataset_version mismatch: {versions}")

    y_true, y_pred, probs = [], [], []
    grounded, evidence_total = 0, 0
    invalid_rows = 0
    for row in outputs:
        cid = row.get("case_id")
        if cid not in gold or cid not in input_rows:
            invalid_rows += 1
            continue
        pred = row.get("prediction")
        p = row.get("probabilities")
        if pred not in PREDICTIONS or not isinstance(p, dict) or any(not finite01(p.get(k)) for k in PREDICTIONS) or abs(sum(p.get(k, 0) for k in PREDICTIONS) - 1) > 1e-5:
            errors.append(f"invalid prediction/probabilities for {cid}")
            invalid_rows += 1
            continue
        if not finite01(row.get("confidence")):
            errors.append(f"invalid confidence for {cid}")
            invalid_rows += 1
            continue
        evidence = row.get("evidence")
        if not isinstance(evidence, list) or any(not isinstance(x, str) for x in evidence):
            errors.append(f"invalid evidence list for {cid}")
            invalid_rows += 1
            continue
        abstract = input_rows[cid]["abstract"]
        evidence_total += len(evidence)
        grounded += sum(1 for quote in evidence if quote.strip() and quote.strip() in abstract)
        y_true.append(gold[cid]["label"])
        y_pred.append(pred)
        probs.append(p)

    if errors or invalid_rows:
        status = "invalid"
    else:
        status = "valid"
    matrix = {label: {other: 0 for other in PREDICTIONS} for label in LABELS}
    for true, pred in zip(y_true, y_pred):
        matrix[true][pred] += 1
    per_class = {}
    for label in LABELS:
        tp = matrix[label][label]
        fp = sum(matrix[other][label] for other in LABELS if other != label)
        fn = sum(matrix[label][other] for other in PREDICTIONS if other != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1}
    n = len(y_true)
    correct = sum(true == pred for true, pred in zip(y_true, y_pred))
    covered = sum(pred != "abstain" for pred in y_pred)
    brier = sum((p["positive_screened"] - (true == "positive_screened")) ** 2 for true, p in zip(y_true, probs)) / n if n else None
    logloss = sum(-math.log(max(p["positive_screened"] if true == "positive_screened" else p["negative_control"], 1e-15)) for true, p in zip(y_true, probs)) / n if n else None
    report = {
        "status": status,
        "benchmark": "scientific-fraud-benchmark-mvp-10",
        "track": "S-screening-signal",
        "model": next(iter(models), None),
        "dataset_version": "benchmark10-track-s-v1",
        "n": n,
        "invalid_rate": invalid_rows / len(outputs) if outputs else 1.0,
        "accuracy": correct / n if n else None,
        "balanced_accuracy": sum(x["recall"] for x in per_class.values()) / len(LABELS) if n else None,
        "macro_f1": sum(x["f1"] for x in per_class.values()) / len(LABELS) if n else None,
        "coverage": covered / n if n else 0.0,
        "abstention_rate": y_pred.count("abstain") / n if n else 1.0,
        "selective_accuracy": sum(true == pred for true, pred in zip(y_true, y_pred) if pred != "abstain") / covered if covered else None,
        "brier_score": brier,
        "log_loss": logloss,
        "confusion_matrix": matrix,
        "per_class": per_class,
        "prediction_counts": dict(Counter(y_pred)),
        "evidence_grounding": {"grounded_quotes": grounded, "total_quotes": evidence_total, "grounding_rate": grounded / evidence_total if evidence_total else None},
        "verification_errors": errors,
        "label_semantics": "positive_screened vs negative_control; not confirmed fraud detection",
    }
    (DATA / "score.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    raise SystemExit(1 if status == "invalid" else 0)


if __name__ == "__main__":
    main()
