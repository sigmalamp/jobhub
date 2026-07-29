from __future__ import annotations

import re
from dataclasses import dataclass

from app.models import Category, Vacancy, WorkFormat


@dataclass(frozen=True)
class SearchQuery:
    text: str
    category: Category
    # IT: SPb office+remote, other RF cities remote-only
    # OTHER: remote-only anywhere
    remote_only: bool = False
    remote_only_outside_spb: bool = False


IT_QUERIES = [
    SearchQuery("Python разработчик", Category.IT, remote_only_outside_spb=True),
    SearchQuery("Java разработчик", Category.IT, remote_only_outside_spb=True),
    SearchQuery("Go разработчик", Category.IT, remote_only_outside_spb=True),
    SearchQuery("DevOps инженер", Category.IT, remote_only_outside_spb=True),
]

# Remote IT-adjacent roles and side gigs (not the four core IT roles).
OTHER_QUERIES = [
    SearchQuery("frontend разработчик", Category.OTHER, remote_only=True),
    SearchQuery("QA инженер", Category.OTHER, remote_only=True),
    SearchQuery("тестировщик", Category.OTHER, remote_only=True),
    SearchQuery("системный аналитик", Category.OTHER, remote_only=True),
    SearchQuery("бизнес аналитик", Category.OTHER, remote_only=True),
    SearchQuery("аналитик данных", Category.OTHER, remote_only=True),
    SearchQuery("product manager", Category.OTHER, remote_only=True),
    SearchQuery("системный администратор", Category.OTHER, remote_only=True),
    SearchQuery("техническая поддержка", Category.OTHER, remote_only=True),
    SearchQuery("helpdesk", Category.OTHER, remote_only=True),
    SearchQuery("верстальщик", Category.OTHER, remote_only=True),
    SearchQuery("1С разработчик", Category.OTHER, remote_only=True),
    SearchQuery("технический писатель", Category.OTHER, remote_only=True),
    SearchQuery("асессор", Category.OTHER, remote_only=True),
    SearchQuery("разметчик данных", Category.OTHER, remote_only=True),
    SearchQuery("подработка IT", Category.OTHER, remote_only=True),
    SearchQuery("фриланс программист", Category.OTHER, remote_only=True),
]

ALL_QUERIES = IT_QUERIES + OTHER_QUERIES

_IT_ROLE_RES: dict[str, re.Pattern[str]] = {
    "Python разработчик": re.compile(r"(python|django|fastapi|flask)", re.I),
    "Java разработчик": re.compile(r"(?<![a-z])java(?!script)(?![a-z])", re.I),
    "Go разработчик": re.compile(
        r"(golang|\bgo[\s\-_]?(developer|dev|разработ|engineer|инженер))", re.I
    ),
    "DevOps инженер": re.compile(r"(devops|dev\s*ops|\bsre\b|site\s*reliability)", re.I),
}

SPB_MARKERS = (
    "санкт-петербург",
    "санкт петербург",
    "спб",
    "петербург",
    "ленинград",
    "spb",
    "saint petersburg",
    "st. petersburg",
)

REMOTE_MARKERS = ("удал", "remote", "дистанц", "из дома")


def is_spb(city: str | None) -> bool:
    if not city:
        return False
    low = city.lower()
    return any(m in low for m in SPB_MARKERS)


def looks_remote(text: str | None) -> bool:
    if not text:
        return False
    low = text.lower()
    return any(m in low for m in REMOTE_MARKERS)


def matches_location_rules(vacancy: Vacancy, query: SearchQuery) -> bool:
    city = vacancy.city or ""
    blob = " ".join(
        filter(None, [city, vacancy.title, vacancy.company or "", vacancy.experience or ""])
    ).lower()
    remote = vacancy.work_format in {WorkFormat.REMOTE, WorkFormat.HYBRID} or looks_remote(blob)

    if query.remote_only:
        return remote

    if query.remote_only_outside_spb:
        if is_spb(city) or any(m in blob for m in SPB_MARKERS):
            return True
        return remote

    return True


def passes_it_level(title: str, experience: str | None) -> bool:
    blob = f"{title} {experience or ''}".lower()
    if any(x in blob for x in ("senior", "сеньор", "lead", "лид", "principal", "архитект")):
        return False
    if any(x in blob for x in ("intern", "стажёр", "стажер", "trainee")):
        return False
    return True


def matches_it_role(title: str, query: SearchQuery) -> bool:
    if query.category != Category.IT:
        return True
    pat = _IT_ROLE_RES.get(query.text)
    if not pat:
        return False
    return bool(pat.search(title))


def passes_it_title(title: str, query: SearchQuery, experience: str | None = None) -> bool:
    return passes_it_level(title, experience) and matches_it_role(title, query)


_IT_SEARCH_KEYWORDS = {
    "Python разработчик": "Python",
    "Java разработчик": "Java",
    "Go разработчик": "Golang",
    "DevOps инженер": "DevOps",
}

_OTHER_SEARCH_KEYWORDS = {
    "frontend разработчик": "frontend",
    "QA инженер": "QA",
    "тестировщик": "тестировщик",
    "системный аналитик": "системный аналитик",
    "бизнес аналитик": "бизнес-аналитик",
    "аналитик данных": "data analyst",
    "product manager": "product manager",
    "системный администратор": "системный администратор",
    "техническая поддержка": "техническая поддержка",
    "helpdesk": "helpdesk",
    "верстальщик": "верстальщик",
    "1С разработчик": "1С",
    "технический писатель": "технический писатель",
    "асессор": "асессор",
    "разметчик данных": "разметчик данных",
    "подработка IT": "подработка IT",
    "фриланс программист": "фриланс",
}


def search_keywords(query: SearchQuery) -> str:
    if query.category == Category.IT:
        return _IT_SEARCH_KEYWORDS.get(query.text, query.text)
    if query.category == Category.OTHER:
        return _OTHER_SEARCH_KEYWORDS.get(query.text, query.text)
    return query.text
