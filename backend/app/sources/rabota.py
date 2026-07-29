from __future__ import annotations

import asyncio
import json
import re
from urllib.parse import quote

from app.config import settings
from app.filters import (
    SearchQuery,
    looks_remote,
    matches_location_rules,
    passes_it_level,
    passes_it_title,
    search_keywords,
)
from app.http import new_client
from app.models import Category, SourceName, Vacancy, WorkFormat

_VAC_BLOCK = re.compile(
    r"vacancies:\[(\{.*?)\],(?:similarVacancies|debugInfo)",
    re.S,
)
_VAC_ITEM = re.compile(
    r"\{id:(\d+),title:\"((?:\\.|[^\"\\])*)\"(.*?)(?=\},\{id:|\}$)",
    re.S,
)


def _decode(s: str) -> str:
    try:
        return json.loads(f'"{s}"')
    except json.JSONDecodeError:
        return s


def _salary(blob: str) -> str | None:
    m = re.search(r"salary:\{[^}]*from:(\d+)[^}]*to:(\d+)", blob)
    if m:
        return f"{m.group(1)}–{m.group(2)} ₽"
    m = re.search(r"salary:\{[^}]*from:(\d+)", blob)
    if m:
        return f"от {m.group(1)} ₽"
    m = re.search(r"salary:\{[^}]*to:(\d+)", blob)
    if m:
        return f"до {m.group(1)} ₽"
    return None


def _company(blob: str) -> str | None:
    m = re.search(r"company:\{[^}]*?name:\"((?:\\.|[^\"\\])*)\"", blob)
    if m:
        return _decode(m.group(1))
    m = re.search(r"employer:\{[^}]*?name:\"((?:\\.|[^\"\\])*)\"", blob)
    if m:
        return _decode(m.group(1))
    return None


def _work_format(blob: str, title: str) -> WorkFormat:
    text = f"{title} {blob}"
    if looks_remote(text) or "is_remote:!0" in blob or "is_remote:true" in blob:
        return WorkFormat.REMOTE
    if "гибрид" in text.lower():
        return WorkFormat.HYBRID
    return WorkFormat.UNKNOWN


def parse_vacancies_js(html: str) -> list[dict]:
    m = _VAC_BLOCK.search(html)
    block = m.group(1) if m else html
    out: list[dict] = []
    for mm in _VAC_ITEM.finditer(block + "}"):
        vid, title_raw, rest = mm.group(1), mm.group(2), mm.group(3)
        out.append(
            {
                "id": vid,
                "title": _decode(title_raw),
                "salary": _salary(rest),
                "company": _company(rest),
                "blob": rest,
            }
        )
    return out


def _map(item: dict, query: SearchQuery, *, city: str | None) -> Vacancy | None:
    title = item["title"]
    if not title:
        return None
    if query.category == Category.IT and not passes_it_title(title, query):
        return None
    if query.category == Category.OTHER and not passes_it_level(title, None):
        return None
    fmt = _work_format(item.get("blob") or "", title)
    vac = Vacancy(
        id=f"rabota:{item['id']}",
        source=SourceName.RABOTA,
        category=query.category,
        title=title,
        company=item.get("company"),
        url=f"https://spb.rabota.ru/vacancy/{item['id']}",
        city=city,
        work_format=fmt,
        salary=item.get("salary"),
        query=query.text,
    )
    if not matches_location_rules(vac, query):
        return None
    return vac


async def fetch(query: SearchQuery) -> list[Vacancy]:
    out: list[Vacancy] = []
    seen: set[str] = set()
    q = quote(search_keywords(query))

    if query.remote_only:
        urls: list[tuple[str, str | None]] = [
            (f"https://www.rabota.ru/vacancy?query={q}", None),
        ]
    else:
        urls = [
            (f"https://spb.rabota.ru/vacancy?query={q}", "Санкт-Петербург"),
            (f"https://www.rabota.ru/vacancy?query={q}", None),
        ]

    async with new_client() as client:
        await client.get("https://spb.rabota.ru/")
        for url, city in urls:
            for page in range(settings.max_pages_per_query):
                page_url = url if page == 0 else f"{url}&page={page + 1}"
                r = await client.get(page_url)
                if r.status_code == 403:
                    raise RuntimeError("Rabota.ru HTTP 403 (Qrator)")
                if r.status_code != 200:
                    raise RuntimeError(f"Rabota.ru HTTP {r.status_code}")
                raw = await asyncio.to_thread(parse_vacancies_js, r.text)
                if not raw:
                    break
                for item in raw:
                    vac = _map(item, query, city=city)
                    if not vac or vac.id in seen:
                        continue
                    seen.add(vac.id)
                    if city is None and vac.city is None and vac.work_format == WorkFormat.UNKNOWN:
                        if query.remote_only or query.remote_only_outside_spb:
                            continue
                    out.append(vac)
    return out
