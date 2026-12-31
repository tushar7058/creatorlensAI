# Fixture evaluation

Synthetic mechanics only. Live quality and costs unknown.

|mode|precision5|recall5|mrr|ndcg10|no_match|false_positives|verified_citations|
|---|---|---|---|---|---|---|---|
|lexical|0.15000000000000002|0.75|0.6|0.75|4|1|48|
|vector|0.15000000000000002|0.75|0.6|0.75|4|1|48|
|hybrid|0.15000000000000002|0.75|0.6|0.75|4|1|48|

```json
{
  "completed_at": "2026-12-31T08:54:18.370040Z",
  "mode": "fixture",
  "corpus_hash": "649257e01de03aa1b5d1cbffa04107f191eec1c53989360b8021e5c1bfea360e",
  "labels_hash": "359a9f9bb54511ba09c471a660694845520a2628e6a5c6da9ee63aa206f7082b",
  "snapshot": "126f24af154f57e63dc278e8f34b474ca3c47bd4f2be07d1706a5450f3ddbf66",
  "commit": "aa1e81bbfed7bee25529951cbac4f5dce41284fe",
  "dirty": true,
  "pipeline": "fixture/1/fixture-prefix-v1/fixture-hash-v1",
  "environment": "macOS-26.5.2-arm64-arm-64bit",
  "request_limit": 500,
  "articles": 60,
  "briefs": 20,
  "lexical": {
    "precision5": 0.15000000000000002,
    "recall5": 0.75,
    "mrr": 0.6,
    "ndcg10": 0.75,
    "no_match": 4,
    "false_positives": 1,
    "verified_citations": 48
  },
  "vector": {
    "precision5": 0.15000000000000002,
    "recall5": 0.75,
    "mrr": 0.6,
    "ndcg10": 0.75,
    "no_match": 4,
    "false_positives": 1,
    "verified_citations": 48
  },
  "hybrid": {
    "precision5": 0.15000000000000002,
    "recall5": 0.75,
    "mrr": 0.6,
    "ndcg10": 0.75,
    "no_match": 4,
    "false_positives": 1,
    "verified_citations": 48
  },
  "timings": [
    {
      "concurrency": 1,
      "samples": 20,
      "http_p50_ms": 14.302457973826677,
      "http_p95_ms": 57.084834028501064,
      "retrieval_p50_ms": 13.345,
      "retrieval_p95_ms": 56.15,
      "requests_per_second": 38.761655575453965
    },
    {
      "concurrency": 5,
      "samples": 20,
      "http_p50_ms": 60.26297900825739,
      "http_p95_ms": 144.7840419714339,
      "retrieval_p50_ms": 58.095,
      "retrieval_p95_ms": 141.17,
      "requests_per_second": 70.90025890373805
    },
    {
      "concurrency": 10,
      "samples": 20,
      "http_p50_ms": 158.39031248469837,
      "http_p95_ms": 309.8461249610409,
      "retrieval_p50_ms": 155.905,
      "retrieval_p95_ms": 305.75,
      "requests_per_second": 51.54904347553559
    }
  ],
  "leakage": 0,
  "fallback": 0,
  "errors": 0,
  "command": "python -m creatorlens.benchmark --port 8014"
}
```
