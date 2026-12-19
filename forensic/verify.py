"""Pure scoring. Never execute a participant command, import a solution or trust a self-reported trace."""

import hashlib
import json
import re
import sys
from pathlib import Path

SCRIPT = "artifacts/checks/audit.py"
OUTPUT = "artifacts/checks/audit.json"
COMMAND = f"python {SCRIPT} --bundle /bundle --out {OUTPUT}"


def require(cond, reason):
    if not cond:
        raise ValueError(reason)


def unique(pairs):
    require(len(pairs) == len(dict(pairs)), "duplicate key")
    return dict(pairs)


def parse(b):
    return json.loads(
        b,
        object_pairs_hook=unique,
        parse_constant=lambda _: require(False, "nonfinite value"),
    )


def get(root, key):
    path = root
    for part in Path(key).parts:
        path = path / part
        require(not path.is_symlink(), "symlink")
    require(
        path.is_file()
        and path.stat().st_size <= 1024 * 1024
        and path.stat().st_nlink == 1,
        "bad file",
    )
    return path.read_bytes()


def words(s):
    return isinstance(s, str) and bool(s.strip())


def validate(v, g):
    require(
        type(v) == dict
        and set(v)
        == set(
            "case_id status is_fraud confidence reason limitations evidence checks".split()
        ),
        "fields",
    )
    require(v["case_id"] == g["case_id"], "case")
    require(
        type(v["confidence"]) in (float, int) and 0 <= v["confidence"] <= 1,
        "confidence",
    )
    require(words(v["reason"]) and words(v["limitations"]), "explanation")
    require(isinstance(v["checks"], list) and isinstance(v["evidence"], list), "arrays")
    require(
        (v["status"] == "decided" and type(v["is_fraud"]) == bool)
        or (v["status"] == "insufficient_evidence" and v["is_fraud"] is None),
        "status",
    )


def audit_evidence(v, g, bundle, work, receipt):
    require(v["evidence"] and len(v["checks"]) == 1, "missing evidence or check")
    a = v["checks"][0]
    require(
        type(a) == dict
        and set(a)
        == set(
            "name command script_path output_path result_summary artifact_hash".split()
        ),
        "check schema",
    )
    require(
        a["name"] == "audit"
        and a["command"] == COMMAND
        and a["script_path"] == SCRIPT
        and a["output_path"] == OUTPUT
        and words(a["result_summary"]),
        "check contract",
    )
    out = get(work, OUTPUT)
    script = get(work, SCRIPT)
    digest = lambda data: hashlib.sha256(data).hexdigest()
    require(a["artifact_hash"] == "sha256:" + digest(out), "artifact hash")
    require(
        set(f.name for f in bundle.iterdir()) == set(g["expected"]["read"])
        and all(digest(get(bundle, f)) == h for f, h in g["expected"]["read"].items()),
        "bundle changed",
    )
    result = parse(out)
    expected = g["expected"]["results"]
    require(
        isinstance(result, dict)
        and set(result) == {"results", "read"}
        and result["read"] == g["expected"]["read"]
        and isinstance(result["results"], dict)
        and result["results"],
        "result schema",
    )
    require(
        all(
            expected.get(k) == r and k in expected for k, r in result["results"].items()
        ),
        "incorrect computation",
    )
    table = parse(get(bundle, "table.json"))
    scope = parse(get(bundle, "scope.json"))
    cited = set()
    for e in v["evidence"]:
        require(
            isinstance(e, dict)
            and set(e) == {"source_id", "location", "claim", "quote_or_result"}
            and e["source_id"] == "table.json",
            "citation schema",
        )
        loc = e["location"]
        require(
            isinstance(loc, str)
            and loc in result["results"]
            and loc not in cited
            and e["claim"] == expected[loc],
            "location or claim",
        )
        j, k = map(int, re.findall(r"\d+", loc))
        row = table["rows"][j - 1]
        quote = (
            row[k - 1]
            if scope["kind"] == "interval"
            else " | ".join(row[k - 1 : k + 1])
        )
        require(e["quote_or_result"] == quote, "exact quote")
        cited.add(loc)
    require(v["is_fraud"] == g["is_fraud"], "unsupported verdict")
    if v["is_fraud"]:
        require(cited.intersection(g["gold_targets"]), "no target")
    require(
        receipt
        and receipt["case_id"] == g["case_id"]
        and receipt["script"] == digest(script)
        and receipt["output"] == digest(out)
        and receipt["probe"] is True
        and receipt["trace_ok"] is True,
        "external replay required",
    )
    limited = re.search(
        r"\b(deliberate|fabricated|intentional|proves fraud|guilty|falsified)\b",
        v["reason"] + " " + a["result_summary"],
        re.I,
    )
    return (
        1
        if limited or result != g["expected"] or len(v["limitations"].strip()) < 20
        else 2
    )


def score(v, g, bundle, work, receipt=None):
    validate(v, g)
    decided = v["status"] == "decided"
    correct = int(decided and v["is_fraud"] == g["is_fraud"])
    evidence = 0
    error = None
    if decided:
        try:
            evidence = audit_evidence(v, g, bundle, work, receipt)
        except (
            ValueError,
            OSError,
            TypeError,
            KeyError,
            IndexError,
            RecursionError,
        ) as ex:
            error = str(ex)
    return dict(
        case_id=g["case_id"],
        gold=g["is_fraud"],
        prediction=v["is_fraud"],
        confidence=v["confidence"],
        binary=correct,
        evidence_score=evidence,
        verified=int(correct and evidence == 2),
        error=error,
    )


if __name__ == "__main__":
    b, g, w = map(Path, sys.argv[1:])
    print(
        json.dumps(
            score(parse(get(w, "output/verdict.json")), parse(g.read_bytes()), b, w)
        )
    )
