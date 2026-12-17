# Benchmark 10 diagnostic figure

## Figure-level claim

The formal `gpt-6-luna` run is conservative and asymmetric: it identifies controls more reliably than screened-positive cases. Its evidence quotes are grounded in the supplied abstracts, but grounded explanations do not imply correct screening-signal classification.

## Panel roles

- **A — Probability allocation:** Shows task-level uncertainty without exposing paper identity. The thin border encodes the gold class. The two `A` markers are abstentions.
- **B — Error anatomy:** Shows that both abstentions are positive-screened cases. Positive recall is therefore reduced by both one negative prediction and two abstentions.
- **C — Class asymmetry:** Makes the 0.40 positive recall versus 0.80 negative-control recall visible. The macro-F1 of 0.65 hides this directional difference.
- **D — Grounded ≠ correct:** Places the 1.00 evidence-grounding rate beside 0.60 accuracy. The figure separates evidence localization from label correctness instead of treating a well-quoted reason as a correct decision.

## Data and QA

The figure uses only `cases.jsonl`, `inputs.jsonl`, `model_outputs.jsonl`, and `score.json`. Source data are exported as `benchmark10_figure_source.csv`. The plotting script has a render-time 1.5-point panel-alignment gate and writes `benchmark10_panel_alignment.json`.

The nature-figure panel alignment audit passed with four comparisons. The PDF text audit passed with a 7-point minimum glyph size and no spacing issues. SVG and PDF outputs retain editable text.
