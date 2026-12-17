"""Run a real tool-using investigator pilot over the 10-case checkpoint."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from urllib.request import Request, urlopen

from openai import OpenAI

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data/processed/pilot-10.jsonl"
OUTPUT = ROOT / "experiments/results/investigation-pilot-10.jsonl"
MODEL = os.environ.get("BENCHMARK_MODEL", "gpt-6-luna")

SCHEMA = {
    "type": "object",
    "properties": {
        "judgment": {"type": "string", "enum": ["screening_signal_reproduced", "screening_signal_not_reproduced", "insufficient_evidence"]},
        "fraud_claim": {"type": "string", "enum": ["none", "possible_integrity_issue", "documented_finding"]},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "evidence_ids": {"type": "array", "items": {"type": "string"}},
        "claims": {"type": "array", "items": {"type": "string"}},
        "checks_performed": {"type": "array", "items": {"type": "string"}},
        "limitations": {"type": "array", "items": {"type": "string"}},
        "report": {"type": "string"},
    },
    "required": ["judgment", "fraud_claim", "confidence", "evidence_ids", "claims", "checks_performed", "limitations", "report"],
    "additionalProperties": False,
}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "inspect_paper_landing_page",
            "description": "Fetch the public DOI landing page and return a short text excerpt and HTTP status.",
            "parameters": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"], "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "inspect_screening_record",
            "description": "Return the supplied Blacklight screening record for this case. This is not an independent finding.",
            "parameters": {"type": "object", "properties": {"case_id": {"type": "string"}}, "required": ["case_id"], "additionalProperties": False},
        },
    },
]


def landing_page(url: str) -> dict:
    try:
        req = Request(url, headers={"User-Agent": "scientific-fraud-benchmark/0.1"})
        with urlopen(req, timeout=20) as response:
            raw = response.read(12000).decode("utf-8", errors="replace")
        text = " ".join(raw.replace("<", " <").split())
        return {"url": url, "status": response.status, "excerpt": text[:2000]}
    except Exception as exc:
        return {"url": url, "error": str(exc)[:300]}


def run_case(client: OpenAI, record: dict) -> dict:
    evidence = {
        "E1": "Blacklight screening manifest record (third-party screening claim, not an adjudicated finding).",
        "E2": "The paper DOI landing page, if successfully inspected by the tool.",
    }
    system = (
        "You are a scientific-integrity investigation agent. You must distinguish a numerical screening signal "
        "from a confirmed fraud finding. Use the tools before deciding. Never infer intent from author, country, "
        "journal, or social-media attention. If the supplied evidence is insufficient, say so. Cite only E1 and E2."
    )
    user = "CASE RECORD:\n" + json.dumps(record, ensure_ascii=False) + "\nEVIDENCE KEY:\n" + json.dumps(evidence)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    tool_calls = 0
    started = time.time()
    for _ in range(5):
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            response_format={"type": "json_schema", "json_schema": {"name": "investigation", "strict": True, "schema": SCHEMA}},
            max_completion_tokens=1800,
            extra_body={"reasoning": {"effort": "low"}},
        )
        message = response.choices[0].message
        if not message.tool_calls:
            result = json.loads(message.content)
            result.update({"case_id": record["case_id"], "paper_id": record["paper_id"], "model": MODEL, "tool_calls": tool_calls, "elapsed_sec": round(time.time() - started, 2), "usage": response.usage.model_dump() if response.usage else {}})
            return result
        messages.append(message)
        for call in message.tool_calls:
            tool_calls += 1
            args = json.loads(call.function.arguments)
            if call.function.name == "inspect_screening_record":
                payload = {"case_id": record["case_id"], "record": record, "source": "supplied Blacklight manifest"}
            elif call.function.name == "inspect_paper_landing_page":
                payload = landing_page(args["url"])
            else:
                payload = {"error": "unknown tool"}
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(payload, ensure_ascii=False)})
    raise RuntimeError("agent exceeded five tool rounds")


def main() -> None:
    client = OpenAI()
    records = [json.loads(line) for line in INPUT.read_text(encoding="utf-8").splitlines()]
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8") as handle:
        for index, record in enumerate(records, start=1):
            print(f"running {index}/{len(records)} {record['case_id']}", flush=True)
            result = run_case(client, record)
            handle.write(json.dumps(result, ensure_ascii=False) + "\n")
            handle.flush()
    print(f"wrote {OUTPUT}")


if __name__ == "__main__":
    main()
