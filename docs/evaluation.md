# Evaluation plan v0

## Tracks

### Track A: classification

Input: a paper and the permitted evidence bundle.

Output: a judgment and confidence score.

Primary metrics:

- precision, recall, F1;
- AUROC and AUPRC for scored predictions;
- false-positive rate on matched controls;
- calibration error and Brier score;
- performance by discipline, year, venue, and problem category.

### Track B: investigation

Input: a paper plus permitted tools and evidence sources.

Output: judgment, claims, cited evidence, checks performed, and limitations.

Additional metrics:

- evidence citation precision and recall;
- claim-evidence entailment;
- correctness of problem-category attribution;
- reproducibility of reported checks;
- abstention quality;
- tool efficiency and cost.

## Label policy

A paper should not receive a positive ground-truth label solely because an AI system, social-media post, anonymous allegation, or unexplained statistical anomaly flags it. Positive labels require a documented evidence threshold defined during adjudication. Cases that do not meet the threshold should remain ambiguous or be excluded from the binary track.

## Leakage controls

Before release, inspect every input artifact for:

- retraction, correction, or expression-of-concern text;
- publisher status fields and obvious label-bearing filenames;
- post-publication commentary and investigation language;
- URLs or metadata that encode the label;
- duplicated versions across train and test;
- near-duplicate papers from the same investigation.

Keep a private audit copy of removed leakage indicators so the release process is reproducible.

## Baselines

The pilot should include:

1. a majority-class baseline;
2. TF-IDF plus logistic regression;
3. a frozen language-model classifier;
4. a retrieval-augmented classifier with no external actions;
5. a tool-using agent with a fixed tool budget.

No baseline should be described as proving that a paper is fraudulent; the benchmark measures detection of documented integrity problems under the stated evidence protocol.
