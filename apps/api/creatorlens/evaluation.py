import os
import tempfile
from collections.abc import Mapping
from hashlib import sha256
from math import log2
from pathlib import Path
from typing import Literal, Self

from creatorlens_db.retrieval import Filters
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Case(Record):
    query: str
    filters: Filters
    grades: dict[str, Literal[0, 1, 2]]


class Suite(Record):
    version: Literal[1]
    corpus: str
    cases: list[Case] = Field(min_length=20, max_length=20)


ROOT = Path("fixtures/demo")
BRIEFS = ROOT / "briefs.json"


def labels() -> list[Case]:
    suite = Suite.model_validate_json(BRIEFS.read_bytes())
    if suite.corpus != sha256((ROOT / "manifest.json").read_bytes()).hexdigest():
        raise ValueError("Corpus changed")
    return suite.cases


class Score(Record):
    precision5: float
    recall5: float | None
    mrr: float
    ndcg10: float | None
    false_positive: bool


def score(ids: list[str], grades: Mapping[str, int], allowed: set[str]) -> Score:
    if set(ids) - allowed or len(set(ids)) != len(ids):
        raise ValueError("Ineligible or duplicate creator")
    relevant = {k: v for k, v in grades.items() if k in allowed and v > 0}
    hits = sum(k in relevant for k in ids[:5])

    def gain(values: list[int]) -> float:
        return sum((2**v - 1) / log2(i + 2) for i, v in enumerate(values[:10]))

    ideal = gain(sorted(relevant.values(), reverse=True))
    return Score(
        precision5=hits / 5,
        recall5=hits / len(relevant) if relevant else None,
        mrr=next((1 / i for i, k in enumerate(ids, 1) if k in relevant), 0),
        ndcg10=gain([relevant.get(k, 0) for k in ids]) / ideal if ideal else None,
        false_positive=bool(ids and not relevant),
    )


class Comparison(Record):
    precision5: float = Field(ge=0, le=1)
    recall5: float = Field(ge=0, le=1)
    mrr: float = Field(ge=0, le=1)
    ndcg10: float = Field(ge=0, le=1)
    no_match: int = Field(ge=0, le=20)
    false_positives: int = Field(ge=0, le=20)
    verified_citations: int = Field(ge=0)


class Timing(Record):
    concurrency: Literal[1, 5, 10]
    samples: Literal[20]
    http_p50_ms: float = Field(ge=0)
    http_p95_ms: float = Field(ge=0)
    retrieval_p50_ms: float = Field(ge=0)
    retrieval_p95_ms: float = Field(ge=0)
    requests_per_second: float = Field(gt=0)


class Report(Record):
    completed_at: AwareDatetime
    mode: Literal["fixture"]
    corpus_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    labels_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    snapshot: str = Field(pattern=r"^[0-9a-f]{64}$")
    commit: str
    dirty: bool
    pipeline: str
    environment: str
    request_limit: int
    articles: Literal[60]
    briefs: Literal[20]
    lexical: Comparison
    vector: Comparison
    hybrid: Comparison
    timings: tuple[Timing, Timing, Timing]
    leakage: Literal[0]
    fallback: Literal[0]
    errors: Literal[0]
    command: str

    @model_validator(mode="after")
    def consistency(self) -> Self:
        if [t.concurrency for t in self.timings] != [1, 5, 10]:
            raise ValueError("Incomplete timing series")
        for t in self.timings:
            if t.http_p95_ms < t.http_p50_ms or t.retrieval_p95_ms < t.retrieval_p50_ms:
                raise ValueError("Invalid percentile order")
        for result in (self.lexical, self.vector, self.hybrid):
            if (
                result.no_match != self.hybrid.no_match
                or result.false_positives > result.no_match
            ):
                raise ValueError("Inconsistent judgments")
        return self


LATEST = Path(os.getenv("REPORT_DIR", ".local/reports")) / "latest.json"


def verify(before: str, after: str, branches: bool, permitted: bool) -> None:
    if before != after or not branches or not permitted:
        raise ValueError("Evaluation invalid")


def atomic(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
        f.write(data)
    try:
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)
