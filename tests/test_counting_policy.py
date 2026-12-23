import pytest

from tests.conftest import create_message, open_pixel


@pytest.mark.parametrize("delay", [3, 60, 3600])
@pytest.mark.parametrize(
    ("ua", "ip", "expected_classification"),
    [
        ("Mozilla/5.0", "17.1.2.3", "apple_mpp"),
        ("Proofpoint URL Scanner", "203.0.113.10", "security_scanner"),
        ("Microsoft-Defender", "203.0.113.10", "microsoft_defender"),
        ("", "203.0.113.10", "bot"),
        ("Mozilla/5.0", "203.0.113.10", "unclassified"),
    ],
)
def test_automated_or_ambiguous_requests_never_count(client, delay, ua, ip, expected_classification):
    tid = create_message(client)
    client.clock.advance(delay)
    response = open_pixel(client, tid, ua=ua, ip=ip)
    assert response.status_code == 200
    stats = client.get(f"/stats/{tid}").json()
    assert stats["total_requests"] == 1
    assert stats["ignored_requests"] == 1
    assert stats["requests_by_classification"] == {expected_classification: 1}
    assert stats["distinct_reads"] == 0
    assert stats["first_read_at"] is None
    assert stats["last_read_at"] is None
    event = stats["events"][0]
    assert event["classification"] == expected_classification
    assert event["counted"] is False
    assert event["is_duplicate"] is False


def test_delayed_repeated_mpp_fetches_remain_uncounted(client):
    tid = create_message(client)
    for delay in (60, 60, 3600):
        client.clock.advance(delay)
        open_pixel(client, tid, ua="Mozilla/5.0", ip="17.1.2.3")
    stats = client.get(f"/stats/{tid}").json()
    assert stats["total_requests"] == 3
    assert stats["ignored_requests"] == 3
    assert stats["requests_by_classification"] == {"apple_mpp": 3}
    assert stats["distinct_reads"] == 0
    assert stats["repeat_views"] == 0
    assert stats["proxy_refreshes"] == 0


def test_ignored_privacy_fetch_does_not_prevent_later_client_read(client):
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid, ua="Mozilla/5.0", ip="17.1.2.3")
    client.clock.advance(1)
    open_pixel(client, tid)
    stats = client.get(f"/stats/{tid}").json()
    assert stats["total_requests"] == 2
    assert stats["ignored_requests"] == 1
    assert stats["requests_by_classification"] == {"apple_mpp": 1, "human": 1}
    assert stats["distinct_reads"] == 1
    assert stats["by_classification"] == {"human": 1}
