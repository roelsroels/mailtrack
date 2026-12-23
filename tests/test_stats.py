from tests.conftest import create_message, make_app, open_pixel

GOOGLE_UA = "Mozilla/5.0 (Windows NT 5.1; rv:11.0) Gecko Firefox/11.0 (via ggpht.com GoogleImageProxy)"


def _stats(client, tid):
    return client.get(f"/stats/{tid}").json()


def test_stats_shape(client):
    tid = create_message(client, recipient="recipient@example.com", subject="hi")
    client.clock.advance(60)
    open_pixel(client, tid)
    s = _stats(client, tid)
    for key in (
        "tracking_id",
        "sent_at",
        "total_requests",
        "distinct_reads",
        "repeat_views",
        "sender_views",
        "proxy_refreshes",
        "prefetch_ignored",
        "first_read_at",
        "last_read_at",
        "by_classification",
        "events",
    ):
        assert key in s
    assert s["tracking_id"] == tid
    assert s["total_requests"] == 1
    assert s["distinct_reads"] == 1
    e = s["events"][0]
    for key in (
        "occurred_at",
        "ip",
        "user_agent",
        "classification",
        "reason",
        "confidence",
        "geo",
        "is_prefetch",
        "is_sender",
        "is_duplicate",
        "counted",
    ):
        assert key in e
    assert e["counted"] is True


def test_by_classification_counts(client):
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid, ua=GOOGLE_UA, ip="74.125.1.1")
    client.clock.advance(5)
    open_pixel(client, tid)  # human, different fp
    s = _stats(client, tid)
    assert s["by_classification"] == {"google_image_proxy": 1, "human": 1}
    assert s["distinct_reads"] == 2


def test_stats_unknown_404(client):
    assert client.get("/stats/nope").status_code == 404


def test_api_key_required_when_set():
    client = make_app(api_key="secret")
    tid = client.post("/messages", json={}, headers={"X-API-Key": "secret"}).json()["tracking_id"]
    # unauthenticated
    assert client.post("/messages", json={}).status_code == 401
    assert client.get(f"/stats/{tid}").status_code == 401
    assert client.get("/stats").status_code == 401
    # pixel and health stay open
    assert client.get("/health").status_code == 200
    assert client.get(f"/pixel/{tid}.png").status_code == 200
    # authenticated
    r = client.get(f"/stats/{tid}", headers={"X-API-Key": "secret"})
    assert r.status_code == 200


def test_pixel_no_auth_even_with_api_key():
    client = make_app(api_key="secret")
    r = client.post("/messages", json={}, headers={"X-API-Key": "secret"})
    tid = r.json()["tracking_id"]
    assert client.get(f"/pixel/{tid}.gif").status_code == 200


def test_stats_list_endpoint(client):
    t1 = create_message(client, subject="one")
    t2 = create_message(client, subject="two")
    client.clock.advance(60)
    open_pixel(client, t1)
    r = client.get("/stats")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    ids = {i["tracking_id"] for i in body["items"]}
    assert ids == {t1, t2}
    first = next(i for i in body["items"] if i["tracking_id"] == t1)
    assert first["distinct_reads"] == 1
    assert "events" not in first


def test_stats_list_pagination(client):
    for _ in range(3):
        create_message(client)
    r = client.get("/stats?limit=2&offset=0").json()
    assert len(r["items"]) == 2 and r["total"] == 3
    r2 = client.get("/stats?limit=2&offset=2").json()
    assert len(r2["items"]) == 1


def test_stats_list_reports_filtered_privacy_fetch(client):
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid, ua="Mozilla/5.0", ip="2606:54c0::1")
    item = client.get("/stats").json()["items"][0]
    assert item["tracking_id"] == tid
    assert item["total_requests"] == 1
    assert item["distinct_reads"] == 0
    assert item["ignored_requests"] == 1
    assert item["requests_by_classification"] == {"apple_mpp": 1}
    assert "Apple privacy fetches" in client.get(f"/dashboard/{tid}").text


def test_dashboard_renders(client):
    tid = create_message(client, subject="dash")
    client.clock.advance(60)
    open_pixel(client, tid)
    r = client.get(f"/dashboard/{tid}")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert tid in r.text
    assert "Distinct reads" in r.text


def test_dashboard_unknown_404(client):
    assert client.get("/dashboard/nope").status_code == 404


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_message_created_with_explicit_tracking_id(client):
    tid = create_message(client, tracking_id="custom123")
    assert tid == "custom123"


def test_duplicate_tracking_id_conflict(client):
    create_message(client, tracking_id="dup")
    r = client.post("/messages", json={"tracking_id": "dup"})
    assert r.status_code == 409


def test_first_last_read_at(client):
    tid = create_message(client)
    s0 = _stats(client, tid)
    assert s0["first_read_at"] is None and s0["last_read_at"] is None
    client.clock.advance(60)
    open_pixel(client, tid)
    client.clock.advance(30)
    open_pixel(client, tid, ip="203.0.113.20")
    s = _stats(client, tid)
    assert s["first_read_at"] != s["last_read_at"]
