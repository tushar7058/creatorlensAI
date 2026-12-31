import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from redis.asyncio import Redis

from .ingestions import DiscoveryRoute
from .sessions import Problem


class BrowserDiscovery(DiscoveryRoute):
    session_only = True


router = APIRouter(route_class=BrowserDiscovery)


class Keywords(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=200)


async def reserve(
    cache: Redis, limit: int, now: datetime, prefix: str = "lens:youtube:"
) -> None:
    local = now.astimezone(ZoneInfo("America/Los_Angeles"))
    midnight = local.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(
        days=1
    )
    ttl = int(midnight.timestamp() - local.timestamp()) + 60
    allowed = await cache.eval(
        """
    if tonumber(redis.call('GET',KEYS[1]) or '0') >= tonumber(ARGV[1]) then return 0 end
    redis.call('INCR',KEYS[1])
    redis.call('EXPIRE',KEYS[1],ARGV[2])
    return 1
    """,
        1,
        prefix + local.date().isoformat(),
        limit,
        ttl,
    )
    if allowed != 1:
        raise Problem(429, "YOUTUBE_QUOTA_EXCEEDED")


class Video(BaseModel):
    video_id: str
    title: str
    channel_id: str
    channel_title: str
    published_at: AwareDatetime
    video_url: str
    channel_url: str


class Results(BaseModel):
    source: Literal["youtube"] = "youtube"
    observed_at: AwareDatetime
    items: list[Video]


class Identifier(BaseModel):
    videoId: str = Field(pattern=r"^[A-Za-z0-9_-]{11}$")


class Snippet(BaseModel):
    channelId: str = Field(pattern=r"^UC[A-Za-z0-9_-]{22}$")
    channelTitle: str = Field(min_length=1, max_length=512)
    title: str = Field(min_length=1, max_length=1024)
    publishedAt: AwareDatetime


class Match(BaseModel):
    id: Identifier
    snippet: Snippet

    def video(self) -> Video:
        s = self.snippet
        return Video(
            video_id=self.id.videoId,
            title=s.title,
            channel_id=s.channelId,
            channel_title=s.channelTitle,
            published_at=s.publishedAt,
            video_url="https://www.youtube.com/watch?v=" + self.id.videoId,
            channel_url="https://www.youtube.com/channel/" + s.channelId,
        )


class Page(BaseModel):
    items: list[Match] = Field(max_length=10)


async def fetch(query: str, key: str) -> Results:
    # Use the transport directly. HTTPX client request logs include query strings.
    req = httpx.Request(
        "GET",
        "https://www.googleapis.com/youtube/v3/search",
        headers={"X-Goog-Api-Key": key, "Accept-Encoding": "identity"},
        params={
            "part": "snippet",
            "type": "video",
            "q": query,
            "maxResults": 10,
            "fields": "items(id/videoId,snippet(title,channelId,channelTitle,publishedAt))",
        },
    )
    data = bytearray()
    try:
        async with (
            asyncio.timeout(3),
            httpx.AsyncHTTPTransport(trust_env=False, retries=0) as transport,
        ):
            response = await transport.handle_async_request(req)
            try:
                if response.status_code == 429:
                    raise Problem(429, "YOUTUBE_QUOTA_EXCEEDED")
                async for chunk in response.aiter_bytes():
                    if len(data) + len(chunk) > 262144:
                        raise Problem(502, "YOUTUBE_UNAVAILABLE")
                    data.extend(chunk)
            finally:
                await response.aclose()
        if response.status_code == 403:
            errors = json.loads(data)["error"]["errors"]
            if any(
                e["reason"]
                in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded")
                for e in errors
            ):
                raise Problem(429, "YOUTUBE_QUOTA_EXCEEDED")
        if response.status_code != 200:
            raise Problem(502, "YOUTUBE_UNAVAILABLE")
        page = Page.model_validate_json(data, strict=True)
        return Results(
            observed_at=datetime.now(UTC), items=[m.video() for m in page.items]
        )
    except (TimeoutError, httpx.TimeoutException):
        raise Problem(504, "YOUTUBE_TIMEOUT") from None
    except (httpx.HTTPError, ValueError, KeyError, TypeError, RecursionError):
        raise Problem(502, "YOUTUBE_UNAVAILABLE") from None


@router.post("/api/v1/discovery/youtube")
async def search(request: Request, body: Keywords) -> "Results":
    settings = request.app.state.settings
    if not settings.youtube_api_key:
        raise Problem(503, "YOUTUBE_DISABLED")
    await reserve(
        request.app.state.cache, settings.youtube_daily_search_limit, datetime.now(UTC)
    )
    return await fetch(body.query, settings.youtube_api_key.get_secret_value())
