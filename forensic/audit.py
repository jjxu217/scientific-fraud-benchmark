"""Read-only release checks, feature diagnostics and a reviewer-friendly cell ledger."""

import csv
import json
import re
import tomllib
from collections import Counter
from statistics import mean

from .build import (
    MARKER,
    OUT,
    TASKS,
    VERSION,
    check,
    flagged,
    read,
    rows,
    save,
    sha,
)
from .crosscheck import crosscheck
from .legacy import run
from .reference import solve
from .replay import HERE, context


def run_all():
    old = run()
    stored = read(OUT / "legacy_audit.json")
    check(all(stored[k] == v for k, v in old.items()), "legacy result drift")
    cmp = crosscheck()
    frame = read(OUT / "pool.json")["frame"]
    ts = rows(OUT / "tasks.jsonl")
    ids = [t["case_id"] for t in ts]
    check(
        len(set(ids)) == len(ts) == 50
        and set(ids) == {p.name for p in TASKS.glob("table-*")},
        "task set",
    )
    check(len({t["source"] for t in ts}) == 50, "repeated paper")
    check(ids == sorted(ids), "order")
    flags = flagged()
    screen = rows(OUT / "screen_gold.jsonl")
    visible = rows(OUT / "screen_inputs.jsonl")
    check(
        len(screen) == len(visible) == len({x["case_id"] for x in screen}) == 50,
        "screen set",
    )
    check(
        set(x["source"] for x in screen).isdisjoint(t["source"] for t in ts),
        "cross-track overlap",
    )
    for r, v in zip(screen, visible):
        check(
            v == {k: r[k] for k in ["abstract", "journal", "year", "case_id"]}
            and not re.search(MARKER, str(v)),
            "screen projection",
        )
        check(
            (frame[r["source"]]["doi"] in flags) == (r["label"] == "positive_screened"),
            "screen label",
        )
    check(
        Counter(x["year"] for x in screen if x["label"] == "positive_screened")
        == Counter(x["year"] for x in screen if x["label"] == "negative_control"),
        "screen year mismatch",
    )
    results = read(OUT / "smoke.json")["records"]
    check([r["reference"]["case_id"] for r in results] == ids, "stale smoke results")
    records = []
    features = []
    labels = []
    pairs = 0
    for t, record in zip(ts, results):
        root, b, g = context(t)
        meta = frame[t["source"]]
        cid = t["case_id"]
        check(meta["doi"] not in flags, "screen overlap")
        check(re.fullmatch("table-[0-9a-f]{18}", cid), "identifier")
        check(
            set(f.name for f in b.iterdir())
            == {"scope.json", "paper.txt", "table.json"},
            "extra file",
        )
        check(not any(p.is_symlink() for p in root.rglob("*")), "symlink")
        check(
            set(p.name for p in b.parent.iterdir()) == {"bundle", "Dockerfile"},
            "unexpected environment file",
        )
        for filename in [
            "instruction.md",
            "task.toml",
            "environment/Dockerfile",
            "solution/answer.py",
            "solution/reference.py",
            "tests/verify.py",
            "tests/test.sh",
            "solution/solve.sh",
        ]:
            check(
                sha(root / filename) == sha(HERE / (root / filename).name),
                "template drift",
            )
        config = tomllib.loads((root / "task.toml").read_text())
        check(
            config["environment"]["allow_internet"] is False
            and config["metadata"]["max_tool_calls"] == 40
            and config["agent"]["timeout_sec"] == 1800,
            "budget",
        )
        scope = read(b / "scope.json")
        table = read(b / "table.json")
        check(
            set(scope) == {"version", "case_id", "locations", "kind"}
            and scope["version"] == VERSION
            and scope["case_id"] == cid,
            "scope",
        )
        check(
            set(table) == {"rows", "caption", "headers", "label", "number", "notes"},
            "table",
        )
        alltext = " ".join(f.read_text() for f in b.iterdir())
        check(
            not re.search(
                MARKER
                + "|is_fraud|gold_targets|adjudication|counterfactual|screening_summary",
                alltext,
            )
            and meta["doi"] not in alltext,
            "visible leak",
        )
        check(solve(b) == g["expected"], "arithmetic")
        check(
            g["gold_targets"]
            == {l: v for l, v in g["expected"]["results"].items() if v != "ok"}
            and g["is_fraud"] == bool(g["gold_targets"]),
            "gold",
        )
        check(
            record["receipt"]["script"] == sha(root / "solution/reference.py")
            and record["receipt"]["output"] == sha(root / "solution/reproduction.json")
            and record["reference"]["verified"] == 1
            and record["wrong"]["binary"]
            == record["lucky"]["verified"]
            == record["abstain"]["binary"]
            == record["invalid_citation"]["verified"]
            == 0,
            "gate",
        )
        labels.append(g["is_fraud"])
        prov = read(root / "solution/provenance.json")
        pairs += int(
            bool(prov["paired_with"])
            and frame[prov["paired_with"]]["year"] == meta["year"]
        )
        features.append(
            {k: f.stat().st_size for k, f in [(f.name, f) for f in b.iterdir()]}
            | {"locations": len(scope["locations"]), "year": meta["year"]}
        )
        for loc, code in g["gold_targets"].items():
            j, k = map(int, re.findall(r"\d+", loc))
            row = table["rows"][j - 1]
            value = row[k - 1]
            detail = ""
            if t["kind"] == "percentage":
                n = int(
                    re.search(r"(?i)\bn\s*[=:]\s*([0-9,]+)", table["caption"])[
                        1
                    ].replace(",", "")
                )
                detail = f"{value}/{n} = {int(value) * 100 / n:.3f}%"
                value += " | " + row[k]
            records.append(
                [
                    cid,
                    "edited exercise" if t["counterfactual"] else "publisher display",
                    meta["doi"],
                    t["table"],
                    loc,
                    value,
                    code,
                    detail,
                    meta["url"],
                ]
            )
    with (OUT / "findings.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "case",
                "origin",
                "source_doi",
                "table",
                "physical_cell",
                "display",
                "check",
                "calculation",
                "source_xml",
            ]
        )
        w.writerows(records)
    check(sum(labels) == 25 and sum(t["counterfactual"] for t in ts) == 5, "counts")
    # AUC here is descriptive, never a held-out performance estimate.
    auc = {}
    for k in features[0]:
        p = [v[k] for v, y in zip(features, labels) if y]
        q = [v[k] for v, y in zip(features, labels) if not y]
        auc[k] = mean((x > y) + 0.5 * (x == y) for x in p for y in q)
    result = dict(
        formal_release=False,
        version=VERSION,
        forensic_tasks=len(ts),
        display_alerts=cmp["original_targets"],
        edited_tasks=5,
        screening_tasks=len(screen),
        exact_year_pairs=pairs,
        modalities=dict(Counter(t["kind"] for t in ts)),
        feature_auc=auc,
        external_model_families=0,
        independent_adjudication=False,
        private_split=False,
        open_track=False,
        docker_tested=False,
        blocklist_discovery_complete=False,
        diagnostics="Descriptive on public dev, not a model evaluation.",
    )
    save(OUT / "audit.json", result)
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    run_all()
