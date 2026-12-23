from tests.conftest import create_message, open_pixel

GOOGLE_UA = "Mozilla/5.0 (Windows NT 5.1; rv:11.0) Gecko Firefox/11.0 (via ggpht.com GoogleImageProxy)"
FIREFOX_UA = "Mozilla/5.0 (X11; Linux x86_64; rv:126.0) Gecko/20100101 Firefox/126.0"


def _stats(client, tid):
    return client.get(f"/stats/{tid}").json()


def test_same_fingerprint_twice_within_window_is_repeat(client):
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid)
    client.clock.advance(30)
    open_pixel(client, tid)  # same ip + ua + lang -> same fingerprint
    s = _stats(client, tid)
    assert s["distinct_reads"] == 1
    assert s["repeat_views"] == 1
    assert s["events"][1]["is_duplicate"] is True
    assert s["events"][1]["counted"] is False


def test_different_user_agent_is_distinct(client):
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid)
    client.clock.advance(30)
    open_pixel(client, tid, ua=FIREFOX_UA, ip="203.0.113.99")
    s = _stats(client, tid)
    assert s["distinct_reads"] == 2
    assert s["repeat_views"] == 0


def test_same_fingerprint_after_window_is_distinct(client):
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid)
    client.clock.advance(301)  # > dedupe_window_seconds=300
    open_pixel(client, tid)
    s = _stats(client, tid)
    assert s["distinct_reads"] == 2
    assert s["repeat_views"] == 0


def test_google_proxy_repeat_counts_as_proxy_refresh(client):
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid, ua=GOOGLE_UA, ip="74.125.1.1")
    client.clock.advance(60)
    open_pixel(client, tid, ua=GOOGLE_UA, ip="74.125.1.1")
    s = _stats(client, tid)
    assert s["distinct_reads"] == 1
    assert s["repeat_views"] == 1
    assert s["proxy_refreshes"] == 1


def test_human_repeat_is_not_proxy_refresh(client):
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid)
    client.clock.advance(60)
    open_pixel(client, tid)
    s = _stats(client, tid)
    assert s["repeat_views"] == 1
    assert s["proxy_refreshes"] == 0
