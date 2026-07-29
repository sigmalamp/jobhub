from __future__ import annotations

import asyncio
import re
from html import unescape

from bs4 import BeautifulSoup

from app.config import settings
from app.filters import SearchQuery, is_spb, looks_remote, matches_location_rules, passes_it_level, passes_it_title
from app.http import new_client
from app.models import Category, SourceName, Vacancy, WorkFormat

HH_AREA_SPB = "2"
HH_AREA_RF = "113"
HH_EXPERIENCE = ("noExperience", "between1And3", "between3And6")


def _clean(text: str | None) -> str | None:
    if not text:
        return None
    t = re.sub(r"\s+", " ", unescape(text)).strip()
    return t or None


def _work_format(blob: str) -> WorkFormat:
    low = blob.lower()
    if looks_remote(low):
        if "гибрид" in low or "hybrid" in low:
            return WorkFormat.HYBRID
        return WorkFormat.REMOTE
    if "офис" in low or "office" in low:
        return WorkFormat.OFFICE
    return WorkFormat.UNKNOWN


def _parse_cards(html: str, query: SearchQuery) -> list[Vacancy]:
    soup = BeautifulSoup(html, "lxml")
    cards = soup.select('[data-qa="vacancy-serp__vacancy"]')
    out: list[Vacancy] = []
    seen: set[str] = set()

    for card in cards:
        title_el = card.select_one('[data-qa="serp-item__title-text"]') or card.select_one(
            '[data-qa="serp-item__title"]'
        )
        link_el = card.select_one('a[data-qa="serp-item__title"]') or card.select_one(
            'a[href*="/vacancy/"]'
        )
        if not title_el or not link_el:
            continue

        href = link_el.get("href") or ""
        m = re.search(r"/vacancy/(\d+)", href)
        if not m:
            continue
        vid = m.group(1)
        if vid in seen:
            continue
        seen.add(vid)

        title = _clean(title_el.get_text(" ", strip=True)) or ""
        if query.category == Category.IT and not passes_it_title(title, query):
            continue
        if query.category == Category.OTHER and not passes_it_level(title, None):
            continue

        company_el = card.select_one('[data-qa="vacancy-serp__vacancy-employer"]') or card.select_one(
            '[data-qa="vacancy-serp__vacancy-employer-name"]'
        )
        salary_el = card.select_one('[data-qa*="vacancy-salary"]')
        addr_el = card.select_one('[data-qa="vacancy-serp__vacancy-address"]')
        exp_el = card.select_one('[data-qa="vacancy-serp__vacancy-experience"]')

        company = _clean(company_el.get_text(" ", strip=True) if company_el else None)
        salary = _clean(salary_el.get_text(" ", strip=True) if salary_el else None)
        city = _clean(addr_el.get_text(" ", strip=True) if addr_el else None)
        experience = _clean(exp_el.get_text(" ", strip=True) if exp_el else None)

        blob = card.get_text(" ", strip=True)
        fmt = _work_format(blob)
        url = href.split("?")[0]
        if url.startswith("/"):
            url = f"https://hh.ru{url}"

        vac = Vacancy(
            id=f"hh:{vid}",
            source=SourceName.HH,
            category=query.category,
            title=title,
            company=company,
            url=url,
            city=city,
            work_format=fmt,
            salary=salary,
            experience=experience,
            query=query.text,
        )
        if matches_location_rules(vac, query):
            out.append(vac)
    return out


async def fetch(query: SearchQuery) -> list[Vacancy]:
    results: list[Vacancy] = []
    seen: set[str] = set()

    if query.remote_only:
        searches = [(HH_AREA_RF, "remote")]
    else:
        searches = [
            (HH_AREA_SPB, None),
            (HH_AREA_RF, "remote"),
        ]

    async with new_client() as client:
        for area, schedule in searches:
            for experience in HH_EXPERIENCE:
                for page in range(settings.max_pages_per_query):
                    params: dict[str, str | int] = {
                        "text": query.text,
                        "area": area,
                        "experience": experience,
                        "page": page,
                        "items_on_page": 50,
                        "order_by": "publication_time",
                        "search_field": "name",
                    }
                    if schedule:
                        params["schedule"] = schedule
                    r = await client.get("https://hh.ru/search/vacancy", params=params)
                    if r.status_code != 200:
                        continue
                    # BeautifulSoup is CPU-bound — don't block the API event loop.
                    for vac in await asyncio.to_thread(_parse_cards, r.text, query):
                        if vac.id in seen:
                            continue
                        if schedule == "remote" and is_spb(vac.city) and vac.work_format != WorkFormat.REMOTE:
                            continue
                        seen.add(vac.id)
                        results.append(vac)
    return results
