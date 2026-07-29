from __future__ import annotations

import asyncio
import csv
import gzip
import io
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from starlette.middleware.gzip import GZipMiddleware

from app.aggregator import refresh
from app.models import RefreshResponse, Vacancy, VacancyListResponse
from app.scheduler import run_daily_refresh
from app.store import Store, paginate

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("jobhub")

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
# ponytail: this host stalls TCP responses >~16KB (tcp_wmem default=16384).
# Serve gzip so payloads stay under the ceiling. Upgrade: fix tcp_wmem / docker-proxy.
_MAX_TCP = 16000
_STATIC_CACHE: dict[str, tuple[bytes, str]] = {}
_GZIP_CACHE: dict[str, bytes] = {}
_MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript",
    ".css": "text/css",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".png": "image/png",
    ".woff2": "font/woff2",
}


def _static_bytes(rel: str) -> tuple[bytes, str]:
    if rel in _STATIC_CACHE:
        return _STATIC_CACHE[rel]
    path = (STATIC_DIR / rel).resolve()
    if not str(path).startswith(str(STATIC_DIR.resolve())) or not path.is_file():
        raise HTTPException(404)
    data = path.read_bytes()
    media = _MIME.get(path.suffix.lower(), "application/octet-stream")
    _STATIC_CACHE[rel] = (data, media)
    return data, media


def _static_response(rel: str, accept_encoding: str) -> Response:
    data, media = _static_bytes(rel)
    headers = {"Cache-Control": "public, max-age=3600"}
    wants_gzip = "gzip" in accept_encoding
    if wants_gzip and len(data) > 500:
        gz = _GZIP_CACHE.get(rel)
        if gz is None:
            gz = gzip.compress(data, 9)
            _GZIP_CACHE[rel] = gz
        if len(gz) <= _MAX_TCP and len(gz) < len(data):
            headers["Content-Encoding"] = "gzip"
            headers["Vary"] = "Accept-Encoding"
            return Response(content=gz, media_type=media, headers=headers)
    if len(data) > _MAX_TCP:
        log.warning("static %s is %s bytes (> %s) — may hang on this host", rel, len(data), _MAX_TCP)
    return Response(content=data, media_type=media, headers=headers)


@asynccontextmanager
async def lifespan(app: FastAPI):
    store = Store()
    app.state.store = store
    stop = asyncio.Event()
    task = asyncio.create_task(run_daily_refresh(store, stop))
    try:
        yield
    finally:
        stop.set()
        await task
        await store.close()


app = FastAPI(title="JobHub", version="0.1.0", lifespan=lifespan)
# GZip last-added = outermost: compress JSON/API under the 16KB TCP ceiling.
app.add_middleware(GZipMiddleware, minimum_size=500, compresslevel=6)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {"ok": True}


@app.get("/api/vacancies", response_model=VacancyListResponse)
async def list_vacancies(
    category: str = Query("all", pattern="^(all|it|other)$"),
    source: str = Query(
        "all",
        pattern="^(all|hh|habr|trudvsem|superjob|geekjob|rabota)$",
    ),
    q: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
):
    store: Store = app.state.store
    items, cached_at, errors = await store.list(category=category, source=source, q=q)
    page_items, total, pages = paginate(items, page, page_size)
    return VacancyListResponse(
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
        cached_at=cached_at,
        sources=errors,
    )


def _vacancies_csv(items: list[Vacancy]) -> bytes:
    buf = io.StringIO()
    # UTF-8 BOM so Excel opens Cyrillic correctly.
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "source",
            "category",
            "title",
            "company",
            "city",
            "work_format",
            "salary",
            "experience",
            "published_at",
            "query",
            "url",
        ]
    )
    for v in items:
        writer.writerow(
            [
                v.id,
                v.source.value,
                v.category.value,
                v.title,
                v.company or "",
                v.city or "",
                v.work_format.value,
                v.salary or "",
                v.experience or "",
                v.published_at or "",
                v.query or "",
                v.url,
            ]
        )
    return buf.getvalue().encode("utf-8")


@app.get("/api/vacancies.csv")
async def export_vacancies_csv(
    category: str = Query("all", pattern="^(all|it|other)$"),
    source: str = Query(
        "all",
        pattern="^(all|hh|habr|trudvsem|superjob|geekjob|rabota)$",
    ),
    q: str | None = None,
):
    store: Store = app.state.store
    items, _, _ = await store.list(category=category, source=source, q=q)
    data = _vacancies_csv(items)
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="jobhub-vacancies.csv"'},
    )


@app.post("/api/refresh", response_model=RefreshResponse)
async def refresh_vacancies():
    store: Store = app.state.store
    log.info("manual refresh started")
    result = await refresh(store)
    log.info("manual refresh done: %s", result.model_dump())
    return result


if STATIC_DIR.is_dir():

    @app.get("/", include_in_schema=False)
    async def spa_index(request: Request):
        return _static_response("index.html", request.headers.get("accept-encoding", ""))

    @app.get("/favicon.svg", include_in_schema=False)
    async def favicon(request: Request):
        return _static_response("favicon.svg", request.headers.get("accept-encoding", ""))

    @app.get("/assets/{path:path}", include_in_schema=False)
    async def spa_assets(path: str, request: Request):
        return _static_response(f"assets/{path}", request.headers.get("accept-encoding", ""))
