from __future__ import annotations

import json
import os
from pathlib import Path
from openai import OpenAI

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/benchmark10"
MODEL = os.environ.get("BENCHMARK_MODEL", "gpt-6-luna")
SCHEMA = {
    "type": "object",
    "properties": {
        "prediction": {"type": "string", "enum": ["positive_screened", "negative_control", "abstain"]},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "evidence": {"type": "array", "items": {"type": "string"}},
        "reason": {"type": "string"},
    },
    "required": ["prediction", "confidence", "evidence", "reason"],
    "additionalProperties": False,
}


def main() -> None:
    client = OpenAI()
    cases = [json.loads(line) for line in (DATA / "inputs.jsonl").read_text(encoding="utf-8").splitlines()]
    outputs = []
    for case in cases:
        prompt = (
            "Classify this paper record for the MVP benchmark. The target is whether the record contains "
            "a public Blacklight numerical screening signal. Do not call it confirmed fraud and do not infer intent. "
            "Use positive_screened when the supplied screening summary reports that signal; use negative_control "
            "when no such signal is supplied; abstain only when the record is insufficient. Return evidence and a short reason.\n\n"
            + json.dumps(case, ensure_ascii=False)
        )
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": "You are a careful benchmark classifier."}, {"role": "user", "content": prompt}],
            response_format={"type": "json_schema", "json_schema": {"name": "benchmark_prediction", "strict": True, "schema": SCHEMA}},
            max_completion_tokens=900,
            extra_body={"reasoning": {"effort": "low"}},
        )
        prediction = json.loads(response.choices[0].message.content)
        prediction.update({"case_id": case["case_id"], "model": MODEL, "usage": response.usage.model_dump() if response.usage else {}})
        outputs.append(prediction)
        print(case["case_id"], prediction["prediction"], flush=True)
    (DATA / "model_outputs.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in outputs), encoding="utf-8")
    print(f"wrote {DATA / 'model_outputs.jsonl'}")


if __name__ == "__main__":
    main()
