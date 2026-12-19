"""Only the reviewed, bundled reference can run without Docker."""

import concurrent.futures
import copy
import json
import tempfile
from pathlib import Path

from .answer import answer
from .build import OUT, check, read, rows, save
from .metrics import metrics
from .replay import HERE, OUTPUT, SCRIPT, context, once, replay, score


def test_task(t):
    root, bundle, g = context(t)
    with tempfile.TemporaryDirectory() as tmp:
        w = Path(tmp)
        f = w / SCRIPT
        f.parent.mkdir(parents=True)
        f.write_bytes((HERE / "reference.py").read_bytes())
        check(
            f.read_bytes() == (root / "solution/reference.py").read_bytes(),
            "stale reference",
        )
        data = once(f.read_bytes(), bundle, True)
        (w / OUTPUT).write_bytes(data)
        check(
            json.loads(data)
            == g["expected"]
            == read(root / "solution/reproduction.json"),
            "independent arithmetic",
        )
        v = answer(bundle, w)
        receipt = replay(w, bundle, g, True, trusted=True)
        good = score(v, g, bundle, w, receipt)
        wrong = score(dict(v, is_fraud=not v["is_fraud"]), g, bundle, w, receipt)
        lucky = score(dict(v, evidence=[], checks=[]), g, bundle, w, receipt)
        abstain = score(
            dict(
                v, status="insufficient_evidence", is_fraud=None, evidence=[], checks=[]
            ),
            g,
            bundle,
            w,
        )
        tampered = copy.deepcopy(v)
        tampered["evidence"][0]["location"] = "R9999C1"
        bogus = score(tampered, g, bundle, w, receipt)
        check(
            (good["binary"], good["evidence_score"], good["verified"]) == (1, 2, 1),
            str(good),
        )
        check(
            wrong["binary"]
            == lucky["verified"]
            == lucky["evidence_score"]
            == abstain["binary"]
            == abstain["evidence_score"]
            == bogus["evidence_score"]
            == 0
            and lucky["binary"] == 1,
            "negative tests",
        )
        save(root / "solution/verdict.json", v)
        (root / "solution/reproduction.json").write_bytes(data)
        save(
            root / "solution/trajectory.json",
            dict(
                mode="trusted seccomp smoke only",
                steps=[
                    "Read scope, paper and displayed table",
                    "Evaluate each indexed cell with rational arithmetic",
                    "Write result, cite evidence and hash output",
                    "Replay computation in fresh process",
                    "Recompute after modifying one scoped cell",
                ],
                receipt=receipt,
            ),
        )
        return dict(
            reference=good,
            wrong=wrong,
            lucky=lucky,
            abstain=abstain,
            invalid_citation=bogus,
            receipt=receipt,
        )


def main():
    tasks = rows(OUT / "tasks.jsonl")
    check(len(tasks) == 50, "expected 50")
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        records = list(pool.map(test_task, tasks))
    report = {
        name: metrics([r[name] for r in records])
        for name in ["reference", "wrong", "lucky", "abstain", "invalid_citation"]
    }
    save(
        OUT / "smoke.json",
        dict(
            status="DEV ONLY. Trusted reference, Linux seccomp. No external model or Docker attestation.",
            metrics=report,
            records=records,
        ),
    )
    print({k: (v["binary_score"], v["verified_score"]) for k, v in report.items()})


if __name__ == "__main__":
    main()
