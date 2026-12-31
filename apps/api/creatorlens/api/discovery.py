import asyncio
import logging
from time import monotonic
from typing import Literal
from uuid import UUID, uuid4

from creatorlens_db import pipeline
from creatorlens_db.retrieval import Brief, Detail, Filters, SearchResponse
from creatorlens_db.retrieval.queries import Vector, candidates, evidence
from creatorlens_db.retrieval.ranking import detail, fuse, rank, tokens
from creatorlens_intelligence import provider, validate_vector
from creatorlens_intelligence.live import google_vector
from fastapi import APIRouter, Request

from .ingestions import DiscoveryRoute
from .sessions import Problem

router = APIRouter(prefix="/api/v1", route_class=DiscoveryRoute)
log = logging.getLogger(__name__)


async def embed(query: str) -> Vector:
    async with asyncio.timeout(1):
        vector = await provider("fixture").embed(query)
        validate_vector(*vector)
        return vector


@router.post("/discovery/search")
async def search(request: Request, body: Brief) -> SearchResponse:
    started = monotonic()
    request_id = uuid4()
    notices = ["Synthetic fixture data. Ranking scores are not probabilities."]
    terms = tokens(body.query)
    vector = None
    if terms:
        try:
            if pipeline.settings:
                async with asyncio.timeout(3):
                    vector = await google_vector(
                        pipeline.settings, body.query, True, body.allow_google_embedding
                    )
                notices.append("Google embedding: " + pipeline.embedding()[0])
            else:
                vector = await embed(body.query)
        except (ValueError, TypeError, TimeoutError, OSError):
            if request.app.state.require_vectors:
                raise Problem(503, "VECTOR_UNAVAILABLE") from None
            notices.append(
                "Lexical-only retrieval. Query embedding unavailable or not authorized."
            )
    rows = []
    scores: dict[UUID, float] = {}
    if terms:
        async with request.app.state.sessions.begin() as db:
            lexical = await candidates(db, body.filters, terms)
            semantic = (
                await candidates(db, body.filters, terms, vector) if vector else []
            )
            if vector and lexical and not semantic:
                if request.app.state.require_vectors:
                    raise Problem(503, "VECTOR_UNAVAILABLE")
                notices.append(
                    "Lexical-only retrieval. No compatible stored embeddings."
                )
                vector = None
            scores = fuse(lexical, semantic)
            rows = await evidence(db, body.filters, keys=list(scores))
    results = rank(rows, scores, terms, body.top_k)
    elapsed = round((monotonic() - started) * 1000, 2)
    mode: Literal["hybrid", "lexical"] = "hybrid" if vector else "lexical"
    log.info(
        "discovery request_id=%s mode=%s count=%d duration_ms=%s",
        request_id,
        mode,
        len(results),
        elapsed,
    )
    return SearchResponse(
        provider_mode="live" if pipeline.settings else "fixture",
        request_id=request_id,
        retrieval_mode=mode,
        results=results,
        notices=notices,
        applied_filters=body.filters,
        retrieval_ms=elapsed,
    )


@router.get("/creators/{creator_id}")
async def creator(request: Request, creator_id: UUID) -> Detail:
    async with request.app.state.sessions.begin() as db:
        rows = await evidence(db, Filters(), creator=creator_id)
    result = detail(rows, uuid4())
    if result is None:
        raise Problem(404, "CREATOR_NOT_FOUND")
    return result
