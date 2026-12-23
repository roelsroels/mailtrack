"""Core open-recording pipeline.

Order of operations for each pixel request:

1. Unknown tracking_id -> serve the pixel without writing an event. We never
   reveal whether an ID exists or let arbitrary IDs grow the event database.
2. Sender exclusion (self-open filtering).
3. Classification (proxy / scanner / human heuristics).
4. Prefetch heuristic — non-human classifications inside the prefetch
   window after ``sent_at`` are automated fetches, not reads.
5. Read eligibility — only human and Google image-proxy classifications can
   count. MPP, scanners, bots and ambiguous requests never establish a read,
   regardless of how long after registration they arrive.
6. Dedupe — a counted event from the same fingerprint inside the dedupe
   window is a repeat view, not a distinct read.
"""

import ipaddress
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .classification import Classification, classify
from .config import Settings
from .fingerprint import fingerprint
from .geo import GeoInfo, GeoResolver
from .models import Message, OpenEvent


def _now() -> datetime:
    return datetime.now(UTC)


def _lower_headers(headers: Mapping[str, str]) -> dict[str, str]:
    return {k.lower(): v for k, v in headers.items()}


def _sender_excluded(
    ip: str,
    ua: str,
    fp: str,
    settings: Settings,
) -> str | None:
    """Return the exclusion reason if the request looks like the sender."""
    for raw in settings.excluded_sender_ips:
        try:
            if "/" in raw:
                if ipaddress.ip_address(ip) in ipaddress.ip_network(raw, strict=False):
                    return f"sender_ip_cidr:{raw}"
            elif ip == raw:
                return f"sender_ip:{raw}"
        except ValueError:
            continue
    ua_l = ua.lower()
    for marker in settings.excluded_sender_user_agents:
        if marker.lower() in ua_l:
            return f"sender_user_agent:{marker}"
    if fp in settings.excluded_sender_fingerprints:
        return "sender_fingerprint"
    return None


def record_open(
    db: Session,
    settings: Settings,
    tracking_id: str,
    request_headers: Mapping[str, str],
    client_ip: str,
    now: datetime | None = None,
    geo_resolver: GeoResolver | None = None,
) -> OpenEvent | None:
    """Record a pixel request for a registered message."""
    # Normalize to naive UTC so comparisons with SQLite-stored datetimes work.
    now = now or _now()
    if now.tzinfo is not None:
        now = now.astimezone(UTC).replace(tzinfo=None)
    headers = _lower_headers(request_headers)
    ua = headers.get("user-agent", "")
    fp = fingerprint(client_ip, ua, headers.get("accept-language", ""))

    message = db.get(Message, tracking_id)

    # (1) Ignore unknown tracking IDs, preserving the deployed abuse protection.
    if message is None:
        return None

    # (2) Sender exclusion.
    exclusion = _sender_excluded(client_ip, ua, fp, settings)
    is_sender = exclusion is not None

    # (3) Classification.
    cls: Classification = classify(headers, client_ip, tuple(settings.extra_bot_user_agents))
    if is_sender:
        cls = Classification(cls.kind, exclusion, cls.confidence)

    # Geo.
    geo: GeoInfo | None = None
    try:
        resolver = geo_resolver or GeoResolver(settings.geoip_db_path)
        geo = resolver.lookup(client_ip, headers)
    except RuntimeError:
        geo = None

    # (4) Prefetch heuristic: automated fetches racing the send are not reads.
    sent = message.sent_at
    if sent.tzinfo is not None:
        sent = sent.astimezone(UTC).replace(tzinfo=None)
    age = (now - sent).total_seconds()
    in_prefetch_window = age <= settings.prefetch_window_seconds
    is_prefetch = in_prefetch_window and (cls.kind != "human" or settings.treat_early_human_opens_as_prefetch)

    # (5) A delayed privacy prefetch or scanner fetch is still not a read.
    eligible_read = cls.kind in {"human", "google_image_proxy"}

    # (6) Dedupe: last counted event for same tracking id + fingerprint.
    cutoff = now - timedelta(seconds=settings.dedupe_window_seconds)
    last_counted = db.scalar(
        select(OpenEvent.occurred_at)
        .where(
            OpenEvent.tracking_id == tracking_id,
            OpenEvent.fingerprint == fp,
            OpenEvent.counted.is_(True),
            OpenEvent.occurred_at >= cutoff,
        )
        .order_by(OpenEvent.occurred_at.desc())
        .limit(1)
    )
    is_duplicate = eligible_read and not is_sender and not is_prefetch and last_counted is not None

    counted = eligible_read and not (is_sender or is_prefetch or is_duplicate)

    event = OpenEvent(
        tracking_id=tracking_id,
        occurred_at=now,
        ip=client_ip,
        user_agent=ua,
        accept_language=headers.get("accept-language"),
        referer=headers.get("referer"),
        fingerprint=fp,
        classification=cls.kind,
        reason=cls.reason,
        confidence=cls.confidence,
        geo_country=geo.country if geo else None,
        geo_region=geo.region if geo else None,
        geo_city=geo.city if geo else None,
        geo_lat=geo.lat if geo else None,
        geo_lon=geo.lon if geo else None,
        is_prefetch=is_prefetch,
        is_sender=is_sender,
        is_duplicate=is_duplicate,
        counted=counted,
        raw_headers=headers,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def stats_for(db: Session, tracking_id: str) -> dict[str, Any] | None:
    """Aggregate stats for one tracking id; None if the message is unknown."""
    message = db.get(Message, tracking_id)
    if message is None:
        return None
    events = list(
        db.scalars(
            select(OpenEvent)
            .where(OpenEvent.tracking_id == tracking_id)
            .order_by(OpenEvent.occurred_at, OpenEvent.id)
        )
    )
    counted = [e for e in events if e.counted]
    by_classification: dict[str, int] = {}
    requests_by_classification: dict[str, int] = {}
    for e in counted:
        by_classification[e.classification] = by_classification.get(e.classification, 0) + 1
    for e in events:
        requests_by_classification[e.classification] = requests_by_classification.get(e.classification, 0) + 1

    def geo_of(e: OpenEvent) -> dict[str, Any] | None:
        if e.geo_country is None and e.geo_city is None:
            return None
        return {
            "country": e.geo_country,
            "region": e.geo_region,
            "city": e.geo_city,
            "lat": e.geo_lat,
            "lon": e.geo_lon,
        }

    return {
        "tracking_id": tracking_id,
        "sent_at": message.sent_at,
        "total_requests": len(events),
        "ignored_requests": len(events) - len(counted),
        "requests_by_classification": requests_by_classification,
        "distinct_reads": len(counted),
        "repeat_views": sum(1 for e in events if e.is_duplicate),
        "sender_views": sum(1 for e in events if e.is_sender),
        "proxy_refreshes": sum(1 for e in events if e.is_duplicate and e.classification != "human"),
        "prefetch_ignored": sum(1 for e in events if e.is_prefetch),
        "first_read_at": counted[0].occurred_at if counted else None,
        "last_read_at": counted[-1].occurred_at if counted else None,
        "by_classification": by_classification,
        "events": [
            {
                "occurred_at": e.occurred_at,
                "ip": e.ip,
                "user_agent": e.user_agent,
                "classification": e.classification,
                "reason": e.reason,
                "confidence": e.confidence,
                "geo": geo_of(e),
                "is_prefetch": e.is_prefetch,
                "is_sender": e.is_sender,
                "is_duplicate": e.is_duplicate,
                "counted": e.counted,
            }
            for e in events
        ],
    }
