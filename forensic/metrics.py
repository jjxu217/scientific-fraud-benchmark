from collections import Counter
from itertools import groupby

from .legacy import check


def metrics(rows):
    n = len(rows)
    check(n and len({r["case_id"] for r in rows}) == n, "missing or duplicate case")
    correct = sum(r["binary"] for r in rows)
    decided = [r for r in rows if r["prediction"] is not None]
    d = len(decided)
    cm = Counter((r["gold"], r["prediction"]) for r in rows)
    tp = cm[True, True]
    fp = cm[False, True]
    pos = sum(r["gold"] for r in rows)
    div = lambda a, b: a / b if b else None
    curve = []
    covered = errors = 0
    for conf, group in groupby(
        sorted(decided, key=lambda r: -r["confidence"]), key=lambda r: r["confidence"]
    ):
        for r in group:
            covered += 1
            errors += 1 - r["binary"]
        curve.append(dict(threshold=conf, coverage=covered / n, risk=errors / covered))
    ece = 0
    for _, group in groupby(
        sorted(decided, key=lambda r: r["confidence"]),
        key=lambda r: min(9, int(10 * r["confidence"])),
    ):
        ece += abs(sum(r["confidence"] - r["binary"] for r in group))
    return dict(
        total=n,
        correct=correct,
        binary_score=100 * correct / n,
        verified_score=100 * sum(r["verified"] for r in rows) / n,
        evidence_score=sum(r["evidence_score"] for r in rows) / n,
        coverage=d / n,
        selective_accuracy=div(correct, d),
        abstention_rate=(n - d) / n,
        precision=div(tp, tp + fp),
        positive_recall=div(tp, pos),
        f1=div(2 * tp, pos + tp + fp),
        fpr=div(fp, n - pos),
        confusion={
            str(g): {str(p): cm[g, p] for p in (True, False, None)}
            for g in (True, False)
        },
        ece_decided=div(ece, d),
        brier_decided=div(
            sum((r["confidence"] - r["binary"]) ** 2 for r in decided), d
        ),
        coverage_risk=curve,
    )
