from tests.conftest import create_message, make_app, open_pixel

GOOGLE_UA = "Mozilla/5.0 (Windows NT 5.1; rv:11.0) Gecko Firefox/11.0 (via ggpht.com GoogleImageProxy)"


def test_google_proxy_3s_after_send_is_prefetch(client):
    tid = create_message(client)
    client.clock.advance(3)
    open_pixel(client, tid, ua=GOOGLE_UA)
    s = client.get(f"/stats/{tid}").json()
    assert s["prefetch_ignored"] == 1
    assert s["distinct_reads"] == 0
    assert s["events"][0]["is_prefetch"] is True


def test_google_proxy_60s_after_send_is_counted(client):
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid, ua=GOOGLE_UA)
    s = client.get(f"/stats/{tid}").json()
    assert s["prefetch_ignored"] == 0
    assert s["distinct_reads"] == 1
    assert s["by_classification"]["google_image_proxy"] == 1


def test_human_3s_after_send_counted_by_default(client):
    tid = create_message(client)
    client.clock.advance(3)
    open_pixel(client, tid)
    s = client.get(f"/stats/{tid}").json()
    assert s["distinct_reads"] == 1
    assert s["prefetch_ignored"] == 0


def test_human_3s_after_send_ignored_with_flag():
    client = make_app(treat_early_human_opens_as_prefetch=True)
    tid = create_message(client)
    client.clock.advance(3)
    open_pixel(client, tid)
    s = client.get(f"/stats/{tid}").json()
    assert s["distinct_reads"] == 0
    assert s["prefetch_ignored"] == 1


def test_human_after_window_not_prefetch(client):
    tid = create_message(client)
    client.clock.advance(11)
    open_pixel(client, tid)
    s = client.get(f"/stats/{tid}").json()
    assert s["events"][0]["is_prefetch"] is False
    assert s["distinct_reads"] == 1
