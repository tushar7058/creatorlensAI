# Spec Delta

## Purpose
Make retrieval results independently reproducible and distinguish synthetic fixture measurements from live model quality.

## ADDED Requirements

### Requirement: Comparable retrieval runs
The runner SHALL evaluate lexical-only, vector-only and hybrid ranking against the same frozen corpus, policies, filters and 20 graded briefs.

#### Scenario: No relevant eligible creators
- **WHEN** filtering leaves no relevant eligible creator
- **THEN** report false positives separately and exclude that query from recall and normalized gain denominators.

#### Scenario: Invalid run
- **WHEN** the corpus changes mid-run, a requested branch silently falls back, or unauthorized evidence is returned
- **THEN** fail the release check and retain sanitized diagnostics without publishing a successful comparison.

### Requirement: Verified reporting
The authenticated evaluation view SHALL display measured results, provenance, sample sizes, provider mode and limitations only from a validated completed report.

#### Scenario: No report
- **WHEN** GET /api/v1/admin/evaluations/latest indicates no completed report
- **THEN** display “Not evaluated” without placeholder numbers and distinguish unavailable, unauthorized and malformed responses.

#### Scenario: Reproducible report
- **WHEN** a completed report is available
- **THEN** show its timestamp, corpus identity, model and configuration, ranking metrics, evidence checks and measured latency with units, labelling unavailable measurements explicitly.
