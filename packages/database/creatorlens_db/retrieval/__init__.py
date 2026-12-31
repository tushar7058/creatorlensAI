"""Discovery boundary types."""

from datetime import datetime
from typing import Annotated, Literal
from unicodedata import normalize
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


def canonical(value: str) -> str:
    return " ".join(normalize("NFC", value).casefold().split())


Label = Annotated[
    str,
    Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$"),
    AfterValidator(canonical),
]
Options = Annotated[list[Label], Field(min_length=1, max_length=20)]


class Filters(Strict):
    languages_any: Options | None = None
    topics_any: Options | None = None
    content_types: Options | None = None


class Brief(Strict):
    allow_google_embedding: bool = False
    query: str = Field(min_length=1, max_length=500, pattern=r"^[^\x00]+$")
    filters: Filters = Field(default_factory=Filters)
    top_k: int = Field(default=5, ge=1, le=20)


class Citation(Strict):
    provider: str = "fixture"
    model: str = ""
    fallback: bool = False
    evidence_id: str
    content_id: UUID
    version_id: UUID
    excerpt: str
    source_uri: str
    observed_at: datetime


class Creator(Strict):
    creator_id: UUID
    display_name: str
    evidence: list[Citation] = Field(min_length=1, max_length=3)


class Detail(Creator):
    request_id: UUID
    provider_mode: Literal["fixture", "live"] = "fixture"
    topics: list[str]
    languages: list[str]
    formats: list[str]
    unknowns: list[str]


class Match(Creator):
    rank: int
    ranking_score: float
    explanation: str


class SearchResponse(Strict):
    request_id: UUID
    provider_mode: Literal["fixture", "live"] = "fixture"
    retrieval_mode: Literal["hybrid", "lexical"]
    applied_filters: Filters
    results: list[Match]
    notices: list[str]
    retrieval_ms: float
