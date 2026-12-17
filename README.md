# Scientific Fraud Detection Benchmark

A benchmark for evaluating AI systems and tool-using agents on the detection of documented research-integrity problems in scientific papers.

## Status

**Early scaffold — dataset curation has not started.** This repository currently defines the proposed benchmark and curation protocol. It does not yet contain paper PDFs, author-identifying data, or ground-truth labels.

## Motivation

The motivating examples are public reports about a collection of roughly 500 papers alleged to contain fabricated numerical data, plus a separate reported incident involving allegedly computer-generated or fabricated numbers in a Nature paper. These reports are **discovery leads only**. They are not, by themselves, sufficient evidence for labeling a paper fraudulent.

The benchmark should evaluate whether an AI system can identify documented integrity problems while minimizing false accusations against legitimate researchers.

## Proposed task

Given a paper and an explicitly defined evidence bundle, a system should return:

1. a binary or three-way judgment (`documented_problem`, `no_documented_problem`, or `insufficient_evidence`);
2. the suspected integrity-problem category;
3. a concise evidence-based explanation;
4. citations to the supplied evidence;
5. an audit trail of checks, tools, and experiments performed.

A simpler binary track can be derived for papers with sufficiently strong adjudicated labels.

## Planned dataset

The initial target is approximately 4,000 papers:

- about 500 positive examples with strong, citable documentation of an integrity problem;
- about 3,500 carefully matched negative controls;
- optional ambiguous or unresolved cases reserved for an abstention track.

Controls should be matched by field, venue, publication year, article type, and paper length where possible. The benchmark must prevent label leakage from retraction notices, correction pages, filenames, metadata, and post-publication keywords.

## Repository layout

```text
data/
  raw/          source manifests and immutable downloads (not committed by default)
  processed/    normalized metadata and extracted text (generated artifacts)
  splits/       versioned train/dev/test manifests
configs/        benchmark and evaluation configuration
docs/           curation, labeling, and evaluation specifications
src/            reusable data and evaluation code
notebooks/      exploratory analysis only
tests/          unit and data-integrity tests
```

## Principles

- Prefer publisher, institutional, retraction, correction, or forensic primary sources.
- Separate allegations, expressions of concern, corrections, retractions, and confirmed findings.
- Do not infer misconduct from nationality, affiliation, geography, language, or demographic proxies.
- Preserve a provenance record for every label and every evidence item.
- Keep author identities out of model inputs unless a track explicitly requires metadata.
- Report precision, recall, AUROC/AUPRC where appropriate, calibration, abstention quality, and false-positive rates—not only accuracy.
- Evaluate the quality and entailment of explanations separately from the classification score.

## Reproducibility

All dataset versions should be represented by manifests with stable identifiers, source URLs, retrieval dates, licensing notes, hashes, split assignments, and label-adjudication status. Sensitive or copyrighted full text should not be committed to this repository.

## Next steps

1. Verify and document the alleged 500-paper source collection.
2. Define an evidence taxonomy and adjudication rubric.
3. Build a pilot set before scaling to thousands of papers.
4. Establish leakage-resistant train/dev/test splits.
5. Implement baseline text-only and tool-using-agent evaluators.

## License

To be decided after the source and redistribution constraints of the collected materials are reviewed.
