"""Build a small, complete benchmark for screening-signal classification.

This first benchmark measures whether a model can classify the published
Blacklight screening signal under a fixed evidence bundle. It is not a claim
that the positive papers are confirmed fraudulent.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POSITIVE_SOURCE = ROOT / "data/processed/pilot-10.jsonl"
OUT_DIR = ROOT / "data/benchmark10"
FLAGGED_DOIS = {
    json.loads(line)["paper_id"].removeprefix("doi:").lower()
    for line in POSITIVE_SOURCE.read_text(encoding="utf-8").splitlines()
}


def search(query: str, page_size: int = 25) -> list[dict]:
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode(
        {"query": query, "format": "json", "pageSize": page_size, "resultType": "core"}
    )
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response).get("resultList", {}).get("result", [])


def doi_of(row: dict) -> str:
    return (row.get("doi") or "").lower().strip()


def normalized(row: dict) -> dict:
    doi = doi_of(row)
    return {
        "doi": doi,
        "title": row.get("title", ""),
        "journal": row.get("journalTitle") or row.get("journalInfo", {}).get("journal", {}).get("title", ""),
        "year": int(row.get("pubYear") or 0),
        "abstract": row.get("abstractText", ""),
        "paper_url": f"https://doi.org/{doi}" if doi else row.get("fullTextUrlList", {}).get("fullTextUrl", [{}])[0].get("url", ""),
        "europepmc_id": row.get("pmid") or row.get("id", ""),
    }


def main() -> None:
    source_rows = [json.loads(line) for line in POSITIVE_SOURCE.read_text(encoding="utf-8").splitlines()[:5]]
    positives = []
    for row in source_rows:
        doi = row["paper_id"].removeprefix("doi:")
        hits = search(f'EXT_ID:"{doi}"')
        meta = normalized(hits[0]) if hits else {"doi": doi, "title": row["title"], "journal": row["journal"], "year": row["year"], "abstract": "", "paper_url": row["paper_link"], "europepmc_id": ""}
        meta.update({"screening_summary": row["screening_summary"], "screening_source": "https://blacklight.science/posts/papers-report-rng-data"})
        positives.append(meta)

    controls = []
    for positive in positives:
        query = f'JOURNAL:"{positive["journal"]}" AND PUB_YEAR:[{positive["year"] - 1} TO {positive["year"] + 1}]'
        for hit in search(query):
            meta = normalized(hit)
            title = meta["title"].lower()
            if not meta["doi"] or meta["doi"] in FLAGGED_DOIS:
                continue
            if any(word in title for word in ("correction", "retraction", "expression of concern")):
                continue
            if any(meta["doi"] == item["doi"] for item in controls):
                continue
            meta.update({"matched_to_journal": positive["journal"], "matched_to_year": positive["year"], "screening_summary": ""})
            controls.append(meta)
            break
        if len(controls) == len(positives):
            break

    # If an exact journal/year match is unavailable, fill from the same
    # Europe PMC biomedical corpus and nearby publication years. The fallback
    # remains explicitly marked as an unflagged control, not as proven clean.
    if len(controls) < len(positives):
        fallback_hits = search("PUB_YEAR:[2025 TO 2026] AND HAS_ABSTRACT:Y", page_size=100)
        for hit in fallback_hits:
            meta = normalized(hit)
            title = meta["title"].lower()
            if not meta["doi"] or meta["doi"] in FLAGGED_DOIS:
                continue
            if any(meta["doi"] == item["doi"] for item in controls):
                continue
            if any(word in title for word in ("correction", "retraction", "expression of concern")):
                continue
            meta.update({"matched_to_journal": "Europe PMC nearby-year fallback", "matched_to_year": 2026, "screening_summary": ""})
            controls.append(meta)
            if len(controls) == len(positives):
                break

    if len(positives) != 5 or len(controls) != 5:
        raise RuntimeError(f"expected 5 positives and 5 controls, got {len(positives)} and {len(controls)}")

    cases = []
    for index, row in enumerate(positives + controls, start=1):
        label = "positive_screened" if index <= 5 else "negative_control"
        cases.append({
            "case_id": f"benchmark10-{index:02d}",
            "label": label,
            "label_definition": "public Blacklight screening signal" if label == "positive_screened" else "not present in the selected Blacklight screening manifest",
            "evidence_status": "screened_signal_not_confirmed_fraud" if label == "positive_screened" else "unflagged_control_not_proof_of_cleanliness",
            **row,
        })

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with (OUT_DIR / "cases.jsonl").open("w", encoding="utf-8") as handle:
        for case in cases:
            handle.write(json.dumps(case, ensure_ascii=False) + "\n")
    with (OUT_DIR / "inputs.jsonl").open("w", encoding="utf-8") as handle:
        for case in cases:
            public = {k: case[k] for k in ("case_id", "title", "journal", "year", "abstract", "paper_url", "screening_summary")}
            handle.write(json.dumps(public, ensure_ascii=False) + "\n")
    print(f"wrote {OUT_DIR / 'cases.jsonl'} and {OUT_DIR / 'inputs.jsonl'}")


if __name__ == "__main__":
    main()
