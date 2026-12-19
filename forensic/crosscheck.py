"""Compare original displays against an independently hosted PMC v1 copy."""

import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .build import (
    OUT,
    RAW,
    TASKS,
    check,
    digest,
    extracts,
    from_cache,
    pack,
    read,
    rows,
    save,
    text,
    unpack,
)


def normalize(s):
    return re.sub(r"\s+", "", s).translate(str.maketrans("–—−", "---"))


def full_table(raw, t):
    article = ET.fromstring(raw)
    doi = text(article.find('.//article-id[@pub-id-type="doi"]')).lower()
    check(doi == "10.1371/journal.pone." + t["source"], "PMC DOI mismatch")
    tab = next(
        v
        for v in article.findall(".//table-wrap")
        if text(v.find("label")).strip(".") == t["table"]
    )
    return tab


def compare(t, raw):
    root = TASKS / t["case_id"]
    b = root / "environment/bundle"
    scope = read(b / "scope.json")
    g = read(root / "tests/gold.json")
    table = (
        read(root / "solution/original_table.json")
        if t["counterfactual"]
        else read(b / "table.json")
    )
    if raw is None:
        tab = ET.fromstring(extracts()[t["source"]]["pmc"])
        check(text(tab.find("label")).strip(".") == t["table"], "PMC table mismatch")
    else:
        tab = full_table(raw, t)

    cells = [
        [text(c) for c in tr if c.tag in ("td", "th")]
        for tr in tab.findall(".//tbody/tr")
    ]
    delta = []
    for loc in scope["locations"]:
        j, k = map(int, re.findall(r"\d+", loc))
        n = 2 if t["kind"] == "percentage" else 1
        first = table["rows"][j - 1][k - 1 : k - 1 + n]
        second = cells[j - 1][k - 1 : k - 1 + n]
        if list(map(normalize, first)) != list(map(normalize, second)):
            delta.append([loc, first, second])
    if t["kind"] == "percentage":

        def denominator(s):
            return re.search(r"(?i)\bn\s*[=:]\s*([0-9,]+)", s)[1]

        check(
            denominator(table["caption"]) == denominator(text(tab.find("caption"))),
            "N differs",
        )
    return dict(
        case_id=t["case_id"],
        source=t["source"],
        n=t["cells"],
        differences=delta,
        original_target_count=0 if t["counterfactual"] else len(g["gold_targets"]),
        counterfactual_reverted=t["counterfactual"],
    )


def crosscheck(cache=None):
    sources = {} if cache else read(OUT / "pmc_sources.json")
    results = []
    for t in rows(OUT / "tasks.jsonl"):
        d = t["source"]
        file = "pmc" + d + ".xml"
        path = RAW / (file + ".gz")
        if cache:
            m, b = from_cache(cache, file)
            pack(path, b)
            sources[d] = m
        raw = unpack(path) if cache else None
        observed = digest(raw) if cache else extracts()[d]["pmc_hash"]
        check(observed == sources[d]["sha256"], "PMC hash mismatch")
        results.append(compare(t, raw))
    if cache:
        save(OUT / "pmc_sources.json", sources)
    report = dict(
        papers=len(results),
        cells=sum(r["n"] for r in results),
        disagreements=sum(len(r["differences"]) for r in results),
        original_targets=sum(r["original_target_count"] for r in results),
        cases=results,
    )
    print({k: v for k, v in report.items() if k != "cases"})
    save(OUT / "crosscheck.json", report)
    check(report["papers"] == 50 and not report["disagreements"], "crosscheck failed")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--freeze", type=Path)
    crosscheck(p.parse_args().freeze)
