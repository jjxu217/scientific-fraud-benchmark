# Checkpoint 01 — 10 screened cases

This checkpoint contains ten paper-level cases sampled deterministically from Blacklight Science’s public `seeded_in_paper.csv` manifest. The cases are selected as one paper per journal, ordered by journal, year, and title. The purpose is to exercise provenance, ingestion, task packaging, and evidence reporting before adding matched controls.

The cases are labeled `screened_flag`, not `fraudulent`. Blacklight’s own report says the list identifies papers where reported values match common pseudorandom-number-generator outputs and that the authors do not know how the numbers entered the papers or claim intent. The pilot therefore evaluates whether an agent can investigate and explain a screening signal, not whether it can declare misconduct.

This checkpoint intentionally has no performance claim. A classifier needs negative controls and adjudicated labels. Checkpoint 02 will add matched control cases and explicit abstention/uncertainty handling.

## Source provenance

- Blacklight report: <https://blacklight.science/posts/papers-report-rng-data>
- Source CSV: <https://blacklight.science/posts/papers-report-rng-data/data/seeded_in_paper.csv>
- Independent methodological context: <https://moreisdifferent.blog/p/detecting-random-number-generator>
- Independent reporting: <https://www.science.org/content/article/ai-sniffs-out-hundreds-papers-data-cooked-random-number-generators>

## Reproduction

```bash
python src/build_pilot.py
```

The generated JSONL is a derived manifest. Paper PDFs and supplementary files are not committed by default; the URLs and retrieval metadata are retained so permitted artifacts can be fetched reproducibly.
