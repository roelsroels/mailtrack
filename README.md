# MailTrack

[![Tests](https://github.com/roelsroels/mailtrack/actions/workflows/tests.yml/badge.svg)](https://github.com/roelsroels/mailtrack/actions/workflows/tests.yml)
[![Container security](https://github.com/roelsroels/mailtrack/actions/workflows/container-security.yml/badge.svg)](https://github.com/roelsroels/mailtrack/actions/workflows/container-security.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](pyproject.toml)

Self-hosted email image-load tracking with Apple Mail helpers, a dashboard, proxy/scanner filtering, and local approximate location maps.

**An image load does not prove that a person read a message.** Privacy fetching, image blocking, caches, security gateways and corporate networks limit what can be observed. MailTrack respects Apple Mail Privacy Protection; it does not try to bypass recipient protections.

## What it does

- Serves an uncached 1×1 GIF or PNG for registered messages. Unknown IDs return the same pixel without writing events.
- Records request classifications, estimated counted reads, sender exclusions, prefetches and duplicates.
- Never counts Apple privacy fetches, recognized scanners/bots, Defender classifications or ambiguous requests. Google image-proxy loads can count after the prefetch window, with unreliable timing and repeat visibility.
- Shows per-message details and approximate regional maps for counted fetches with coordinates. Maps and optional GeoIP lookups run locally; no recipient IP or coordinate is submitted to an external map/lookup service. Proxy locations may be provider locations rather than recipient locations.
- Includes a central dashboard, optional Gmail browser extension, and Mac clipboard helpers with an image-load disclosure.

## Run with Docker

```sh
mkdir -p geoip
cp .env.example .env
# Generate a key with: openssl rand -hex 32
# Put it in .env as SET_API_KEY=...
docker compose up -d --build
curl http://127.0.0.1:8091/health
```

The production image runs as UID/GID 10001, with a read-only root filesystem, all capabilities dropped, no-new-privileges, bounded resources and localhost-only publishing. A named volume stores SQLite. The repository excludes databases, credentials, actual messages, logs, backups and private deployment overrides.

**Publish only the pixel route.** Management APIs and dashboards contain sensitive information. Use the [NGINX example](deploy/nginx.conf.example) with your own hostname, certificates and trusted management subnet. Keep port 8091 bound to loopback. `SET_TRUST_PROXY_HEADERS=true` is appropriate only behind a trusted proxy that overwrites incoming forwarding headers. The example uses a documentation-only subnet that must be replaced.

See [deployment and maintenance](docs/deployment.md), [configuration](docs/configuration.md), [Mac setup](mac/README.md) and [privacy/security](SECURITY.md).

`/robots.txt` asks all compliant crawlers to avoid the entire site (`User-agent: *`, `Disallow: /`). This is advisory; authentication, network restrictions and rate limits provide access protection.

## Register a message

```sh
curl -X POST http://127.0.0.1:8091/messages \
  -H "X-API-Key: $SET_API_KEY" -H 'Content-Type: application/json' \
  -d '{"recipient":"recipient@example.com","subject":"Example message"}'
```

Embed the returned ID using your **public HTTPS origin**:

```html
<span>This message includes an image-load receipt.</span>
<img src="https://tracker.example.com/pixel/TRACKING_ID.gif" width="1" height="1" alt="">
```

Registration time is used as `sent_at` unless supplied explicitly; pasting/rendering the image during composition can retrieve it before sending. Reading a draft's MIME or querying dashboard statistics does not fetch the pixel. Never test a real message by opening its pixel directly: that can create a synthetic counted load.

The API exposes `POST /messages`, `GET /stats`, `GET /stats/{id}`, `GET /dashboard/{id}`, `GET /pixel/{id}.gif` (or `.png`) and `GET /health`. Stats APIs require the configured API key. The HTML detail page relies on the reverse proxy's management access restrictions. The central dashboard is a static file served by NGINX; its LAN-only data route injects the API key from an untracked server file.

## Local location maps

With uv installed, run `uv run --extra geoip python scripts/download_geoip.py` to install the current free DB-IP City Lite database under ignored `geoip/`, then set `SET_GEOIP_DB_PATH=/geoip/city.mmdb` in `.env` and restart the service. Review the [DB-IP license](https://db-ip.com/db/download/ip-to-city-lite); required attribution appears on map pages. Refresh the monthly snapshot regularly. GeoIP data is not included in the repository or image.

The offline basemap is packaged with source attribution in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Missing coordinates and messages without counted loads show an explicit empty state.

## Development and checks

```sh
uv sync --frozen --extra geoip
uv run ruff check .
uv run pytest -q
npm test --prefix extension
```

CI runs Python tests/lint and extension tests. Container security builds the same production Dockerfile and scans OS and language packages for fixable HIGH/CRITICAL vulnerabilities on main pushes, pull requests, weekly and manual dispatch. Workflows use immutable action pins, read-only permissions and runtime limits. A passing scan on GitHub does **not** update a running deployment; rebuild/recreate the hosted container to apply dependency or OS fixes.

## Origin

Derived from [CommunityPokeOrg/smart-email-tracker](https://github.com/CommunityPokeOrg/smart-email-tracker), MIT licensed, source snapshot `5065bb1015c3db56190b1580c4c9e101f6f5ec15`. This repository adds deployment hardening, corrected privacy/counting behavior, current relay data, Mac helpers, the central dashboard and local maps. The original copyright/license is retained. The browser extension is included from upstream; its automated library tests do not establish end-to-end Gmail compatibility.
