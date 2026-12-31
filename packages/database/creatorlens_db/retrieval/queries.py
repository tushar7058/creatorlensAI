"""Only bind values. SQL fragments below are static application constants."""

import json
from typing import Any
from uuid import UUID

from creatorlens_intelligence import validate_vector
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .. import pipeline as config
from . import Filters

Vector = tuple[str, list[float]]
BASE = """
FROM enrichment_inputs i
JOIN content_items a ON a.id=i.item
JOIN creators c ON c.id=i.creator_id
JOIN content_versions v ON v.id=i.version_id
JOIN enrichment_work w USING (version_id,policy_key)
JOIN content_insights s ON s.work_id=w.id AND s.content_version_id=i.version_id
"""
WHERE = """
WHERE i.publish AND w.state='succeeded' AND w.pipeline=:pipeline
AND s.extractor_model=ANY(CAST(:model AS text[])) AND s.schema_version='1' AND s.attributes->>'mode'=:mode
AND (CAST(:types AS text[]) IS NULL OR a.content_type=ANY(CAST(:types AS text[])))
AND (CAST(:langs AS text[]) IS NULL OR EXISTS (
 SELECT FROM jsonb_array_elements(s.attributes->'languages') l WHERE l->>'code'=ANY(CAST(:langs AS text[]))))
AND (CAST(:topics AS text[]) IS NULL OR EXISTS (
 SELECT FROM jsonb_array_elements(s.attributes->'topics') t WHERE lower(t->>'label')=ANY(CAST(:topics AS text[]))))
"""
DOCUMENT = "to_tsvector('simple',v.title || ' ' || v.text_content)"
LEXICAL = """ CROSS JOIN (SELECT to_tsquery('simple',string_agg(quote_literal(word),' | ')) q
 FROM unnest(tsvector_to_array(to_tsvector('simple',:terms))) word) tokens """
VECTOR = """ JOIN content_embeddings e ON e.work_id=w.id AND e.content_version_id=i.version_id
AND e.embedding_model=:space AND e.input_hash=i.content_hash AND vector_dims(e.embedding)=:dim """


def bindings(filters: Filters) -> dict[str, Any]:
    return {
        "pipeline": config.pipeline(),
        "model": config.models(),
        "mode": "live" if config.settings else "fixture",
        "types": filters.content_types,
        "langs": filters.languages_any,
        "topics": filters.topics_any,
    }


async def candidates(
    db: AsyncSession, filters: Filters, terms: list[str], vector: Vector | None = None
) -> list[UUID]:
    args = bindings(filters)
    if vector is None:
        args["terms"] = " ".join(terms)
        sql = (
            BASE
            + LEXICAL
            + WHERE
            + f" AND {DOCUMENT} @@ q ORDER BY ts_rank_cd({DOCUMENT},q) DESC"
        )
    else:
        validate_vector(*vector, *config.embedding())
        args.update(
            space=config.embedding()[0],
            dim=config.embedding()[1],
            vector=json.dumps(vector[1]),
        )
        sql = (
            BASE + VECTOR + WHERE + " ORDER BY e.embedding <=> CAST(:vector AS vector)"
        )
    return list(
        await db.scalars(text("SELECT w.id " + sql + ",i.item LIMIT 100"), args)
    )


async def evidence(
    db: AsyncSession,
    filters: Filters,
    *,
    keys: list[UUID] | None = None,
    creator: UUID | None = None,
) -> list[dict[str, Any]]:
    # A separate READ COMMITTED statement rechecks work identity and all grants.
    if creator is None and not keys:
        return []
    restriction = (
        " AND i.creator_id=:creator"
        if creator
        else " AND w.id=ANY(CAST(:keys AS uuid[]))"
    )
    sql = (
        """SELECT w.id AS work,i.item,i.version_id,i.source_uri,i.creator_id,c.display_name,
    v.text_content,v.observed_at,s.attributes,s.provider,s.extractor_model,s.fallback """
        + BASE
        + WHERE
        + restriction
        + " ORDER BY i.item LIMIT 200"
    )
    rows = await db.execute(
        text(sql), {**bindings(filters), "keys": keys, "creator": creator}
    )
    return [dict(r) for r in rows.mappings()]
