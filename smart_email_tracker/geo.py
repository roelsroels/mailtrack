"""GeoIP lookups.

Uses a MaxMind GeoLite2-City mmdb when ``SET_GEOIP_DB_PATH`` is set and the
optional ``geoip2`` dependency is installed (``pip install .[geoip]``).
Otherwise falls back to CDN edge headers (``CF-IPCountry`` /
``X-Country-Code``) when present, else ``None``.
"""

from collections.abc import Mapping
from dataclasses import dataclass

try:
    import geoip2.database
except ImportError:  # pragma: no cover - optional dependency
    geoip2 = None  # type: ignore[assignment]


@dataclass(frozen=True)
class GeoInfo:
    country: str | None = None
    region: str | None = None
    city: str | None = None
    lat: float | None = None
    lon: float | None = None


class GeoResolver:
    """Reusable resolver holding an optional mmdb reader."""

    def __init__(self, db_path: str | None = None):
        self._reader = None
        if db_path:
            if geoip2 is None:
                raise RuntimeError(
                    "SET_GEOIP_DB_PATH requires the 'geoip2' package (install the 'geoip' extra)"
                )
            self._reader = geoip2.database.Reader(db_path)

    def lookup(self, ip: str, headers: Mapping[str, str]) -> GeoInfo | None:
        if self._reader is not None and ip:
            try:
                r = self._reader.city(ip)
                return GeoInfo(
                    country=r.country.iso_code,
                    region=(r.subdivisions.most_specific.iso_code if r.subdivisions else None),
                    city=r.city.name,
                    lat=r.location.latitude,
                    lon=r.location.longitude,
                )
            except Exception:
                pass  # fall through to header fallback
        country = headers.get("cf-ipcountry") or headers.get("x-country-code")
        if country:
            return GeoInfo(country=country.upper())
        return None

    def close(self) -> None:
        if self._reader is not None:
            self._reader.close()


def lookup(ip: str, headers: Mapping[str, str], db_path: str | None = None) -> GeoInfo | None:
    """One-shot lookup (opens a fresh reader per call when db_path is set)."""
    resolver = GeoResolver(db_path)
    try:
        return resolver.lookup(ip, headers)
    finally:
        resolver.close()
