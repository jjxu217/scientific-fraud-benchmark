# MVP plan: a complete 10-paper benchmark

## Goal

Build the smallest benchmark that can answer one concrete question:

> Given ten paper records and a fixed evidence bundle, can one model distinguish five papers with a documented Blacklight screening signal from five matched unflagged controls?

This MVP measures **screening-signal classification**, not confirmed scientific-fraud detection. The positive label means that Blacklight publicly reported a numerical RNG screening signal. The control label means that the paper was not present in the selected Blacklight manifest. Neither label is a finding about author intent.

## Dataset

The MVP contains exactly ten papers:

- five positive screened cases;
- five controls selected from the same or closely matched journals and publication years;
- metadata, DOI, title, abstract when available, paper URL, and source provenance;
- a separate gold-label file used only by the scorer;
- no author-sensitive features in the model input beyond what appears in the paper metadata.

The public Blacklight manifest and Europe PMC metadata are the source layers. Full PDFs and supplementary files are not committed unless redistribution rights permit them.

## Model task

The model receives one JSON record at a time and must return:

```json
{
  "case_id": "string",
  "prediction": "positive_screened | negative_control | abstain",
  "confidence": 0.0,
  "evidence": ["string"],
  "reason": "string"
}
```

The prompt, model ID, temperature-equivalent settings, and output schema are versioned in the repository. The first MVP model is `gpt-6-luna`.

## Scoring

The primary score is macro-F1 over the two non-abstain classes. We also report accuracy, balanced accuracy, precision, recall, confusion matrix, abstention rate, and evidence-format validity. Abstentions are counted as incorrect for the primary score and reported separately.

The leaderboard has one row per model run with the model ID, prompt version, dataset version, score, and commit SHA. A score is not published as “fraud accuracy” because the MVP labels are screening labels.

## Acceptance criteria

The MVP is complete when:

1. `data/benchmark10/cases.jsonl` contains exactly ten unique cases with five positives and five controls.
2. `data/benchmark10/inputs.jsonl` contains the model-visible inputs without gold labels.
3. One runner produces one structured output per case.
4. The scorer reproduces the same metrics from the committed outputs.
5. A README explains the label semantics and limitations.
6. The model run, score report, and dataset are committed and pushed to GitHub.
7. A GitHub issue tracks the MVP and is closed only after these checks pass.

## Explicitly out of scope

The MVP does not claim to establish fraud, infer intent, reproduce every RNG match, or compare multiple models. It does not scale to 50 or 500 cases until this ten-paper version is complete and reviewed.

## Next step after MVP review

If the ten-paper benchmark is internally consistent, add a second model and expand the control-matching protocol before scaling the dataset.
