"""Offline fixture scoring and bounded loopback HTTP measurements."""

import asyncio
import json
import platform
import subprocess
from datetime import UTC, datetime
from hashlib import sha256
from http.client import HTTPConnection
from statistics import mean, median
from time import perf_counter
from typing import Any

from creatorlens_core.config import Settings
from creatorlens_db.profiles import PIPELINE
from creatorlens_db.retrieval import SearchResponse
from creatorlens_db.retrieval.queries import candidates, evidence
from creatorlens_db.retrieval.ranking import fuse, rank, tokens
from creatorlens_intelligence import Fixture
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from .evaluation import (
    BRIEFS,
    LATEST,
    ROOT,
    Case,
    Comparison,
    Report,
    Score,
    Timing,
    atomic,
    labels,
    score,
    verify,
)


async def snapshot(db: AsyncSession) -> tuple[str, list[dict[str, Any]]]:
    rows = [
        dict(r)
        for r in (
            await db.execute(
                text("""SELECT i.item,i.version_id,i.policy_key,i.publish,i.content_hash,i.creator_id,
    cs.external_creator_id AS name,v.text_content,i.source_uri,w.state,w.id AS work,s.attributes,e.embedding_model,e.input_hash
    FROM enrichment_inputs i JOIN content_items a ON a.id=i.item JOIN creator_sources cs ON cs.id=a.source_id
    JOIN content_versions v ON v.id=i.version_id
    LEFT JOIN enrichment_work w ON w.version_id=i.version_id AND w.policy_key=i.policy_key AND w.pipeline=:pipeline
    LEFT JOIN content_insights s ON s.work_id=w.id LEFT JOIN content_embeddings e ON e.work_id=w.id
    ORDER BY i.item"""),
                {"pipeline": PIPELINE},
            )
        ).mappings()
    ]
    if len(rows) != 60 or any(r["state"] not in ("succeeded", "skipped") for r in rows):
        raise ValueError("Complete demo enrichment first")
    return sha256(
        json.dumps(rows, sort_keys=True, default=str).encode()
    ).hexdigest(), rows


async def compare(
    db: AsyncSession, rows: list[dict[str, Any]], cases: list[Case], mode: str
) -> Comparison:
    scores: list[Score] = []
    citations = 0
    mapping = {r["creator_id"]: r["name"] for r in rows}
    for case in cases:
        if set(case.grades) - set(mapping.values()):
            raise ValueError("Unknown fixture ID")
        eligible = {
            r["version_id"]: r
            for r in rows
            if r["publish"]
            and (
                not case.filters.languages_any
                or any(
                    l["code"] in case.filters.languages_any
                    for l in r["attributes"]["languages"]
                )
            )
        }
        allowed = {r["name"] for r in eligible.values()}
        terms = tokens(case.query)
        branches = []
        if mode != "vector":
            branches.append(await candidates(db, case.filters, terms))
        if mode != "lexical":
            branches.append(
                await candidates(
                    db, case.filters, terms, await Fixture().embed(case.query)
                )
            )
            verify("", "", bool(branches[-1]) or not eligible, True)
        fused = fuse(*branches)
        hits = rank(
            await evidence(db, case.filters, keys=list(fused)), fused, terms, 10
        )
        for h in hits:
            for c in h.evidence:
                src = eligible.get(c.version_id)
                verify(
                    "",
                    "",
                    True,
                    bool(
                        src
                        and src["creator_id"] == h.creator_id
                        and src["item"] == c.content_id
                        and src["source_uri"] == c.source_uri
                        and c.excerpt in src["text_content"]
                    ),
                )
                citations += 1
        scores.append(
            score([mapping[h.creator_id] for h in hits], case.grades, allowed)
        )
    return Comparison(
        precision5=mean(x.precision5 for x in scores),
        recall5=mean(x.recall5 for x in scores if x.recall5 is not None),
        mrr=mean(x.mrr for x in scores),
        ndcg10=mean(x.ndcg10 for x in scores if x.ndcg10 is not None),
        no_match=sum(x.recall5 is None for x in scores),
        false_positives=sum(x.false_positive for x in scores),
        verified_citations=citations,
    )


