from __future__ import annotations

import asyncio
import re
from urllib.parse import quote

from bs4 import BeautifulSoup

from app.config import settings
from app.filters import SearchQuery, looks_remote, matches_location_rules, passes_it_title, search_keywords
from app.http import new_client
from app.models import Category, SourceName, Vacancy, WorkFormat

BASE = "https://geekjob.ru"


def _parse(html: str, query: SearchQuery) -> list[Vacancy]:
    soup = BeautifulSoup(html, "lxml")
    out: list[Vacancy] = []
    seen: set[str] = set()

    for item in soup.select("li.collection-item"):
        for img in item.find_all("img"):
            img.decompose()
        link = item.select_one('a[href*="/vacancy/"], a[href*="/geek/"]')
        if not link:
            continue
        href = link.get("href") or ""
        m = re.search(r"/(?:vacancy|geek)/([a-f0-9]+)", href)
        if not m:
            continue
        vid = m.group(1)
        if vid in seen:
            continue

        title_el = item.select_one("a.title") or link
        title = title_el.get_text(" ", strip=True)
        ps = [p.get_text(" ", strip=True) for p in item.select("p") if p.get_text(strip=True)]
        # company often absent; salary may sit in a badge
        company = None
        salary_el = item.select_one(".badge")
        salary = salary_el.get_text(" ", strip=True) if salary_el else None
        if not title and ps:
            title = ps[0]
        if not title:
            continue
        if not passes_it_title(title, query):
            continue

        blob = item.get_text(" ", strip=True)
        fmt = WorkFormat.REMOTE if looks_remote(blob) else WorkFormat.UNKNOWN
        city = None
        low = blob.lower()
        if any(x in low for x in ("спб", "петербург", "spb", "saint petersburg")):
            city = "Санкт-Петербург"
        elif any(x in low for x in ("москва", "moscow")):
            city = "Москва"
        if "relocate" in low:
            fmt = WorkFormat.REMOTE
        # GeekJob rarely shows city; unmarked cards are usually remote RF.
        if city is None and fmt == WorkFormat.UNKNOWN:
            fmt = WorkFormat.REMOTE

        path = href if href.startswith("http") else f"{BASE}{href}"
        vac = Vacancy(
            id=f"geekjob:{vid}",
            source=SourceName.GEEKJOB,
            category=Category.IT,
            title=title,
            company=company,
            url=path,
            city=city,
            work_format=fmt,
            salary=salary,
            query=query.text,
        )
        if matches_location_rules(vac, query):
            seen.add(vid)
            out.append(vac)
    return out


async def fetch(query: SearchQuery) -> list[Vacancy]:
    if query.category != Category.IT:
        return []

    out: list[Vacancy] = []
    seen: set[str] = set()
    qs_text = search_keywords(query)
    async with new_client() as client:
        for page in range(settings.max_pages_per_query):
            qs = quote(qs_text)
            url = f"{BASE}/?qs={qs}" if page == 0 else f"{BASE}/?qs={qs}&page={page + 1}"
            r = await client.get(url)
            if r.status_code != 200:
                raise RuntimeError(f"GeekJob HTTP {r.status_code}")
            batch = await asyncio.to_thread(_parse, r.text, query)
            if not batch:
                break
            for vac in batch:
                if vac.id in seen:
                    continue
                seen.add(vac.id)
                out.append(vac)
    return out
