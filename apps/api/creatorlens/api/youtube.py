import asyncio
import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from redis.asyncio import Redis
from redis.exceptions import RedisError

from .ingestions import DiscoveryRoute
from .sessions import Problem


class BrowserDiscovery(DiscoveryRoute):
    session_only = True


router = APIRouter(route_class=BrowserDiscovery)


class Keywords(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=200)


async def reserve(
    cache: Redis,
    limit: int,
    now: datetime,
    prefix: str = "lens:youtube:",
    cost: int = 1,
) -> None:
    local = now.astimezone(ZoneInfo("America/Los_Angeles"))
    midnight = local.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(
        days=1
    )
    ttl = int(midnight.timestamp() - local.timestamp()) + 60
    allowed = await cache.eval(
        """
    if tonumber(redis.call('GET',KEYS[1]) or '0') + tonumber(ARGV[3]) > tonumber(ARGV[1]) then return 0 end
    redis.call('INCRBY',KEYS[1],ARGV[3])
    redis.call('EXPIRE',KEYS[1],ARGV[2])
    return 1
    """,
        1,
        prefix + local.date().isoformat(),
        limit,
        ttl,
        cost,
    )
    if allowed != 1:
        raise Problem(429, "YOUTUBE_QUOTA_EXCEEDED")


async def detail_budget(cache: Redis, limit: int) -> bool:
    if limit < 2:
        return False
    try:
        async with asyncio.timeout(0.15):
            await reserve(cache, limit, datetime.now(UTC), "lens:youtube:details:", 2)
    except (Problem, OSError, RedisError):
        return False
    return True


class Video(BaseModel):
    video_id: str
    title: str
    channel_id: str
    channel_title: str
    published_at: AwareDatetime
    video_url: str
    channel_url: str
    thumbnail_url: str | None = None
    channel_avatar_url: str | None = None
    duration_seconds: int | None = None
    view_count: str | None = None
    like_count: str | None = None
    subscriber_count: str | None = None
    embeddable: bool | None = None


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
    thumbnails: object = None


def mapping(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def image(value: object, *, avatar: bool = False) -> str | None:
    hosts = (
        ("yt3.ggpht.com", "yt3.googleusercontent.com") if avatar else ("i.ytimg.com",)
    )
    for size in ("high", "medium", "default"):
        url = mapping(mapping(value).get(size)).get("url")
        if (
            isinstance(url, str)
            and len(url) <= 2048
            and url.startswith(tuple("https://" + host + "/" for host in hosts))
            and url.isascii()
            and url.isprintable()
            and " " not in url
        ):
            return url
    return None


def count(value: object) -> str | None:
    return (
        value
        if isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,19}", value)
        else None
    )


def duration(value: object) -> int | None:
    if not isinstance(value, str):
        return None
    match = re.fullmatch(
        r"P(?:([0-9]{1,5})D)?T(?:([0-9]{1,5})H)?(?:([0-9]{1,2})M)?(?:([0-9]{1,2})S)?",
        value,
    )
    if not match or value.endswith("T"):
        return None
    d, h, m, s = map(int, match.groups("0"))
    return d * 86400 + h * 3600 + m * 60 + s or None


class Match(BaseModel):
    id: Identifier
    snippet: Snippet

    def video(self, video: object = None, channel: object = None) -> Video:
        s = self.snippet
        stats = mapping(mapping(video).get("statistics"))
        audience = mapping(mapping(channel).get("statistics"))
        allowed = mapping(mapping(video).get("status")).get("embeddable")
        return Video(
            thumbnail_url=image(s.thumbnails),
            channel_avatar_url=image(
                mapping(mapping(channel).get("snippet")).get("thumbnails"), avatar=True
            ),
            duration_seconds=duration(
                mapping(mapping(video).get("contentDetails")).get("duration")
            ),
            view_count=count(stats.get("viewCount")),
            like_count=count(stats.get("likeCount")),
            subscriber_count=count(audience.get("subscriberCount"))
            if audience.get("hiddenSubscriberCount") is False
            else None,
            embeddable=allowed if isinstance(allowed, bool) else None,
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


async def call(resource: str, params: dict[str, str], key: str) -> bytearray:
    # Use the transport directly. HTTPX client request logs include query strings.
    req = httpx.Request(
        "GET",
        "https://www.googleapis.com/youtube/v3/" + resource,
        headers={"X-Goog-Api-Key": key, "Accept-Encoding": "identity"},
        params=params,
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
        return data
    except (TimeoutError, httpx.TimeoutException):
        raise Problem(504, "YOUTUBE_TIMEOUT") from None
    except (httpx.HTTPError, ValueError, KeyError, TypeError, RecursionError):
        raise Problem(502, "YOUTUBE_UNAVAILABLE") from None


async def details(
    resource: str, ids: set[str], parts: str, fields: str, key: str
) -> dict[str, Any]:
    try:
        async with asyncio.timeout(1):
            data = await call(
                resource,
                {
                    "part": parts,
                    "id": ",".join(sorted(ids)),
                    "fields": "items(id," + fields + ")",
                },
                key,
            )
            rows = mapping(json.loads(data)).get("items")
            if not isinstance(rows, list) or len(rows) > 10:
                return {}
            found: dict[str, Any] = {}
            seen = set()
            for row in rows:
                uid = mapping(row).get("id")
                if isinstance(uid, str) and uid in ids:
                    if uid in seen:
                        found.pop(uid, None)
                    else:
                        found[uid] = row
                    seen.add(uid)
            return found
    except (Problem, TimeoutError, ValueError, RecursionError):
        return {}


async def fetch(query: str, key: str, cache: Redis, limit: int) -> Results:
    data = await call(
        "search",
        {
            "part": "snippet",
            "type": "video",
            "q": query,
            "maxResults": "10",
            "fields": "items(id/videoId,snippet(title,channelId,channelTitle,publishedAt,thumbnails))",
        },
        key,
    )
    try:
        page = Page.model_validate_json(data, strict=True)
    except ValueError:
        raise Problem(502, "YOUTUBE_UNAVAILABLE") from None
    videos: dict[str, Any] = {}
    channels: dict[str, Any] = {}
    if page.items and await detail_budget(cache, limit):
        videos, channels = await asyncio.gather(
            details(
                "videos",
                {m.id.videoId for m in page.items},
                "contentDetails,statistics,status",
                "contentDetails/duration,statistics(viewCount,likeCount),status/embeddable",
                key,
            ),
            details(
                "channels",
                {m.snippet.channelId for m in page.items},
                "snippet,statistics",
                "snippet/thumbnails,statistics(subscriberCount,hiddenSubscriberCount)",
                key,
            ),
        )
    return Results(
        observed_at=datetime.now(UTC),
        items=[
            m.video(videos.get(m.id.videoId), channels.get(m.snippet.channelId))
            for m in page.items
        ],
    )


@router.post("/api/v1/discovery/youtube")
async def search(request: Request, body: Keywords) -> "Results":
    settings = request.app.state.settings
    if not settings.youtube_api_key:
        raise Problem(503, "YOUTUBE_DISABLED")
    await reserve(
        request.app.state.cache, settings.youtube_daily_search_limit, datetime.now(UTC)
    )
    return await fetch(
        body.query,
        settings.youtube_api_key.get_secret_value(),
        request.app.state.cache,
        settings.youtube_daily_detail_limit,
    )
