from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/benchmark10"


def main() -> None:
    gold = {json.loads(line)["case_id"]: json.loads(line) for line in (DATA / "cases.jsonl").read_text(encoding="utf-8").splitlines()}
    outputs = [json.loads(line) for line in (DATA / "model_outputs.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(outputs) == 10
    assert len({row["case_id"] for row in outputs}) == 10
    y_true = [gold[row["case_id"]]["label"] for row in outputs]
    y_pred = [row["prediction"] for row in outputs]
    labels = ["positive_screened", "negative_control"]
    matrix = {label: {other: 0 for other in labels + ["abstain"]} for label in labels}
    for true, pred in zip(y_true, y_pred):
        matrix[true][pred] += 1
    correct = sum(true == pred for true, pred in zip(y_true, y_pred))
    per_class = {}
    for label in labels:
        tp = matrix[label][label]
        fp = sum(matrix[other][label] for other in labels if other != label)
        fn = sum(matrix[label][other] for other in labels + ["abstain"] if other != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1}
    macro_f1 = sum(x["f1"] for x in per_class.values()) / len(labels)
    report = {
        "benchmark": "scientific-fraud-benchmark-mvp-10",
        "model": outputs[0]["model"],
        "n": len(outputs),
        "accuracy": correct / len(outputs),
        "balanced_accuracy": sum(x["recall"] for x in per_class.values()) / len(labels),
        "macro_f1": macro_f1,
        "abstention_rate": y_pred.count("abstain") / len(y_pred),
        "confusion_matrix": matrix,
        "per_class": per_class,
        "prediction_counts": dict(Counter(y_pred)),
        "label_semantics": "positive_screened vs negative_control; not confirmed fraud detection",
    }
    (DATA / "score.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
