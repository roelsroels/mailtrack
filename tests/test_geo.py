from smart_email_tracker.geo import GeoResolver, lookup
from tests.conftest import create_message, open_pixel


def test_header_fallback_cf_ipcountry():
    geo = lookup("203.0.113.1", {"cf-ipcountry": "de"})
    assert geo is not None
    assert geo.country == "DE"
    assert geo.city is None


def test_header_fallback_x_country_code():
    geo = lookup("203.0.113.1", {"x-country-code": "fr"})
    assert geo is not None
    assert geo.country == "FR"


def test_no_headers_returns_none():
    assert lookup("203.0.113.1", {}) is None


def test_resolver_without_db_uses_headers():
    r = GeoResolver(None)
    assert r.lookup("203.0.113.1", {"cf-ipcountry": "JP"}).country == "JP"


def test_event_records_geo_from_header(client):
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid, headers={"cf-ipcountry": "BR"})
    s = client.get(f"/stats/{tid}").json()
    geo = s["events"][0]["geo"]
    assert geo is not None
    assert geo["country"] == "BR"
