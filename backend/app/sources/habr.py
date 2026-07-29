from __future__ import annotations

from app.config import settings
from app.filters import SearchQuery, matches_location_rules, passes_it_level, passes_it_title
from app.http import new_client
from app.models import Category, SourceName, Vacancy, WorkFormat

HABR_URL = "https://career.habr.com/api/frontend/vacancies"
HABR_SPB = "c_679"
HABR_SKILLS_JUNIOR_MIDDLE = ("2", "3")


def _city_from(item: dict) -> str | None:
    locs = item.get("locations") or []
    if locs:
        titles = [x.get("title") for x in locs if isinstance(x, dict) and x.get("title")]
        if titles:
            return ", ".join(titles)
    loc = item.get("location")
    if isinstance(loc, dict):
        return loc.get("title")
    if isinstance(loc, str):
        return loc
    return None


def _salary(item: dict) -> str | None:
    s = item.get("salary")
    if isinstance(s, dict) and s.get("formatted"):
        return s["formatted"]
    return None


def _experience(item: dict) -> str | None:
    q = item.get("salaryQualification") or item.get("qualification")
    if isinstance(q, dict):
        return q.get("title")
    if isinstance(q, str):
        return q
    return None


def _map_item(item: dict, query: SearchQuery) -> Vacancy | None:
    title = item.get("title") or ""
    if not title:
        return None
    if query.category == Category.IT and not passes_it_title(title, query, _experience(item)):
        return None
    if query.category == Category.OTHER and not passes_it_level(title, _experience(item)):
        return None

    remote = bool(item.get("remoteWork"))
    href = item.get("href") or f"/vacancies/{item.get('id')}"
    url = href if href.startswith("http") else f"https://career.habr.com{href}"
    company = (item.get("company") or {}).get("title")
    published = None
    pd = item.get("publishedDate")
    if isinstance(pd, dict):
        published = pd.get("date") or pd.get("title")

    vac = Vacancy(
        id=f"habr:{item['id']}",
        source=SourceName.HABR,
        category=query.category,
        title=title,
        company=company,
        url=url,
        city=_city_from(item),
        work_format=WorkFormat.REMOTE if remote else WorkFormat.OFFICE,
        salary=_salary(item),
        experience=_experience(item),
        published_at=published,
        query=query.text,
    )
    if not matches_location_rules(vac, query):
        return None
    return vac


async def fetch(query: SearchQuery) -> list[Vacancy]:
    out: list[Vacancy] = []
    seen: set[str] = set()

    async with new_client() as client:
        client.headers["Accept"] = "application/json"
        if query.remote_only:
            param_sets: list[dict] = [{"remote": "true"}]
        else:
            param_sets = [
                {"locations[]": HABR_SPB},
                {"remote": "true"},
            ]
        for extra in param_sets:
            for page in range(1, settings.max_pages_per_query + 1):
                params: list[tuple[str, str]] = [
                    ("q", query.text),
                    ("sort", "date"),
                    ("page", str(page)),
                ]
                for s in HABR_SKILLS_JUNIOR_MIDDLE:
                    params.append(("s[]", s))
                for k, v in extra.items():
                    params.append((k, str(v)))

                r = await client.get(HABR_URL, params=params)
                if r.status_code != 200:
                    continue
                data = r.json()
                for item in data.get("list") or []:
                    vac = _map_item(item, query)
                    if not vac or vac.id in seen:
                        continue
                    seen.add(vac.id)
                    out.append(vac)
    return out
