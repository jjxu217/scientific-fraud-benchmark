import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data/processed/pilot-10.jsonl"


def test_pilot_has_ten_unique_cases_and_screening_labels():
    records = [json.loads(line) for line in PILOT.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 10
    assert len({record["case_id"] for record in records}) == 10
    assert all(record["label"] == "screened_flag" for record in records)
    assert all(record["evidence_status"] == "third_party_screening_unadjudicated" for record in records)
