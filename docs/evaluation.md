# Track S evaluation plan

## Task semantics

Track S is a fixed-bundle classification task. The gold distinction is `positive_screened` versus `negative_control`. A positive means that the selected Blacklight manifest reports a numerical screening signal. A control means that the paper is absent from that manifest. These labels are not confirmed-fraud findings.

The formal MVP input contains an opaque task ID, journal, year, and abstract. Title, DOI, URL, screening summary, and gold fields are withheld. The run is therefore an abstract/metadata-only baseline, not an investigation track.

## Leakage audit

`src/audit_benchmark10.py` must pass before a model run. It checks the exact ten-case set, five-five label balance, opaque IDs, shuffled order, non-empty abstracts for both classes, and absence of label-bearing keys or manifest retrieval fields.

The builder freezes controls and provenance in `cases.jsonl` and `source_manifest.json`. No scorer or evaluation step performs a live Europe PMC control search.

## Output and verification

A valid output has one row per known case and uses one of three predictions: `positive_screened`, `negative_control`, or `abstain`. It includes normalized probabilities for all three values, confidence in `[0,1]`, evidence strings, a reason, model ID, and dataset version.

The verifier rejects unknown, duplicate, missing, or extra case IDs. It rejects invalid probabilities, confidence values, prediction enums, evidence types, model metadata, and dataset versions. It reports evidence quote grounding separately by checking exact occurrence in the supplied abstract.

## Leaderboard rubric

The primary metric is macro-F1 over the two non-abstain labels. Abstentions count as errors for this metric. The leaderboard also reports accuracy, balanced accuracy, per-class precision/recall/F1, confusion matrix, coverage, abstention rate, selective accuracy, Brier score, log loss, invalid rate, and evidence-grounding rate.

The leaderboard names the task `screening-signal classification`. It does not use the phrase fraud-detection accuracy. Explanation quality is not inferred from a free-text reason.

## Reproduction command

```bash
python src/build_benchmark10.py
python src/audit_benchmark10.py
python src/run_benchmark10.py
python src/score_benchmark10.py
```

The ten-task release is a smoke test. Expansion to 50 or 500 tasks requires another leakage audit and a review of abstract availability, frozen control selection, source hashes, and retrieval permissions.
