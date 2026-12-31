# Demo corpus and ingestion fixtures

## Data plan
Start with 12 fictional creators and 60 content records (5 each). Expand to 50/500 only after end-to-end correctness. Use invented creator names, handles, descriptions and synthetic articles/transcripts. Include at least four topic clusters (AI/dev, fitness education without health claims, travel, design), multiple languages, and overlapping topics for difficult retrieval. Use example.invalid URIs, clearly labeled fictional. No real creator contact details.

## Fixture format
```json
{
  "schema_version":"1",
  "dataset_id":"demo",
  "data_class":"synthetic",
  "creators":[{"external_creator_id":"creator_001","platform":"fixture","display_name":"Fictional Creator A","handle":"demo_a"}],
  "content":[{"external_creator_id":"creator_001","external_content_id":"content_001","content_type":"article","title":"Python for beginners","text":"Python for beginners: variables and loops.","source_uri":"https://example.invalid/demo/001","published_at":"2026-12-01T00:00:00Z","license":"synthetic_demo"}],
  "policies":[{"external_creator_id":"creator_001","purpose":"discovery","allowed":true,"basis":"synthetic_demo"}]
}
```
Create explicit simulated grants for all necessary purposes, plus intentionally denied records. Preserve each record's origin. Never infer real permission from this format.

## Incremental behavior
- Stable normalized identifiers; canonical hash excludes ingestion timestamps and includes meaningful source fields.
- Reorder and replay identical batch: no duplicate or new derived versions.
- Modify one record: new version, stale derived artifacts excluded, re-enrich only changed version.
- Remove record: do not infer deletion from absence in an incremental batch; use explicit tombstone operation (optional).
- Invalid timestamp, unknown creator, blank content, oversized content, duplicate conflicting input: quarantine and report reason.
- Simulate transient provider failure and invalid extraction.

## Evaluation labels
Write 20 campaign queries with relevant creator IDs and a graded relevance label (0, 1, 2). Include no-match queries and denied creators. Keep final evaluation queries separate from prompt tuning. Label evidence relevance, not only topic keyword presence. Keep fixture creator metadata, content, policy and relevance files versioned with corpus hash.

## Optional real samples
Use your own recorded clip and transcript or explicitly authorized media; store authorization basis and source. Add no secrets or third-party content to public Git. For YouTube API metadata, check current terms, scopes, storage requirements and credentials before implementation; no scraping or unauthorized video/transcript downloads.
