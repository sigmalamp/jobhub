from __future__ import annotations

import asyncio
import logging

from app.aggregator import refresh
from app.config import settings
from app.store import Store

log = logging.getLogger(__name__)


async def run_daily_refresh(store: Store, stop: asyncio.Event) -> None:
    """Refresh after a short delay (so UI can load), then every REFRESH_INTERVAL_SECONDS."""
    try:
        await asyncio.wait_for(stop.wait(), timeout=3)
        return
    except TimeoutError:
        pass

    try:
        if await store.is_empty():
            log.info("cache empty — initial refresh")
            result = await refresh(store)
            log.info("initial refresh done: total=%s", result.total)
    except Exception:
        log.exception("initial refresh failed")

    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=settings.refresh_interval_seconds)
            break
        except TimeoutError:
            pass
        if stop.is_set():
            break
        try:
            log.info("scheduled daily refresh started")
            result = await refresh(store)
            log.info("scheduled refresh done: total=%s", result.total)
        except Exception:
            log.exception("scheduled refresh failed")
