from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class Category(StrEnum):
    IT = "it"
    OTHER = "other"


class SourceName(StrEnum):
    HH = "hh"
    HABR = "habr"
    TRUDVSEM = "trudvsem"
    SUPERJOB = "superjob"
    GEEKJOB = "geekjob"
    RABOTA = "rabota"


class WorkFormat(StrEnum):
    OFFICE = "office"
    REMOTE = "remote"
    HYBRID = "hybrid"
    UNKNOWN = "unknown"


class Vacancy(BaseModel):
    id: str
    source: SourceName
    category: Category
    title: str
    company: str | None = None
    url: str
    city: str | None = None
    work_format: WorkFormat = WorkFormat.UNKNOWN
    salary: str | None = None
    experience: str | None = None
    published_at: str | None = None
    query: str | None = None


class VacancyListResponse(BaseModel):
    items: list[Vacancy]
    total: int
    page: int = 1
    page_size: int = 20
    pages: int = 0
    cached_at: str | None = None
    sources: dict[str, str] = Field(default_factory=dict)


class RefreshResponse(BaseModel):
    ok: bool
    total: int
    by_source: dict[str, int]
    errors: dict[str, str] = Field(default_factory=dict)


CategoryFilter = Literal["all", "it", "other"]
SourceFilter = Literal["all", "hh", "habr", "trudvsem", "superjob", "geekjob", "rabota"]
