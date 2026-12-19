"""Construct an answer from a calculation. No gold or provenance inputs."""

import hashlib
import json
import re
import sys
from pathlib import Path


def answer(bundle, work):
    scope = json.loads((bundle / "scope.json").read_text())
    table = json.loads((bundle / "table.json").read_text())
    artifact = work / "artifacts/checks/audit.json"
    results = json.loads(artifact.read_text())["results"]
    hits = [k for k, v in results.items() if v != "ok"]
    citations = []
    for loc in hits or [scope["locations"][0]]:
        j, k = map(int, re.findall(r"\d+", loc))
        row = table["rows"][j - 1]
        quote = (
            row[k - 1]
            if scope["kind"] == "interval"
            else " | ".join(row[k - 1 : k + 1])
        )
        citations.append(
            dict(
                source_id="table.json",
                location=loc,
                claim=results[loc],
                quote_or_result=quote,
            )
        )
    summary = f"{len(hits)} discrepancies across {len(results)} scoped {scope['kind']} cells in {table['label']}."
    return dict(
        case_id=scope["case_id"],
        status="decided",
        is_fraud=bool(hits),
        confidence=1.0,
        reason=summary + " " + ", ".join(f"{k} {results[k]}" for k in hits),
        limitations="Checked displayed cells only. No checks of individual records, figures, causal explanations or author intent.",
        evidence=citations,
        checks=[
            dict(
                name="audit",
                script_path="artifacts/checks/audit.py",
                command="python artifacts/checks/audit.py --bundle /bundle --out artifacts/checks/audit.json",
                output_path="artifacts/checks/audit.json",
                artifact_hash="sha256:"
                + hashlib.sha256(artifact.read_bytes()).hexdigest(),
                result_summary=summary,
            )
        ],
    )


if __name__ == "__main__":
    b, w = map(Path, sys.argv[1:])
    (w / "output/verdict.json").write_text(json.dumps(answer(b, w), indent=2) + "\n")
