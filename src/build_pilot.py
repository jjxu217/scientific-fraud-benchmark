"""Build the checkpoint-1 pilot manifest from the public Blacklight CSV.

The source is a screening list. This script intentionally preserves that status and
never converts a screening flag into a confirmed-fraud label.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/raw/blacklight_seeded_in_paper.csv"
OUTPUT = ROOT / "data/processed/pilot-10.jsonl"


def main() -> None:
    rows = []
    with SOURCE.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row.get("paper_link") and row.get("title"):
                rows.append(row)

    # Deterministic diversity heuristic: prefer source-data-backed cases, then
    # select one case per journal, ordered by journal/year/title.
    rows.sort(key=lambda r: (r["journal"].lower(), r["year"], r["title"].lower()))
    selected = []
    journals = set()
    for row in rows:
        if row["journal"] in journals:
            continue
        selected.append(row)
        journals.add(row["journal"])
        if len(selected) == 10:
            break

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8") as handle:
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

    print(f"selected={len(selected)} output={OUTPUT}")


if __name__ == "__main__":
    main()
