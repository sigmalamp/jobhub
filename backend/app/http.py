from __future__ import annotations

import httpx

from app.config import settings


def new_client(*, proxy: str | None = None) -> httpx.AsyncClient:
    kwargs: dict = {
        "timeout": settings.http_timeout,
        "headers": {
            "User-Agent": settings.user_agent,
            "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        },
        "follow_redirects": True,
    }
    if proxy:
        kwargs["proxy"] = proxy
    return httpx.AsyncClient(**kwargs)
