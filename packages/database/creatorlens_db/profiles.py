"""Build from current rows under the creator lock. Never trust a caller's snapshot."""

import json
from typing import Any
from uuid import UUID

from creatorlens_intelligence import MODEL, SPACE, Output
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from . import pipeline as config

PIPELINE = f"fixture/1/{MODEL}/{SPACE}"
ELIGIBLE = """SELECT w.id,i.version_id,i.source_uri,s.attributes,s.provider,s.extractor_model,s.fallback FROM enrichment_inputs i
JOIN enrichment_work w USING(version_id,policy_key)
JOIN content_insights s ON s.work_id=w.id
JOIN content_embeddings e ON e.work_id=w.id
WHERE i.creator_id=:creator AND i.publish AND w.state='succeeded'
AND w.pipeline=:pipeline AND e.embedding_model=:space AND e.input_hash=i.content_hash
AND s.extractor_model=ANY(CAST(:model AS text[])) AND s.schema_version='1' ORDER BY i.item"""


def params(creator: UUID) -> dict[str, Any]:
    return {
        "creator": creator,
        "pipeline": config.pipeline(),
        "model": config.models(),
        "space": config.embedding()[0],
    }


async def current_profile(db: AsyncSession, creator: UUID) -> dict[str, Any] | None:
    value = await db.scalar(
        text(f"""WITH eligible AS ({ELIGIBLE}),
    latest AS (SELECT * FROM creator_profiles WHERE creator_id=:creator ORDER BY revision DESC LIMIT 1)
    SELECT summary FROM latest WHERE evidence_refs=ARRAY(SELECT id FROM eligible)"""),
        params(creator),
    )
    return dict(value) if value else None


async def refresh(db: AsyncSession, creator: UUID) -> None:
    args = params(creator)
    await db.execute(text("SELECT id FROM creators WHERE id=:creator FOR UPDATE"), args)
    rows = (await db.execute(text(ELIGIBLE), args)).all()
    if not rows or await current_profile(db, creator):
        return
    labels: dict[str, set[str]] = {
        "topics": set(),
        "languages": set(),
        "formats": set(),
    }
    citations = []
    for row in rows:
        output = Output.model_validate(row.attributes)
        labels["topics"].update(t.label for t in output.topics)
        labels["languages"].update(t.code for t in output.languages)
        labels["formats"].update(t.label for t in output.formats)
        citations.append(
            {
                "version_id": str(row.version_id),
                "source_uri": row.source_uri,
                "claims": row.attributes,
                "provider": row.provider,
                "model": row.extractor_model,
                "fallback": row.fallback,
            }
        )
    summary = {
        "mode": "live" if config.settings else "fixture",
        "citations": citations,
        "unknowns": [k for k, v in labels.items() if not v],
        **{k: sorted(v) for k, v in labels.items()},
    }
    await db.execute(
        text("""INSERT INTO creator_profiles(creator_id,summary,evidence_refs)
    VALUES(:creator,CAST(:summary AS jsonb),CAST(:refs AS uuid[]))"""),
        {**args, "summary": json.dumps(summary), "refs": [r.id for r in rows]},
    )
