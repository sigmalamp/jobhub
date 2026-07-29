from __future__ import annotations

from urllib.parse import quote

from app.config import settings
from app.filters import SearchQuery, looks_remote, matches_location_rules, passes_it_level, passes_it_title
from app.http import new_client
from app.models import Category, SourceName, Vacancy, WorkFormat

REGION_SPB = "78"
BASE = "http://opendata.trudvsem.ru/api/v1/vacancies"


def _city(vac: dict) -> str | None:
    region = vac.get("region") or {}
    if isinstance(region, dict) and region.get("name"):
        return region["name"]
    addrs = vac.get("addresses") or {}
    addr = addrs.get("address")
    if isinstance(addr, list) and addr:
        return addr[0].get("location")
    if isinstance(addr, dict):
        return addr.get("location")
    return None


def _salary(vac: dict) -> str | None:
    if vac.get("salary"):
        return str(vac["salary"])
    lo, hi = vac.get("salary_min") or 0, vac.get("salary_max") or 0
    if lo or hi:
        if lo and hi:
            return f"{lo}–{hi}"
        return f"от {lo}" if lo else f"до {hi}"
    return None


def _work_format(vac: dict) -> WorkFormat:
    blob = " ".join(
        filter(
            None,
            [
                vac.get("job-name"),
                vac.get("schedule"),
                vac.get("employment"),
                vac.get("duty"),
                vac.get("requirements"),
            ],
        )
    )
    if looks_remote(blob):
        return WorkFormat.REMOTE
    if "гибрид" in blob.lower():
        return WorkFormat.HYBRID
    return WorkFormat.OFFICE


def _map(item: dict, query: SearchQuery) -> Vacancy | None:
    vac = item.get("vacancy") if "vacancy" in item else item
    if not isinstance(vac, dict):
        return None
    title = (vac.get("job-name") or "").strip()
    if not title:
        return None
    if query.category == Category.IT and not passes_it_title(
        title, query, vac.get("qualification")
    ):
        return None
    if query.category == Category.OTHER and not passes_it_level(title, vac.get("qualification")):
        return None

    company = (vac.get("company") or {}).get("name")
    url = vac.get("vac_url") or ""
    vid = vac.get("id") or ""
    if not url and company and vid:
        code = (vac.get("company") or {}).get("companycode") or ""
        url = f"https://trudvsem.ru/vacancy/card/{code}/{vid}"

    mapped = Vacancy(
        id=f"trudvsem:{vid}",
        source=SourceName.TRUDVSEM,
        category=query.category,
        title=title,
        company=company,
        url=url,
        city=_city(vac),
        work_format=_work_format(vac),
        salary=_salary(vac),
        experience=vac.get("qualification"),
        published_at=vac.get("creation-date") or vac.get("date_modify"),
        query=query.text,
    )
    if not matches_location_rules(mapped, query):
        return None
    return mapped


async def fetch(query: SearchQuery) -> list[Vacancy]:
    out: list[Vacancy] = []
    seen: set[str] = set()
    limit = 50
    pages = settings.max_pages_per_query

    if query.remote_only:
        urls = [
            f"{BASE}?text={quote(query.text + ' удаленная')}",
            f"{BASE}?text={quote(query.text)}",
        ]
    else:
        urls = [
            f"{BASE}/region/{REGION_SPB}?text={quote(query.text)}",
            f"{BASE}?text={quote(query.text + ' удаленная')}",
            f"{BASE}?text={quote(query.text)}",
        ]

    async with new_client() as client:
        client.headers["Accept"] = "application/json"
        for base_url in urls:
            for page in range(pages):
                url = (
                    f"{base_url}&offset={page}&limit={limit}"
                    if "?" in base_url
                    else f"{base_url}?offset={page}&limit={limit}"
                )
                r = await client.get(url)
                if r.status_code != 200:
                    raise RuntimeError(f"TrudVsem HTTP {r.status_code}: {r.text[:200]}")
                data = r.json()
                batch = (data.get("results") or {}).get("vacancies") or []
                if not batch:
                    break
                for item in batch:
                    vac = _map(item, query)
                    if not vac or vac.id in seen:
                        continue
                    seen.add(vac.id)
                    out.append(vac)
    return out
