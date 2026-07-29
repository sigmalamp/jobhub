from __future__ import annotations

import asyncio
import re

from bs4 import BeautifulSoup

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

TOWN_SPB = "14"


def _salary_from_card(item) -> str | None:
    text = item.get_text(" ", strip=True)
    m = re.search(r"(\d[\d\s]*\s*₽(?:\s*[–—\-]\s*\d[\d\s]*\s*₽)?)", text)
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()
    if "₽" in text and "договор" in text.lower():
        return "по договорённости"
    return None


def _parse_html(html: str, query: SearchQuery, *, default_city: str | None) -> list[Vacancy]:
    soup = BeautifulSoup(html, "lxml")
    out: list[Vacancy] = []
    seen: set[str] = set()

    for item in soup.select(".f-test-search-result-item"):
        link = item.select_one('a[href*="/vakansii/"][href$=".html"]')
        if not link:
            continue
        href = link.get("href") or ""
        m = re.search(r"/vakansii/[^\"']*?(\d{6,})\.html", href)
        if not m:
            continue
        vid = m.group(1)
        if vid in seen:
            continue

        title = link.get_text(" ", strip=True)
        if not title or len(title) < 3:
            continue
        if query.category == Category.IT and not passes_it_title(title, query):
            continue
        if query.category == Category.OTHER and not passes_it_level(title, None):
            continue

        texts = [a.get_text(" ", strip=True) for a in item.select("a") if a.get_text(strip=True)]
        company = texts[1] if len(texts) > 1 else None
        blob = item.get_text(" ", strip=True)
        fmt = WorkFormat.REMOTE if looks_remote(blob) else WorkFormat.UNKNOWN
        if default_city is None:
            fmt = WorkFormat.REMOTE
        city = default_city

        url = href if href.startswith("http") else f"https://www.superjob.ru{href}"
        vac = Vacancy(
            id=f"superjob:{vid}",
            source=SourceName.SUPERJOB,
            category=query.category,
            title=title,
            company=company,
            url=url.split("?")[0],
            city=city,
            work_format=fmt,
            salary=_salary_from_card(item),
            query=query.text,
        )
        if not matches_location_rules(vac, query):
            continue
        seen.add(vid)
        out.append(vac)
    return out


async def fetch(query: SearchQuery) -> list[Vacancy]:
    out: list[Vacancy] = []
    seen: set[str] = set()
    keywords = search_keywords(query)

    searches: list[tuple[dict[str, str], str | None]] = []
    if query.remote_only:
        searches.append(({"keywords": keywords, "remote": "1"}, None))
    else:
        searches.append(({"keywords": keywords, "geo[t][0]": TOWN_SPB}, "Санкт-Петербург"))
        searches.append(({"keywords": keywords, "remote": "1"}, None))

    async with new_client() as client:
        for params, city in searches:
            for page in range(settings.max_pages_per_query):
                p = dict(params)
                if page:
                    p["page"] = str(page + 1)
                r = await client.get("https://www.superjob.ru/vacancy/search/", params=p)
                if r.status_code != 200:
                    raise RuntimeError(f"SuperJob HTTP {r.status_code}")
                batch = await asyncio.to_thread(_parse_html, r.text, query, default_city=city)
                if not batch:
                    break
                for vac in batch:
                    if vac.id in seen:
                        continue
                    seen.add(vac.id)
                    out.append(vac)
    return out
