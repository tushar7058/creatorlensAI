import json
import unicodedata
from typing import Any
from uuid import UUID

from creatorlens_intelligence import Output, validate

from .. import pipeline as config
from . import Citation, Detail, Match, canonical

STOP = {
    "a",
    "an",
    "and",
    "or",
    "the",
    "for",
    "of",
    "in",
    "on",
    "to",
    "with",
    "who",
    "creators",
    "creator",
    "campaign",
    "friendly",
    "is",
    "are",
    "की",
    "का",
    "के",
    "और",
}


def tokens(value: str) -> list[str]:
    # Combining marks belong to the preceding letter in Indic scripts.
    words = "".join(
        ch if unicodedata.category(ch)[0] in "LMN" else " " for ch in canonical(value)
    ).split()
    return list(
        dict.fromkeys(w for w in words if w not in STOP and any(c.isalnum() for c in w))
    )


def fuse(*branches: list[UUID]) -> dict[UUID, float]:
    scores: dict[UUID, float] = {}
    for branch in branches:
        for position, key in enumerate(dict.fromkeys(branch), 1):
            scores[key] = scores.get(key, 0.0) + 1 / (60 + position)
    return scores


Row = dict[str, Any]


def checked(row: Row, terms: list[str] | None) -> tuple[Citation, Output] | None:
    try:
        output = validate(
            json.dumps(row["attributes"]),
            row["text_content"],
            "live" if config.settings else "fixture",
        )
    except ValueError:
        return None
    for span in output.evidence:
        if terms is not None and not set(terms).intersection(tokens(span.quote)):
            continue
        return Citation(
            provider=row.get("provider", "fixture"),
            model=row.get("extractor_model", ""),
            fallback=row.get("fallback", False),
            evidence_id=f"{row['version_id']}:{span.id}",
            content_id=row["item"],
            version_id=row["version_id"],
            excerpt=span.quote,
            observed_at=row["observed_at"],
            source_uri=row["source_uri"],
        ), output
    return None


def rank(
    rows: list[Row], scores: dict[UUID, float], terms: list[str], limit: int
) -> list[Match]:
    groups: dict[UUID, Match] = {}
    for row in sorted(rows, key=lambda r: (-scores[r["work"]], r["item"])):
        valid = checked(row, terms)
        if not valid:
            continue
        citation, _ = valid
        key = row["creator_id"]
        if key not in groups:
            groups[key] = Match(
                creator_id=key,
                display_name=row["display_name"],
                ranking_score=scores[row["work"]],
                rank=0,
                evidence=[citation],
                explanation=f"“{citation.excerpt}” [{citation.evidence_id}]",
            )
        else:
            evidence = groups[key].evidence
            if len(evidence) < 3 and all(
                e.content_id != citation.content_id for e in evidence
            ):
                evidence.append(citation)
    hits = sorted(groups.values(), key=lambda m: (-m.ranking_score, m.creator_id))[
        :limit
    ]
    for index, hit in enumerate(hits, 1):
        hit.rank = index
    return hits


def detail(rows: list[Row], request_id: UUID) -> Detail | None:
    citations = []
    topics: set[str] = set()
    languages: set[str] = set()
    formats: set[str] = set()
    for row in rows:
        valid = checked(row, None)
        if not valid:
            continue
        citation, out = valid
        citations.append(citation)
        local_id = citation.evidence_id.rsplit(":", 1)[1]
        topics.update(t.label for t in out.topics if local_id in t.evidence_ids)
        languages.update(t.code for t in out.languages if local_id in t.evidence_ids)
        formats.update(t.label for t in out.formats if local_id in t.evidence_ids)
        if len(citations) == 3:
            break
    if not citations:
        return None
    attrs = {
        "topics": sorted(topics),
        "languages": sorted(languages),
        "formats": sorted(formats),
    }
    return Detail(
        provider_mode="live" if config.settings else "fixture",
        request_id=request_id,
        creator_id=rows[0]["creator_id"],
        display_name=rows[0]["display_name"],
        evidence=citations,
        unknowns=[k for k, v in attrs.items() if not v],
        topics=attrs["topics"],
        languages=attrs["languages"],
        formats=attrs["formats"],
    )
