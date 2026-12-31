import asyncio
import math
import re
from collections.abc import Awaitable, Callable
from hashlib import sha256
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

SPACE = "fixture-hash-v1"
MODEL = "fixture-prefix-v1"
DIM = 64
TOPICS = (
    "Python for beginners",
    "AI tools for students",
    "पाइथन की शुरुआत",
    "Studio filming",
    "Running club",
    "Badminton basics",
    "Train travel",
    "शहर की यात्रा",
    "Travel photography",
    "Interface design",
    "Poster design",
    "Python graphics",
)


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


class Evidence(Strict):
    id: str = Field(pattern=r"^e[0-9]{1,3}$")
    modality: Literal["text"] = "text"
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    quote: str = Field(min_length=1, max_length=256)


class Claim(Strict):
    label: str = Field(min_length=1, max_length=80)
    evidence_ids: list[str] = Field(min_length=1, max_length=8)


class Language(Strict):
    code: Literal["en", "hi"]
    evidence_ids: list[str] = Field(min_length=1, max_length=8)


class Output(Strict):
    mode: Literal["fixture", "live"]
    schema_version: Literal["1"]
    topics: list[Claim] = Field(max_length=8)
    languages: list[Language] = Field(max_length=8)
    formats: list[Claim] = Field(max_length=8)
    evidence: list[Evidence] = Field(max_length=16)
    unknowns: list[Literal["topics", "languages", "formats"]] = Field(max_length=3)


class Provider(Protocol):
    async def extract(self, source: str, repair: bool = False) -> str: ...
    async def embed(self, source: str) -> tuple[str, list[float]]: ...


class Fixture:
    async def extract(self, source: str, repair: bool = False) -> str:
        prefix = source.partition(" — ")[0]
        result = Output(
            mode="fixture",
            schema_version="1",
            topics=[],
            languages=[],
            formats=[],
            evidence=[],
            unknowns=["topics", "languages", "formats"],
        )
        if prefix in TOPICS:
            result.evidence = [
                Evidence(id="e1", start=0, end=len(prefix), quote=prefix)
            ]
            result.topics = [Claim(label=prefix, evidence_ids=["e1"])]
            result.languages = [
                Language(
                    code="hi" if prefix[0] > "\u0900" else "en", evidence_ids=["e1"]
                )
            ]
            result.unknowns = ["formats"]
        return result.model_dump_json()

    async def embed(self, source: str) -> tuple[str, list[float]]:
        vector = [0.0] * DIM
        for word in re.findall(r"\w+", source.casefold()):
            vector[sha256(word.encode()).digest()[0] % DIM] += 1
        return SPACE, vector


def provider(mode: str) -> Provider:
    if mode != "fixture":
        raise PermissionError("Unsupported mode")
    return Fixture()


def validate(raw: str, source: str, mode: str = "fixture") -> Output:
    if len(raw) > 16384:
        raise ValueError("INVALID_OUTPUT")
    result = Output.model_validate_json(raw)
    if result.mode != mode:
        raise ValueError("MODE_MISMATCH")
    allowed = (
        TOPICS
        if mode == "fixture"
        else (
            *TOPICS,
            "Python",
            "AI",
            "Travel",
            "Design",
            "Photography",
            "Running",
            "Train",
            "पाइथन",
            "यात्रा",
        )
    )
    quotes = {e.id: e.quote for e in result.evidence}
    if len(quotes) != len(result.evidence) or any(
        e.end > len(source) or source[e.start : e.end] != e.quote
        for e in result.evidence
    ):
        raise ValueError("INVALID_SPAN")
    for claim in result.topics:
        if claim.label not in allowed or any(
            quotes.get(i, "").casefold() != claim.label.casefold()
            for i in claim.evidence_ids
        ):
            raise ValueError("INVALID_TOPIC")
    for lang in result.languages:
        for key in lang.evidence_ids:
            q = quotes.get(key, "")
            if q not in allowed or lang.code != ("hi" if q[0] > "\u0900" else "en"):
                raise ValueError("INVALID_LANGUAGE")
    for fmt in result.formats:
        if fmt.label != "tutorial" or any(
            quotes.get(i, "").lower() != "tutorial" for i in fmt.evidence_ids
        ):
            raise ValueError("INVALID_FORMAT")
    claims: list[Claim | Language] = [
        *result.topics,
        *result.formats,
        *result.languages,
    ]
    if set(quotes) != {k for c in claims for k in c.evidence_ids} or set(
        result.unknowns
    ) != {k for k in ("topics", "formats", "languages") if not getattr(result, k)}:
        raise ValueError("INVALID_REFERENCES")
    return result


async def extract_checked(
    client: Provider,
    source: str,
    guard: Callable[[], Awaitable[None]],
    reserve: Callable[[], Awaitable[bool]],
) -> Output:
    for repair in (False, True):
        await guard()
        async with asyncio.timeout(10):
            raw = await client.extract(source, repair)
        try:
            return validate(
                raw,
                source,
                "live" if getattr(client, "live", False) is True else "fixture",
            )
        except ValueError:
            if repair or not await reserve():
                break
    raise ValueError("INVALID_OUTPUT")


def validate_vector(
    space: str, values: list[float], expected: str = SPACE, dim: int = DIM
) -> None:
    if (
        space != expected
        or len(values) != dim
        or not any(values)
        or any(
            type(x) not in (int, float) or not math.isfinite(x) or abs(x) > 3e38
            for x in values
        )
    ):
        raise ValueError("INCOMPATIBLE_VECTOR")
