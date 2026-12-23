from tests.conftest import make_app


def test_cors_header_for_configured_origin():
    client = make_app(cors_origins=["https://mail-client.example.com"])
    r = client.get("/health", headers={"Origin": "https://mail-client.example.com"})
    assert r.headers["access-control-allow-origin"] == "https://mail-client.example.com"


def test_cors_preflight_allows_get_and_api_key_header():
    client = make_app(cors_origins=["https://mail-client.example.com"])
    r = client.options(
        "/stats/x",
        headers={
            "Origin": "https://mail-client.example.com",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-API-Key",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "https://mail-client.example.com"


def test_no_cors_headers_when_not_configured():
    client = make_app()
    r = client.get("/health", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in r.headers