def request(case: Case, key: str, port: int) -> tuple[float, float]:
    connection = HTTPConnection("127.0.0.1", port, timeout=8)
    try:
        start = perf_counter()
        connection.request(
            "POST",
            "/api/v1/discovery/search",
            case.model_dump_json(exclude={"grades"}).encode(),
            {"Content-Type": "application/json", "X-API-Key": key},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"Benchmark HTTP {response.status}")
        result = SearchResponse.model_validate_json(response.read())
        verify("", "", result.retrieval_mode == "hybrid", True)
        return (perf_counter() - start) * 1000, result.retrieval_ms
    finally:
        connection.close()


async def run(port: int) -> Report:
    settings = Settings()
    if settings.model_mode != "fixture":
        raise ValueError("Fixture benchmark only")
    if not settings.admin_api_key:
        raise ValueError("Configure local operator key")
    key = settings.admin_api_key.get_secret_value()
    cases = labels()
    engine = create_async_engine(
        str(settings.database_url), isolation_level="REPEATABLE READ"
    )
    try:
        async with AsyncSession(engine) as db:
            before, rows = await snapshot(db)
            comparisons = [
                await compare(db, rows, cases, m)
                for m in ("lexical", "vector", "hybrid")
            ]
        timings = []
        await asyncio.to_thread(request, cases[0], key, port)
        for n in (1, 5, 10):
            sem = asyncio.Semaphore(n)

            async def timed(
                case: Case, sem: asyncio.Semaphore = sem
            ) -> tuple[float, float]:
                async with sem:
                    return await asyncio.to_thread(request, case, key, port)

            start = perf_counter()
            samples = await asyncio.gather(*(timed(case) for case in cases))
            http, sql = zip(*samples, strict=True)
            timings.append(
                Timing.model_validate(
                    {
                        "concurrency": n,
                        "samples": 20,
                        "http_p50_ms": median(http),
                        "http_p95_ms": sorted(http)[18],
                        "retrieval_p50_ms": median(sql),
                        "retrieval_p95_ms": sorted(sql)[18],
                        "requests_per_second": 20 / (perf_counter() - start),
                    }
                )
            )
        async with AsyncSession(engine) as db:
            after, _ = await snapshot(db)
            verify(before, after, labels() == cases, True)
    finally:
        await engine.dispose()
    return Report(
        completed_at=datetime.now(UTC),
        mode="fixture",
        corpus_hash=sha256((ROOT / "manifest.json").read_bytes()).hexdigest(),
        labels_hash=sha256(BRIEFS.read_bytes()).hexdigest(),
        snapshot=before,
        commit=(
            await asyncio.to_thread(
                subprocess.check_output, ["git", "rev-parse", "HEAD"], text=True
            )
        ).strip(),
        dirty=bool(
            await asyncio.to_thread(
                subprocess.check_output, ["git", "status", "--porcelain"], text=True
            )
        ),
        pipeline=PIPELINE,
        environment=platform.platform(),
        request_limit=settings.discovery_limit,
        articles=60,
        briefs=20,
        lexical=comparisons[0],
        vector=comparisons[1],
        hybrid=comparisons[2],
        timings=(timings[0], timings[1], timings[2]),
        leakage=0,
        fallback=0,
        errors=0,
        command=f"python -m creatorlens.benchmark --port {port}",
    )


def publish(report: Report) -> None:
    folder = LATEST.parent / report.completed_at.strftime("%Y%m%dT%H%M%S%fZ")
    data = report.model_dump_json(indent=2)
    atomic(folder / "report.json", data)
    lines = ["mode," + ",".join(Comparison.model_fields)]
    for name in ("lexical", "vector", "hybrid"):
        lines.append(
            name + "," + ",".join(map(str, getattr(report, name).model_dump().values()))
        )
    atomic(folder / "metrics.csv", "\n".join(lines) + "\n")
    atomic(
        folder / "summary.md",
        "# Fixture evaluation\n\nSynthetic mechanics only. Live quality and costs unknown.\n\n"
        + "\n".join(
            "|" + x.replace(",", "|") + "|"
            for x in [lines[0], ",".join(["---"] * 8), *lines[1:]]
        )
        + "\n\n```json\n"
        + data
        + "\n```\n",
    )
    atomic(LATEST, data)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, choices=[8000, 8014], default=8000)
    publish(asyncio.run(run(parser.parse_args().port)))
