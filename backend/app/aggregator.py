from __future__ import annotations

import asyncio
import logging

from app.filters import ALL_QUERIES
from app.models import RefreshResponse, Vacancy
from app.sources import geekjob, habr, hh, rabota, superjob, trudvsem
from app.store import Store

log = logging.getLogger(__name__)

SOURCES = {
    "hh": hh.fetch,
    "habr": habr.fetch,
    "trudvsem": trudvsem.fetch,
    "superjob": superjob.fetch,
    "geekjob": geekjob.fetch,
    "rabota": rabota.fetch,
}

# Cap parallel source scrapers so the API stays responsive.
_SOURCE_SEM = asyncio.Semaphore(2)


async def refresh(store: Store) -> RefreshResponse:
    errors: dict[str, str] = {}
    by_source: dict[str, int] = {name: 0 for name in SOURCES}
    collected: list[Vacancy] = []
    seen: set[str] = set()
    lock = asyncio.Lock()

    async def run_source(name: str, fetch) -> None:
        local: list[Vacancy] = []
        async with _SOURCE_SEM:
            try:
                for query in ALL_QUERIES:
                    try:
                        batch = await fetch(query)
                    except Exception as e:  # noqa: BLE001 — isolate per query
                        msg = str(e).strip() or e.__class__.__name__
                        log.warning("%s / %s failed: %s", name, query.text, msg)
                        errors.setdefault(name, msg)
                        low = msg.lower()
                        if "429" in msg or "captcha" in low or "заблокирован" in low:
                            break
                        continue
                    local.extend(batch)
                    await asyncio.sleep(0)
            except Exception as e:  # noqa: BLE001
                msg = str(e).strip() or e.__class__.__name__
                errors.setdefault(name, msg)
                return
        async with lock:
            for vac in local:
                if vac.id in seen:
                    continue
                seen.add(vac.id)
                collected.append(vac)
                by_source[name] = by_source.get(name, 0) + 1

    await asyncio.gather(*(run_source(n, f) for n, f in SOURCES.items()))
    await store.save(collected, errors)
    return RefreshResponse(ok=True, total=len(collected), by_source=by_source, errors=errors)
