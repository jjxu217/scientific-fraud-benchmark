# Audit of the 10-task release and the 50-task table suite

**Decision on December 19, 2026 — hold formal release.** This is a code and data audit of [upstream e3f3cfb](https://github.com/ktwu01/scientific-fraud-benchmark/tree/e3f3cfb3a3d22a26b78e188a2ca1ce161865f79b) against [issue 2](https://github.com/ktwu01/scientific-fraud-benchmark/issues/2). The development tasks exercise two kinds of reporting checks. All original files under data/benchmark10 remain unchanged. No agent leaderboard entry was added.

## What the old run establishes

An independent reader rejoined outputs by ID, reconstructed metrics and located all 16 quoted strings. The 10 DOI, PMID and abstract triples agree with a fresh Europe PMC lookup. All inputs match the intended four-field projections. Mean abstract lengths were 1,542 and 1,506 characters. The 5/5 labels agree with the complete archived 500-paper list.

| Historical metric | Recomputed |
|---|---:|
| Accuracy | 6/10 |
| Macro F1 | 0.65 |
| Coverage | 8/10 |
| Selective accuracy | 6/8 |
| Positive recall | 2/5 |

These are arithmetic checks on stored outputs. No model was called to regenerate them.

| Finding | Impact and action |
|---|---|
| Public seed 20261217 shuffles five positives followed by five controls | Replaying positions recovers 10/10 when order is available. Serve one task per isolated conversation. The new tasks sort opaque identifiers independently of labels. |
| Different journal formatting by source | Python str.istitle alone guesses 9/10 in this sample. Use the same publisher and normalization on both sides. These are demonstrations of available shortcuts, with no evidence the model used them. |
| Original audit checks forbidden keys only on the first row | The new reader requires exact projection on every row. A last-row leak is a regression test. |
| Original builder excludes just ten flagged DOIs and falls back once | No actual collision found here, but a rerun can select a screened paper. The entire new screening manifest is excluded from controls. |
| The claimed manifest digest hashes the processed pilot | The new snapshot pins the original CSV, search responses and each selected XML separately. The 500 links are unchanged but 158 screening summaries differ. The original API pool cannot be recovered exactly. |
| No primary evidence in original Track S | The old formal label describes membership. Exact quote matching cannot establish an integrity finding. |

Read [the historical audit](../data/audit50/legacy_audit.json) and [release checks](../data/audit50/audit.json).

## What the development suite measures

One task per article. A decision concerns only the displayed cells in the assigned table. The field is_fraud retains the issue's API spelling. True here means at least one scoped display violates the stated rule. False means no violation of that rule in the selected cells. Neither label is a judgment of misconduct. Typographical mistakes, statistical methodology and legitimate subgroups require domain review. Cases were selected for testing. Their frequency cannot estimate prevalence.

| Check | Original displays with alerts | Edited exercises | Matched controls | Total |
|---|---:|---:|---:|---:|
| Ratio estimate and interval | 14 | 3 | 17 | 34 |
| Frequency and percentage | 6 | 2 | 8 | 16 |
| Total | 20 | 5 | 25 | 50 |

* The interval check detects reversed endpoints or a printed point outside the printed interval. Some valid intervals exclude a point estimate. This test deliberately describes only the display. Candidate selection excludes articles mentioning bootstrap or Bayesian methods.
* The percentage check compares counts with the stated caption N. It includes only indexed, contiguous groups summing to N, excludes explicit weighting terms, and allows an absolute 0.55 percentage point difference to tolerate whole-percent rounding. Grouping can miss a distinct local denominator. For example, Table 1 of [this article](https://doi.org/10.1371/journal.pone.0275700) prints 126 and 25.4 for a group in a 623-person table. The computed percentage is 20.225. The four age counts total 623.
* [The cell ledger](../data/audit50/findings.csv) distinguishes 24 original alerts from five inserted ones. The 5 edited tasks have their untouched originals in solution/original_table.json. Three reorder the limits and two shift a percentage by three points. Keep this ledger and all solution material away from agents.
* The publisher XML and PMC version 1 agree at all 1,461 positions after restoring edited cells and normalizing whitespace and dash glyphs. This corroborates transcription across two distributions of the same publication. It cannot independently verify the underlying experiments.
* [The frozen pool](../data/audit50/pool.json) records 385 fetched papers, 276 eligible table checks, API response digests, timestamps, SHA-256 hashes, and a seed for matching. The 20 source alerts are curated. Controls are greedily matched on modality, year, article length, table and figure counts, supplementary tag counts and audit size. An article with any eligible hit cannot serve as a control. 24/25 pairs share a year. One pair is 2025/2024. Supplementary tags can include attachments. File-level equivalence is unverified.
* File size AUCs for paper, table and scope were 0.5344, 0.4992 and 0.532 on this set. These univariate diagnostics do not rule out lexical or memorization shortcuts. A 25-control, five-alert stress subset reuses development data. It supplies no independent validation or prevalence estimate.

The additional screening dataset uses 50 disjoint PLOS One articles with 25 matched pairs, exactly matched on year. Only screen_inputs.jsonl is model-visible. Its separate screen_gold.jsonl represents Blacklight membership. It must never be merged into the table accuracy denominator.

## Reproduce from the archive

On Linux use Python 3.11 or later with libseccomp.so.2. No Python dependencies, keys or network downloads are required for the reference suite.

```sh
make audit50
# Optional, includes the original upstream pytest test
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest -q tests
```

The offline build checks the compressed extracts against source_index.json and reconstructs all 50 task directories from the frozen eligibility frame. The public snapshot contains PLOS One extracts, target tables from the independent PMC distribution, and hashes for the historical comparison. Full source XML and API dumps are excluded. The source URLs and original SHA-256 values allow a separate provenance review. With a local cache of the original gzip files under data/audit50/sources, python3 -m forensic.extract checks the original bytes and recreates the public extracts. Run make check50 after materialization to recheck stored results without rerunning the isolated reference. Leave the historical live builder alone when reproducing this audit.

Each harbor/tasks/table-* contains environment/bundle, instruction.md, task.toml, solution, and tests. Only the instructions and three bundle files belong in the agent context. The task directory itself, audit material, tests, gold, trace and solution are withheld. Row and cell coordinates use physical JATS tbody cells from one, before span expansion. The body text, figure captions and target table are extracted. Full images, raw data and supplementary attachments are outside scope.

The builder uses Decimal cross multiplication. A separate script parses displayed strings and evaluates rational arithmetic. Smoke testing runs the bundled script, repeats it in a new process and checks a changed display. Seccomp denies socket creation and the child tests the denial. This local route accepts only the bundled reference bytes and assumes trusted repository code. It does not isolate arbitrary participants. The host separately checks exact citations, file hashes, output paths, identity and trace metadata. A deterministic perturbation catches fixed outputs, but a public probe can be gamed. The wording heuristic cannot certify semantic accuracy or actual reading comprehension.

| Test across 50 tasks | Correct | Verified | Mean evidence |
|---|---:|---:|---:|
| Reference | 50 | 50 | 2 |
| Opposite | 0 | 0 | 0 |
| Correct with no checks or citations | 50 | 0 | 0 |
| Correct with nonexistent citation | 50 | 0 | 0 |
| Abstain | 0 | 0 | 0 |

[Per-case test evidence](../data/audit50/smoke.json) reflects software tests only. The three additional safeguards are exact source hashes, an explicit zero for missing replay and no mixing of abstentions with negative decisions. Accuracy, verified accuracy and mean evidence divide by all cases. FPR divides false positives by all negative cases. Calibration uses the chosen decision's confidence on decided cases only. Equal confidence values enter the risk curve together.

## Operator-run model evaluation

Docker and a versioned chat-completions endpoint are optional. This path has mock protocol tests only. Run on an isolated worker with a local Docker daemon and storage quotas. Inspect the pinned image first. The endpoint receives task text and tool results. A live run consumes paid inference. Supply BENCHMARK_API_KEY, ENDPOINT and MODEL via operator configuration. The endpoint must return the exact requested version and support JSON text responses. Each run needs a fresh directory. A failed or incomplete run is rejected.

```sh
docker pull "$(awk 'NR==1 {print $2}' forensic/Dockerfile)"
python3 -m forensic.agent --url "$ENDPOINT" --model "$MODEL" --run outputs/trial
python3 -m forensic.grade outputs/trial/submissions outputs/trial/monitor --model "$MODEL" > outputs/grade.json
```

The operator manages the monitor, model identity and logs. Never accept a participant-provided monitor directory. The evaluation container is offline, CPU only, 4 CPUs, 16 GiB RAM, 1800 seconds, 40 calls. The operator relays bounded tool responses. Separate fresh Docker runs replay checks with a 60-second timeout. Harbor's test.sh is a static binary smoke check only. Verified evidence requires the external grader. Protect gold and logs from the agent. Do not expose a Docker socket to it.

## Release blockers

This work does not pass issue 2's publication gate. Independent domain adjudication and the complete control battery covering images, source data and RNG are outstanding. The per-case blocklists currently deny all network access, with historical item discovery incomplete. No live Docker/Harbor run, three-family model comparison, standard versus blinded metadata ablation, private holdout or open-investigation tasks are claimed. No hard-set ranking should be derived from this suite.

## Source credits

PLOS One authors and titles, DOI links, CC BY 4.0 terms, transformations and timestamps appear in pool.json and per-case provenance. Article bylines are credited in extracts.json.gz. Original material is available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Edited exercises are benchmark modifications. [PMC source receipts](../data/audit50/pmc_sources.json) document the comparison copies. Blacklight's [screening CSV](https://blacklight.science/posts/papers-report-rng-data/data/seeded_in_paper.csv) and Europe PMC search responses are frozen for private audit. Review redistribution terms before sharing snapshots publicly. No participant-level supplementary datasets were downloaded.
