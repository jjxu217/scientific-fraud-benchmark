"""Build the checkpoint-1 pilot manifest from the public Blacklight CSV.

The source is a screening list. This script intentionally preserves that status and
never converts a screening flag into a confirmed-fraud label.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/raw/blacklight_seeded_in_paper.csv"
OUTPUT = ROOT / "data/processed/pilot-10.jsonl"


def main() -> None:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    if count not in {10, 50, 100, 500}:
        raise SystemExit("count must be one of: 10, 50, 100, 500")
    rows = []
    with SOURCE.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row.get("paper_link") and row.get("title"):
                rows.append(row)

    # Deterministic diversity heuristic: select one paper per journal first,
    # then fill remaining slots with additional unique papers. This maximizes
    # venue diversity without pretending that 500 journals exist in the source.
    rows.sort(key=lambda r: (r["journal"].lower(), r["year"], r["title"].lower()))
    selected = []
    journals = set()
    paper_ids = set()
    for row in rows:
        paper_id = row["paper_link"].lower()
        if row["journal"] in journals or paper_id in paper_ids:
            continue
        selected.append(row)
        journals.add(row["journal"])
        paper_ids.add(paper_id)
        if len(selected) == count:
            break

    if len(selected) < count:
        for row in rows:
            paper_id = row["paper_link"].lower()
            if paper_id in paper_ids:
                continue
            selected.append(row)
            paper_ids.add(paper_id)
            if len(selected) == count:
                break

    if len(selected) != count:
        raise RuntimeError(f"requested {count} unique journals, found {len(selected)}")

    output = ROOT / f"data/processed/screened-{count}.jsonl"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for index, row in enumerate(selected, start=1):
            record = {
                "case_id": f"rng-screened-{index:03d}",
                "paper_id": f"doi:{row['paper_link'].removeprefix('https://doi.org/')}",
                "title": row["title"],
                "journal": row["journal"],
                "year": int(row["year"]),
                "paper_link": row["paper_link"],
                "source_data_link": row["source_data_link"],
                "screening_summary": row["summary"],
                "screening_note": row["note"],
                "label": "screened_flag",
                "label_scope": "Blacklight screening claim; not a finding of fraud or intent",
                "evidence_status": "third_party_screening_unadjudicated",
                "source_manifest": "Blacklight seeded_in_paper.csv",
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"selected={len(selected)} output={output}")


if __name__ == "__main__":
    main()
