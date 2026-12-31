# Product specification

## Problem and product hypothesis
Creators publish content across fragmented sources. Brand researchers and AI systems may rely on shallow metadata or incomplete profiles. Content-grounded discovery can provide more accurate, explainable matches without requiring a generic chatbot. The POC tests this hypothesis; it does not establish market demand or claim to reproduce a company's internal system.

## Target user
A brand/campaign researcher searching for creators whose demonstrated topics, languages and content formats match a brief. A secondary user is an engineer diagnosing ingestion, quality and retrieval issues.

## Primary walkthrough
1. Load an authorized or synthetic dataset with stable creator and content IDs.
2. Queue incremental ingestion; view accepted, unchanged, invalid and failed counts.
3. Extract content-level topic, language, format and factual evidence snippets with structured LLM output.
4. Aggregate creator profiles from validated content evidence; index eligible content.
5. Search: "Hindi or English creators who teach beginner-friendly Python and AI tooling for an EdTech campaign."
6. See ranked matches, relevant evidence, coverage/unknowns, provider mode, and applied filters.
7. Inspect a match and its source provenance; revoke a demo permission and rerun the search to confirm exclusion.
8. View actual test/evaluation results.

## Functional requirements
| ID | Requirement | Acceptance |
|---|---|---|
| F01 | Ingest batch from fixture adapter; optional API adapter | Replaying input changes no duplicate row; one changed record updates only affected derived data |
| F02 | Validate and normalize | Invalid records quarantined with reason; no unverified fields invented |
| F03 | Background pipeline | Persistent state, retry limits, observable failures and replay |
| F04 | Extract structured insights | Validated output and evidence references; invalid model responses fail safely |
| F05 | Build creator profile | Aggregate only current, eligible evidence; distinguish unknown from false |
| F06 | Embed and index | Model/dimension recorded; index excludes unauthorized or outdated content |
| F07 | Hybrid retrieval | Metadata filters + lexical/vector rank fusion with deterministic tie-break |
| F08 | Consent-aware discovery | Default deny on unauthorized content; revocation affects responses and cache |
| F09 | UI | Search, evidence, ingestion state, real metrics or clear "not evaluated" state |
| F10 | Reproducibility | Seed command, tests, documented local and cloud setup |

## Required vs optional
- P0: synthetic corpus; batch ingestion; SQL/vector search; policy checks; fixture provider; live provider adapter contract; basic UI; tests.
- P1: live Gemini extraction on authorized media; image or short-video analysis; query parsing via structured output; LangGraph orchestration; deployment and benchmark.
- P2: external YouTube Data API metadata ingestion if credentials and terms permit; reranker, multi-source identity linking, incremental webhook ingestion, scheduled sync, analytics warehouse.
- Out of scope: production influencer marketplace, automated outreach, contact harvesting, audience demographic inference, scraping, generating synthetic voice/likeness, private content ingestion, model fine-tuning, paid infrastructure without approval.

## Data and safety constraints
Use fictional names and content metadata by default. Authorized original media may be used for live multimodal demo. YouTube metadata does not imply permission to download video/transcripts or send them to a model. Do not implement unauthorized downloaders. Do not infer protected traits or sensitive attributes. Consent flags for synthetic fixtures simulate policy; they are not real permissions. Store source URIs and observed dates, not unsupported claims about followers or audiences.

## Success criteria
A reviewer can reproduce the flow at least once locally; a repeated ingest is idempotent; a denied record cannot appear in retrieval or LLM context; search returns evidence for each match; evaluation is reproducible. Performance and quality targets are aspirational until measured (see TESTING_EVALUATION.md).
