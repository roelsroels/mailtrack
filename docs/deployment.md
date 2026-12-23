# Deployment and maintenance

## Reverse proxy

The example is intentionally restrictive: only GET requests to 32-character hexadecimal GIF pixel paths are public. The example uses GIF, the default body format. Adapt the strict path expression explicitly if choosing PNG.

1. Point your public hostname at the host and provision its TLS certificate.
2. Install `deploy/nginx-rate-limits.conf` in NGINX's `http` context.
3. Adapt `deploy/nginx.conf.example`: hostname, certificate paths, and the documentation-only `192.0.2.0/24` management CIDR must be replaced with your trusted subnet. Do not remove the management access restrictions to make remote dashboards work; use your trusted network or VPN.
4. Install `deploy/dashboard.html` at `/var/www/mailtrack/dashboard.html` and `smart_email_tracker/robots.txt` at `/var/www/mailtrack/robots.txt`.
5. Create `/etc/nginx/mailtrack-dashboard-key.conf` privately, containing `proxy_set_header X-API-Key "YOUR_ACTUAL_KEY";`. Restrict it to root (mode 0600). Do not commit it. The central page needs this server-side injection; the browser never receives the key.
6. Set `SET_TRUST_PROXY_HEADERS=true` in the service's private `.env` only when this trusted proxy overwrites forwarding headers and direct client access to the application port is prevented.
7. Run `nginx -t`, reload NGINX, and verify both public pixel delivery and denial of management access from an untrusted network.

The pixel route keeps a small header allowlist: Accept, Accept-Language, Referer, Via and User-Agent plus server-generated identity headers. It strips credentials/body, preserves rate limits and uses no proxy cache. API authentication complements LAN restrictions. HTTP redirects to HTTPS. Only trust forwarding/CDN geolocation headers from a proxy under your control.

## Data and backups

Compose uses the `mailtrack-data` named volume. It does not import any existing database. To reuse an existing bind-mounted database, create an ignored `compose.override.yaml` that changes the `/data` mount to your existing directory; verify the resolved Compose mounts before recreating the service. Back up the current database first and retain its original ownership (UID/GID 10001).

Use SQLite's backup API rather than copying an actively written file blindly:

```python
import sqlite3

source = sqlite3.connect("/path/to/tracker.db")
backup = sqlite3.connect("/private/backup/tracker.db")
source.backup(backup)
backup.close()
source.close()
```

Backups contain recipients, subjects, request IPs and tracking history. Keep them private. Restore only deliberately: replacing the database discards newer events. For an application rollback, prefer restoring the prior image/Compose configuration while preserving the database.

## Updating

```sh
git pull --ff-only
# Review changes, dependency updates, and successful GitHub checks.
docker compose build --pull
docker compose up -d
```

Do not assume a repository commit or passing vulnerability scan updates the running service. Rebuild and recreate to apply patches. Keep the prior image and a database backup until validation passes. The Dockerfile pins its base image digest; update that digest deliberately, retain `apk upgrade`, and rerun tests and the container scan. `requirements.lock` is the hashed runtime dependency export; after editing dependencies run `uv lock` and `uv export --frozen --extra geoip --no-dev --no-emit-project --no-header -o requirements.lock` and commit both lockfiles.

Apple relay data is a packaged snapshot; refresh with `python scripts/refresh_apple_relays.py`, inspect the data/provenance diff, run checks, then rebuild. A stale snapshot can leave newer privacy relay fetches ambiguous; these remain uncounted. No per-request network lookup is performed.

Optional GeoIP data is downloaded into ignored `geoip/`. Refresh with `uv run --extra geoip python scripts/download_geoip.py --expected-sha1 PUBLISHED_UNCOMPRESSED_MMDB_SHA1`, using the publisher's checksum for the selected monthly MMDB release. Set `SET_GEOIP_DB_PATH=/geoip/city.mmdb`; recreate the service after replacing the file so the reader reopens it. Review DB-IP's license and attribution requirements. Neither the database nor any credentials belong in Git.

## Limits and diagnosis

Proxy/shared-egress locations cannot identify a person's actual position. Existing stored events without coordinates show no map unless explicitly enriched locally; future counted events use the configured database. Maps do not alter counted reads.

To diagnose missing reads, compare the received `.eml` HTML, request events, proxy filtering and client/network errors. A missing backend event may be a client block, cached proxy response, DNS/TLS failure or edge rejection; it does not prove a classifier defect. Browser `ERR_FAILED` and an installed blocker alone do not identify the cause. Do not disable recipient protections or broaden CORS/allowed methods without relevant evidence.

Keep any diagnostic HTTP logging narrowly scoped and temporary. Do not record API keys, cookies or complete browser HAR files. Never open a live pixel URL merely to check statistics: it can add a synthetic load.

The runtime image removes pip and ensurepip after installing the locked dependencies. Packaging/bootstrap tools are needed only during the image build, not by the service; removing the complete tools also removes their vendored components and manifests. Dependency updates are performed by rebuilding the image rather than installing into a running container.
