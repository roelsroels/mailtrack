"""FastAPI application factory and endpoints."""

import html
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Request, Response, Security
from fastapi.exceptions import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .config import Settings
from .geo import GeoResolver
from .location_map import location_maps
from .models import Base, Message
from .pixel import NO_CACHE_HEADERS, PIXEL_BYTES, PIXEL_MEDIA_TYPES
from .service import record_open, stats_for

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def _client_ip(request: Request, settings: Settings) -> str:
    if settings.trust_proxy_headers:
        xff = request.headers.get("x-forwarded-for")
        if xff:
            return xff.split(",")[0].strip()
    return request.client.host if request.client else ""


class MessageIn(BaseModel):
    tracking_id: str | None = None
    recipient: str | None = None
    subject: str | None = None
    sent_at: datetime | None = None
    metadata: dict[str, Any] | None = Field(default=None)


class MessageOut(BaseModel):
    tracking_id: str
    pixel_url: str


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="smart-email-tracker")

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET"],
            allow_headers=["X-API-Key"],
        )

    connect_args = {}
    engine_kwargs: dict[str, Any] = {}
    if settings.database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        if settings.database_url in ("sqlite://", "sqlite:///:memory:"):
            engine_kwargs["poolclass"] = StaticPool
    engine = create_engine(settings.database_url, connect_args=connect_args, **engine_kwargs)
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.clock: Callable[[], datetime] = lambda: datetime.now(UTC)
    try:
        app.state.geo_resolver = GeoResolver(settings.geoip_db_path)
    except RuntimeError:
        app.state.geo_resolver = None

    def get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    async def require_api_key(key: str | None = Security(_api_key_header)):
        if settings.api_key is not None and key != settings.api_key:
            raise HTTPException(status_code=401, detail="invalid or missing API key")

    @app.get("/robots.txt", include_in_schema=False)
    def robots():
        return Response(
            content=Path(__file__).with_name("robots.txt").read_text(),
            media_type="text/plain",
        )

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/messages", response_model=MessageOut, dependencies=[Depends(require_api_key)])
    def create_message(body: MessageIn, request: Request, db: Session = Depends(get_db)):
        tracking_id = body.tracking_id or uuid.uuid4().hex
        if db.get(Message, tracking_id) is not None:
            raise HTTPException(status_code=409, detail="tracking_id already exists")
        sent_at = body.sent_at or app.state.clock()
        if sent_at.tzinfo is not None:
            sent_at = sent_at.astimezone(UTC).replace(tzinfo=None)
        message = Message(
            tracking_id=tracking_id,
            sent_at=sent_at,
            recipient=body.recipient,
            subject=body.subject,
            metadata_=body.metadata,
        )
        db.add(message)
        db.commit()
        base = str(request.base_url).rstrip("/")
        return MessageOut(
            tracking_id=tracking_id,
            pixel_url=f"{base}/pixel/{tracking_id}.{settings.pixel_format}",
        )

    @app.get("/pixel/{tracking_id}.{ext}")
    def pixel(tracking_id: str, ext: str, request: Request, db: Session = Depends(get_db)):
        if ext not in ("gif", "png"):
            raise HTTPException(status_code=404, detail="unknown pixel format")
        record_open(
            db,
            settings,
            tracking_id,
            dict(request.headers),
            _client_ip(request, settings),
            now=app.state.clock(),
            geo_resolver=app.state.geo_resolver,
        )
        fmt = settings.pixel_format  # extension in path is cosmetic
        return Response(
            content=PIXEL_BYTES[fmt],
            media_type=PIXEL_MEDIA_TYPES[fmt],
            headers=NO_CACHE_HEADERS,
        )

    @app.get("/stats/{tracking_id}", dependencies=[Depends(require_api_key)])
    def stats(tracking_id: str, db: Session = Depends(get_db)):
        result = stats_for(db, tracking_id)
        if result is None:
            raise HTTPException(status_code=404, detail="unknown tracking_id")
        return result

    @app.get("/stats", dependencies=[Depends(require_api_key)])
    def stats_list(limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
        limit = max(1, min(limit, 500))
        messages = list(
            db.scalars(select(Message).order_by(Message.created_at.desc()).limit(limit).offset(offset))
        )
        total = db.scalar(select(func.count()).select_from(Message))
        items = []
        for m in messages:
            s = stats_for(db, m.tracking_id)
            items.append(
                {
                    "tracking_id": m.tracking_id,
                    "recipient": m.recipient,
                    "subject": m.subject,
                    "sent_at": m.sent_at,
                    "total_requests": s["total_requests"],
                    "distinct_reads": s["distinct_reads"],
                    "repeat_views": s["repeat_views"],
                    "sender_views": s["sender_views"],
                    "proxy_refreshes": s["proxy_refreshes"],
                    "prefetch_ignored": s["prefetch_ignored"],
                    "ignored_requests": s["ignored_requests"],
                    "requests_by_classification": s["requests_by_classification"],
                    "first_read_at": s["first_read_at"],
                    "last_read_at": s["last_read_at"],
                }
            )
        return {"total": total, "limit": limit, "offset": offset, "items": items}

    @app.get("/dashboard/{tracking_id}")
    def dashboard(tracking_id: str, db: Session = Depends(get_db)):
        result = stats_for(db, tracking_id)
        if result is None:
            raise HTTPException(status_code=404, detail="unknown tracking_id")
        rows = "".join(
            "<tr>"
            f"<td>{html.escape(str(e['occurred_at']))}</td>"
            f"<td>{html.escape(str(e['ip']))}</td>"
            f"<td>{html.escape(str(e['classification']))}</td>"
            f"<td>{html.escape(str(e['reason']))}</td>"
            f"<td>{'yes' if e['counted'] else 'no'}</td>"
            f"<td>{html.escape(str(e['user_agent']))[:80]}</td>"
            "</tr>"
            for e in result["events"]
        )
        body = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Opens {html.escape(tracking_id)}</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem}}
table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:4px 8px;text-align:left}}
.stat{{display:inline-block;margin-right:2rem}}</style></head><body>
<h1>Open tracking: {html.escape(tracking_id)}</h1>
<div>
<span class="stat"><b>Distinct reads:</b> {result["distinct_reads"]}</span>
<span class="stat"><b>Repeat views:</b> {result["repeat_views"]}</span>
<span class="stat"><b>Sender views:</b> {result["sender_views"]}</span>
<span class="stat"><b>Proxy refreshes:</b> {result["proxy_refreshes"]}</span>
<span class="stat"><b>Prefetch ignored:</b> {result["prefetch_ignored"]}</span>
<span class="stat"><b>Ignored requests:</b> {result["ignored_requests"]}</span>
<span class="stat"><b>Total requests:</b> {result["total_requests"]}</span>
</div>
<p>Sent at: {html.escape(str(result["sent_at"]))} &middot;
First read: {html.escape(str(result["first_read_at"]))} &middot;
Last read: {html.escape(str(result["last_read_at"]))}</p>
<p>By classification: {html.escape(str(result["by_classification"]))}</p>
<p>All requests by classification: {html.escape(str(result["requests_by_classification"]))}</p>
<p><em>Open counts are estimates — see README for known limitations.</em></p>
<p>Apple privacy fetches, scanners and ambiguous requests are never counted as reads.
Google image proxy fetches may be cached; repeat opens and timing cannot be guaranteed.</p>
{location_maps(result["events"])}
<table><tr><th>Time</th><th>IP</th><th>Classification</th><th>Reason</th><th>Counted</th><th>User-Agent</th></tr>
{rows}</table>
</body></html>"""
        return Response(content=body, media_type="text/html")

    return app
