"""Offline approximate IP-location maps; no third-party tile requests."""

import html
import math
from pathlib import Path

_BASEMAP = Path(__file__).with_name("map_basemap.svgfrag").read_text()


def location_maps(events):
    maps = []
    for event in events:
        geo = event.get("geo") or {}
        lat, lon = geo.get("lat"), geo.get("lon")
        if not event.get("counted"):
            continue
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (lat, lon)):
            continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        label = ", ".join(str(geo[k]) for k in ("city", "region", "country") if geo.get(k))
        label = html.escape(label or "Approximate fetch location")
        left, top = max(-180, min(120, lon - 30)), max(-90, min(50, -lat - 20))
        maps.append(
            f"<article><h3>{label}</h3><p>{html.escape(str(event['occurred_at']))} UTC · "
            f"{html.escape(event['classification'])} · approximate IP location</p>"
            f'<svg role="img" aria-label="Approximate fetch location: {label}" '
            f'viewBox="{left} {top} 60 40" width="760" height="420" '
            'style="display:block;width:100%;max-width:760px;height:auto;'
            'background:#dceef5;border:1px solid #aaa">'
            f"<title>Approximate fetch location: {label}</title>{_BASEMAP}"
            f'<circle cx="{lon}" cy="{-lat}" r="0.7" fill="#d22" stroke="white" stroke-width="0.18"/>'
            "</svg></article>"
        )
    return (
        "<section><h2>Approximate image-fetch locations</h2>"
        "<p>IP locations are estimates. Proxies may show a Google or mail-provider server, "
        "rather than the recipient. Apple privacy fetches and filtered requests are excluded.</p>"
        + ("".join(maps) if maps else "<p>No counted image fetch with location data yet.</p>")
        + "<p>Map rendered locally. Basemap: Natural Earth. "
        '<a href="https://db-ip.com" rel="noreferrer">IP Geolocation by DB-IP</a>.</p></section>'
    )
