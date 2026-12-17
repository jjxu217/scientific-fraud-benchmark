# Data schema v0

The benchmark should maintain separate records for the paper, the adjudicated label, and the evidence used to justify that label.

## Paper record

Required fields:

- `paper_id`: stable internal identifier, never derived solely from an author name.
- `doi`: normalized DOI when available.
- `title`
- `venue`
- `publication_year`
- `article_type`
- `discipline`
- `source_urls`: publisher and index URLs.
- `content_hashes`: hashes for each locally stored artifact.
- `license_status`
- `retrieved_at`

## Label record

- `label_status`: `documented_problem`, `no_documented_problem`, `insufficient_evidence`, or `pending`
- `problem_categories`: controlled vocabulary, e.g. `fabricated_data`, `image_manipulation`, `plagiarism`, `duplicate_publication`, `statistical_irregularity`, `paper_mill`, `authorship_or_peer_review`, `other`
- `label_strength`: `confirmed`, `publisher_action`, `institutional_finding`, `forensic_report`, `credible_allegation`, or `uncertain`
- `adjudication_notes`
- `adjudicators`
- `label_version`

## Evidence record

- `evidence_id`
- `paper_id`
- `evidence_type`: `retraction_notice`, `correction`, `expression_of_concern`, `institutional_report`, `forensic_analysis`, `raw_data_check`, `image_check`, `statistical_reanalysis`, `other`
- `url`
- `publisher_or_authority`
- `retrieved_at`
- `quote_or_excerpt`
- `supports_claims`
- `access_notes`

## Agent output schema

```json
{
  "paper_id": "string",
  "judgment": "documented_problem | no_documented_problem | insufficient_evidence",
  "problem_categories": ["string"],
  "confidence": 0.0,
  "claims": [
    {
      "claim": "string",
      "evidence_ids": ["string"]
    }
  ],
  "checks_performed": ["string"],
  "limitations": ["string"]
}
```
