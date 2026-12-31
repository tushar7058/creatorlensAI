"""One immutable deployment configuration per service process."""

from creatorlens_core.config import Settings
from creatorlens_intelligence import DIM, MODEL, SPACE
from creatorlens_intelligence.live import space

settings: Settings | None = None


def configure(s: Settings) -> None:
    global settings
    settings = s if s.model_mode == "live" else None


def pipeline() -> str:
    if settings is None:
        return f"fixture/1/{MODEL}/{SPACE}"
    return f"live/1/{settings.google_corpus_sha256}/{settings.groq_corpus_sha256}/{settings.extractor}/{settings.gemini_model}/{settings.groq_model}/{settings.groq_fallback}/{space(settings)}"


def embedding() -> tuple[str, int]:
    return (
        (SPACE, DIM)
        if settings is None
        else (space(settings), settings.embedding_dimension)
    )


def models() -> list[str]:
    if settings is None:
        return [MODEL]
    if settings.extractor == "groq":
        return [settings.groq_model]
    return [settings.gemini_model] + (
        [settings.groq_model] if settings.groq_fallback else []
    )
