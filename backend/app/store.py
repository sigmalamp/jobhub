from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TypeVar

import redis.asyncio as redis

from app.config import settings
from app.models import Vacancy

KEY_ITEMS = "jobs:items"
KEY_META = "jobs:meta"
KEY_ERRORS = "jobs:errors"

T = TypeVar("T")


def paginate(items: list[T], page: int, page_size: int) -> tuple[list[T], int, int]:
    """Filter-then-slice: return (page_items, total, pages). page is 1-based."""
    total = len(items)
    pages = (total + page_size - 1) // page_size if total else 0
    start = max(0, (page - 1) * page_size)
    return items[start : start + page_size], total, pages


class Store:
    def __init__(self, url: str | None = None) -> None:
        self._redis = redis.from_url(
            url or settings.redis_url,
            decode_responses=True,
            socket_timeout=120,
            socket_connect_timeout=10,
        )

    async def close(self) -> None:
        await self._redis.aclose()

    async def save(self, items: list[Vacancy], errors: dict[str, str]) -> None:
        """Replace the full vacancy set — stale listings are dropped."""
        await self._redis.delete(KEY_ITEMS)
        # Small discrete writes (no MULTI) — safer on this host's TCP stack.
        batch = 50
        for i in range(0, len(items), batch):
            chunk = items[i : i + batch]
            await self._redis.rpush(KEY_ITEMS, *[v.model_dump_json() for v in chunk])
        await self._redis.set(
            KEY_META,
            json.dumps(
                {
                    "cached_at": datetime.now(UTC).isoformat(),
                    "total": len(items),
                }
            ),
        )
        await self._redis.set(KEY_ERRORS, json.dumps(errors))
        await self._redis.expire(KEY_ITEMS, settings.cache_ttl_seconds)
        await self._redis.expire(KEY_META, settings.cache_ttl_seconds)
        await self._redis.expire(KEY_ERRORS, settings.cache_ttl_seconds)

    async def is_empty(self) -> bool:
        return await self._redis.llen(KEY_ITEMS) == 0

    async def list(
        self,
        *,
        category: str | None = None,
        source: str | None = None,
        q: str | None = None,
    ) -> tuple[list[Vacancy], str | None, dict[str, str]]:
        raw = await self._redis.lrange(KEY_ITEMS, 0, -1)
        meta_raw = await self._redis.get(KEY_META)
        err_raw = await self._redis.get(KEY_ERRORS)
        cached_at = None
        if meta_raw:
            cached_at = json.loads(meta_raw).get("cached_at")
        errors = json.loads(err_raw) if err_raw else {}

        items = [Vacancy.model_validate_json(x) for x in raw]
        if category and category != "all":
            items = [v for v in items if v.category.value == category]
        if source and source != "all":
            items = [v for v in items if v.source.value == source]
        if q:
            ql = q.lower()
            items = [
                v
                for v in items
                if ql in v.title.lower()
                or (v.company and ql in v.company.lower())
                or (v.city and ql in v.city.lower())
            ]
        return items, cached_at, errors
