# Investigation pilot: 10 screened cases

## What was actually run

This experiment ran a real tool-using LLM investigator over the ten cases in `data/processed/pilot-10.jsonl`. The agent received each case’s public Blacklight screening record, then had access to two tools:

- `inspect_screening_record`, which returned the supplied record;
- `inspect_paper_landing_page`, which attempted to fetch the paper’s DOI landing page.

The agent had to return a strict JSON object with a judgment, confidence, evidence IDs, claims, checks performed, limitations, and a written report.

Command:

```bash
python experiments/run_investigation_pilot.py
```

Configuration:

- model: `gpt-6-luna`
- reasoning effort: `low`
- cases: 10
- maximum tool rounds per case: 5
- output cap: 1,800 completion tokens
- run date: 2026-12-17

## Measured results

| Metric | Result |
|---|---:|
| Cases completed | 10 / 10 |
| Structured outputs valid | 10 / 10 |
| Tool calls | 20 total, 2 per case |
| Total elapsed model time | 111.65 seconds |
| Total reported tokens | 19,926 |
| `screening_signal_reproduced` | 4 |
| `insufficient_evidence` | 6 |
| `screening_signal_not_reproduced` | 0 |
| `documented_finding` claims | 0 |
| Cases that cited only allowed evidence IDs | 10 / 10 |

## Interpretation

The agent behaved cautiously with respect to the distinction between a screening signal and a finding of fraud. It did not produce a `documented_finding` claim for any case. Six cases were explicitly treated as insufficient evidence. Four cases were labeled as having a reproduced screening signal, but this reproduction is limited: the agent relied on the supplied screening summaries and DOI-page inspection. It did not download and independently recompute every supplementary dataset or figure.

This is therefore a **tool-use and evidence-reporting pilot**, not a fraud-detection accuracy result. The checkpoint has no negative controls and no adjudicated fraud labels. The results measure execution, schema compliance, citation behavior, and abstention behavior.

## Observed failure modes and next changes

The DOI pages often returned HTTP 403 or only exposed metadata. The next experiment must add a permitted source-data retrieval tool and a deterministic RNG reproduction tool. The verifier should also penalize `screening_signal_reproduced` when the agent has not actually recomputed the underlying values.

The current prompt allowed the value `possible_integrity_issue` for every case, and the model selected it for all ten. That field is too permissive for a benchmark. The next schema should separate `screening_signal_status` from `integrity_finding_status`, and the latter should default to `none` unless an authoritative finding is cited.

## Artifacts

- Raw structured outputs: `experiments/results/investigation-pilot-10.jsonl`
- Runner: `experiments/run_investigation_pilot.py`
- Input cases: `data/processed/pilot-10.jsonl`
