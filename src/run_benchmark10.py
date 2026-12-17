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
        "probabilities": {
            "type": "object",
            "properties": {
                "positive_screened": {"type": "number", "minimum": 0, "maximum": 1},
                "negative_control": {"type": "number", "minimum": 0, "maximum": 1},
                "abstain": {"type": "number", "minimum": 0, "maximum": 1},
            },
            "required": ["positive_screened", "negative_control", "abstain"],
            "additionalProperties": False,
        },
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "evidence": {"type": "array", "items": {"type": "string"}},
        "reason": {"type": "string"},
        "abstention_reason": {"type": "string"},
    },
    "required": ["prediction", "probabilities", "confidence", "evidence", "reason", "abstention_reason"],
    "additionalProperties": False,
}


def main() -> None:
    client = OpenAI()
    cases = [json.loads(line) for line in (DATA / "inputs.jsonl").read_text(encoding="utf-8").splitlines()]
    outputs = []
    for case in cases:
        prompt = (
            "Classify this paper record for Track S, a screening-signal classification benchmark. "
            "Use only the supplied journal, year, and abstract. The public screening result and paper identity "
            "are withheld. Do not search for the paper or infer fraud, misconduct, or author intent. "
            "Choose positive_screened, negative_control, or abstain. Set probabilities that sum to 1. "
            "Evidence must be copied verbatim from the supplied abstract; use an empty list if no useful quote exists. "
            "Use abstention_reason only when abstaining.\n\n"
            + json.dumps(case, ensure_ascii=False)
        )
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": "You are a careful benchmark classifier. Output JSON only."}, {"role": "user", "content": prompt}],
            response_format={"type": "json_schema", "json_schema": {"name": "benchmark_prediction", "strict": True, "schema": SCHEMA}},
            max_completion_tokens=900,
            extra_body={"reasoning": {"effort": "low"}},
        )
        prediction = json.loads(response.choices[0].message.content)
        prediction.update({"case_id": case["case_id"], "model": MODEL, "dataset_version": "benchmark10-track-s-v1", "usage": response.usage.model_dump() if response.usage else {}})
        outputs.append(prediction)
        print(case["case_id"], prediction["prediction"], flush=True)
    (DATA / "model_outputs.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in outputs), encoding="utf-8")
    print(f"wrote {DATA / 'model_outputs.jsonl'}")


if __name__ == "__main__":
    main()
