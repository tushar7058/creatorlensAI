import json
from collections import Counter
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .enrichment import schedule
from .repository import authorized

Key = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")]


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        str_min_length=1,
        str_max_length=50000,
        strict=True,
    )


class Creator(Strict):
    platform: Literal["fixture"]
    external_creator_id: Key
    display_name: str
    handle: Key


class Policy(Strict):
    external_creator_id: Key
    purpose: Literal[
        "store_content", "model_analysis", "discovery", "disclose_evidence"
    ]
    basis: Literal["synthetic_demo"]
    allowed: bool


class Article(Strict):
    external_creator_id: Key
    external_content_id: Key
    content_type: Literal["article"]
    title: str
    text: str
    source_uri: str = Field(pattern=r"^https://example\.invalid/demo/[a-zA-Z0-9_-]+$")
    published_at: AwareDatetime = Field(strict=False)
    license: Literal["synthetic_demo"]

    @field_validator("published_at")
    @classmethod
    def utc(cls, value: datetime) -> datetime:
        return value.astimezone(UTC)


class Manifest(Strict):
    schema_version: Literal["1"]
    dataset_id: Literal["demo"]
    data_class: Literal["synthetic"]
    creators: list[Creator]
    content: list[Any] = Field(max_length=1000)
    policies: list[Policy]


def load_demo() -> Manifest:
    return Manifest.model_validate_json(
        Path("fixtures/demo/manifest.json").read_bytes()
    )


def digest(value: BaseModel) -> str:
    return sha256(
        json.dumps(
            value.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


class Counts(BaseModel):
    seen: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    rejected: int = 0
    enrichment_failed: int = 0


async def register(db: AsyncSession, batch: Manifest) -> dict[str, tuple[UUID, UUID]]:
    # Serialize fixture writes across jobs. Policy seeding must never restore revoked grants.
    await db.execute(text("SELECT pg_advisory_xact_lock(173921)"))
    sources = {}
    rules = {(p.external_creator_id, p.purpose): p for p in batch.policies}
    if len(rules) != len(batch.policies) or len(
        {c.external_creator_id for c in batch.creators}
    ) != len(batch.creators):
        raise ValueError("duplicate manifest key")
    for c in batch.creators:
        key = c.external_creator_id
        row = (
            await db.execute(
                text(
                    "SELECT creator_id,id FROM creator_sources WHERE platform='fixture' AND external_creator_id=:key"
                ),
                {"key": key},
            )
        ).first()
        if row:
            creator, source = row
        else:
            creator = await db.scalar(
                text(
                    "INSERT INTO creators(display_name,canonical_handle) VALUES(:display_name,:handle) RETURNING id"
                ),
                c.model_dump(),
            )
            source = await db.scalar(
                text("""INSERT INTO creator_sources(creator_id,platform,external_creator_id,source_uri)
            VALUES(:creator,'fixture',:key,:uri) RETURNING id"""),
                {
                    "creator": creator,
                    "key": key,
                    "uri": f"https://example.invalid/{key}",
                },
            )
            for p in batch.policies:
                if p.external_creator_id == key:
                    await db.execute(
                        text("""INSERT INTO policy_records(creator_id,purpose,allowed,basis)
                    VALUES(:creator,:purpose,:allowed,:basis)"""),
                        dict(creator=creator, **p.model_dump()),
                    )
        grant = rules.get((key, "store_content"))
        if grant and grant.allowed:
            sources[key] = (creator, source)
    return sources


async def store(db: AsyncSession, a: Article, creator: UUID, source: UUID) -> str:
    args = dict(
        a.model_dump(),
        creator=creator,
        source=source,
        hash=digest(a),
        meta=a.model_dump_json(exclude={"text", "title"}),
    )
    row = (
        await db.execute(
            text("""SELECT i.id,v.content_hash FROM content_items i LEFT JOIN content_versions v ON i.current_version_id=v.id
    WHERE i.source_id=:source AND i.external_content_id=:external_content_id FOR UPDATE OF i"""),
            args,
        )
    ).first()
    if not await authorized(db, creator, row.id if row else None, "store_content"):
        return "denied"
    if row and row.content_hash == args["hash"]:
        return "unchanged"
    args["item"] = (
        row.id
        if row
        else await db.scalar(
            text("""INSERT INTO content_items(creator_id,source_id,external_content_id,source_uri,content_type,published_at)
    VALUES(:creator,:source,:external_content_id,:source_uri,:content_type,:published_at) RETURNING id"""),
            args,
        )
    )
    await db.execute(
        text("""INSERT INTO content_versions(content_id,content_hash,title,text_content,metadata,source_license)
    VALUES(:item,:hash,:title,:text,CAST(:meta AS jsonb),:license) ON CONFLICT(content_id,content_hash) DO NOTHING"""),
        args,
    )
    await db.execute(
        text("""UPDATE content_items SET current_version_id=(SELECT id FROM content_versions WHERE content_id=:item AND content_hash=:hash),
    source_uri=:source_uri,published_at=:published_at WHERE id=:item"""),
        args,
    )
    return "updated" if row else "inserted"


async def ingest(db: AsyncSession, batch: Manifest, job: UUID) -> Counts:
    sources = await register(db, batch)
    counts = Counts(seen=len(batch.content))
    accepted: list[UUID] = []
    parsed: list[Article | None] = []
    for raw in batch.content:
        try:
            a = Article.model_validate(raw)
            if any("\x00" in v for v in a.model_dump().values() if isinstance(v, str)):
                raise ValueError
            parsed.append(a)
        except (ValidationError, ValueError):
            parsed.append(None)
    keys = Counter((a.external_creator_id, a.external_content_id) for a in parsed if a)
    for index, article in enumerate(parsed):
        reason = "invalid_record"
        if article:
            key = article.external_creator_id
            if keys[key, article.external_content_id] > 1:
                reason = "duplicate_identity"
            elif key not in sources:
                reason = "unknown_or_denied"
            else:
                reason = await store(db, article, *sources[key])
                if reason in ("inserted", "updated", "unchanged"):
                    item = await db.scalar(
                        text(
                            "SELECT id FROM content_items WHERE source_id=:s AND external_content_id=:k"
                        ),
                        {"s": sources[key][1], "k": article.external_content_id},
                    )
                    accepted.append(item)
                    setattr(counts, reason, getattr(counts, reason) + 1)
                    continue
        counts.rejected += 1
        await db.execute(
            text(
                "INSERT INTO ingestion_rejects(job_id,record_key,reason_code) VALUES(:job,:key,:reason)"
            ),
            {"job": job, "key": str(index), "reason": reason},
        )
    await schedule(db, job, accepted)
    return counts
