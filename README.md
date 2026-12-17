# Scientific fraud benchmark

## Current status

The leakage-fixed 10-task MVP is complete and reproducible. It contains five `positive_screened` papers and five `negative_control` papers, a frozen gold file, model-visible inputs, one formal `gpt-6-luna` run, a deterministic verifier, and a leaderboard score.

The benchmark measures **screening-signal classification**. It does not measure confirmed scientific fraud, author intent, or general fraud-detection ability.

## Formal leaderboard

| Model | Track | n | Macro-F1 | Accuracy | Balanced accuracy | Coverage | Evidence grounding |
|---|---|---:|---:|---:|---:|---:|---:|
| `gpt-6-luna` | S-screening-signal | 10 | 0.65 | 0.60 | 0.60 | 0.80 | 1.00 |

The model abstained on two tasks. Among covered tasks, selective accuracy was 0.75. The old perfect score was produced by leaky inputs and is preserved only as `leaky_score.json` for audit history. It is not on the leaderboard.

## Label semantics

`positive_screened` means the selected public Blacklight manifest reports a numerical RNG screening signal. `negative_control` means the paper was absent from that manifest. A control is not a claim that the paper is clean. A positive is not a confirmed fraud finding.

## Leakage controls

Model-visible inputs use opaque deterministic task IDs and a fixed shuffled order. Every task has a non-empty abstract. Inputs omit title, DOI, paper URL, Blacklight URLs, screening summaries, and gold labels. The frozen controls and provenance are recorded in `data/benchmark10/source_manifest.json`.

## Reproduce

```bash
python src/build_benchmark10.py
python src/audit_benchmark10.py
python src/run_benchmark10.py
python src/score_benchmark10.py
```

The formal artifacts are in `data/benchmark10/`:

- `cases.jsonl`: gold labels and provenance;
- `inputs.jsonl`: model-visible inputs;
- `model_outputs.jsonl`: the formal model output;
- `score.json`: verifier output and leaderboard metrics;
- `source_manifest.json`: dataset version, source hashes, retrieval time, and shuffle seed.

The old leaky artifacts are named `leaky_model_outputs.jsonl` and `leaky_score.json`. They are historical audit artifacts and must not be used for leaderboard claims.

## Scope boundary

This release is a 10-task smoke test. Do not scale to 50 or 500 tasks until an independent review confirms the leakage audit, abstract parity, frozen control protocol, and source provenance. A future retrieval-allowed investigation track should use a separate input contract and leaderboard.
