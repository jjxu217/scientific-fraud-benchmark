# MVP plan: a complete 10-task benchmark

## What this MVP measures

Track S measures **screening-signal classification**. It asks whether a model can distinguish five papers listed in a frozen Blacklight numerical-screening manifest from five selected papers absent from that manifest.

`positive_screened` means that the public manifest reports a numerical RNG screening signal. `negative_control` means that the paper was absent from the selected manifest. Neither label means confirmed fraud or author intent.

The benchmark is a smoke test for the data and evaluation pipeline. Ten tasks cannot support a claim about broad model generalization.

## Frozen data contract

The committed gold file is `data/benchmark10/cases.jsonl`. Model-visible inputs are in `data/benchmark10/inputs.jsonl`. Inputs contain only:

```json
{"case_id":"task-<opaque-token>","journal":"...","year":2026,"abstract":"..."}
```

The builder fills missing abstracts using an exact-title Europe PMC lookup and fails closed if any task remains empty. It assigns deterministic opaque IDs and shuffles the ten tasks with seed `20261217`. It does not expose title, DOI, paper URL, Blacklight URLs, screening summaries, or gold labels to the model.

`source_manifest.json` records retrieval time, source hashes, control-selection protocol, dataset version, and shuffle seed. The selected controls are frozen in `cases.jsonl`; the scorer never performs a live control search.

## Model output contract

The runner uses one model, `gpt-6-luna`, and writes `model_outputs.jsonl`. Each output contains a case ID, model and dataset version, one prediction, three probabilities, confidence, verbatim evidence quotes, a reason, and an abstention reason.

The formal run is an abstract/metadata-only baseline. It is not a tool-using investigation and its free-text reason is not treated as verified evidence.

## Rubric and verifier

`src/score_benchmark10.py` is the deterministic verifier. It rejects a run when:

- the output count or case-ID set differs from the gold set;
- a case is duplicated or unknown;
- model or dataset version fields are inconsistent;
- prediction is outside `positive_screened`, `negative_control`, `abstain`;
- probabilities are missing, non-finite, outside `[0,1]`, or do not sum to one;
- confidence is invalid;
- evidence is not a string list.

The verifier separately checks whether evidence quotes occur verbatim in the supplied abstract. Evidence grounding is reported separately from classification quality.

## Leaderboard metrics

The primary leaderboard metric is macro-F1 over `positive_screened` and `negative_control`; abstentions count as errors in this metric. The report also includes accuracy, balanced accuracy, per-class precision/recall/F1, confusion matrix, coverage, abstention rate, selective accuracy, Brier score, log loss, invalid rate, and evidence-grounding rate.

The score is reported as a screening-signal score. It must not be called fraud-detection accuracy.

## Reproduction

```bash
python src/build_benchmark10.py
python src/audit_benchmark10.py
python src/run_benchmark10.py
python src/score_benchmark10.py
```

The committed artifacts are the formal run. The old perfect score is preserved only as `leaky_model_outputs.jsonl` and `leaky_score.json` for audit history and is excluded from the leaderboard.

## Scaling gate

Do not scale to 50 or 500 tasks until a second independent audit confirms that the ten-task release has no label-bearing missingness, ordered IDs, live control selection, or public-manifest retrieval shortcut. A future retrieval-allowed track must use a separate input contract and leaderboard.
