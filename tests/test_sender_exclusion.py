from smart_email_tracker.fingerprint import fingerprint
from tests.conftest import create_message, make_app, open_pixel

SENDER_IP = "198.51.100.7"


def _stats(client, tid):
    return client.get(f"/stats/{tid}").json()


def test_exclude_by_exact_ip():
    client = make_app(excluded_sender_ips=[SENDER_IP])
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid, ip=SENDER_IP)
    s = _stats(client, tid)
    assert s["sender_views"] == 1
    assert s["distinct_reads"] == 0
    assert s["events"][0]["is_sender"] is True
    assert "sender_ip" in s["events"][0]["reason"]


def test_exclude_by_cidr():
    client = make_app(excluded_sender_ips=["198.51.100.0/24"])
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid, ip="198.51.100.200")
    s = _stats(client, tid)
    assert s["sender_views"] == 1
    assert s["events"][0]["reason"] == "sender_ip_cidr:198.51.100.0/24"


def test_exclude_by_user_agent_substring():
    client = make_app(excluded_sender_user_agents=["my-work-laptop"])
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid, ua="Mozilla/5.0 MY-WORK-LAPTOP agent")
    s = _stats(client, tid)
    assert s["sender_views"] == 1
    assert s["events"][0]["reason"].startswith("sender_user_agent:")


def test_exclude_by_fingerprint():
    ua = "SenderUA/1.0"
    ip = "203.0.113.55"
    lang = "en-US,en;q=0.9"
    fp = fingerprint(ip, ua, lang)
    client = make_app(excluded_sender_fingerprints=[fp])
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid, ua=ua, ip=ip, headers={"accept-language": lang})
    s = _stats(client, tid)
    assert s["sender_views"] == 1
    assert s["events"][0]["reason"] == "sender_fingerprint"


def test_non_sender_not_excluded():
    client = make_app(excluded_sender_ips=[SENDER_IP])
    tid = create_message(client)
    client.clock.advance(60)
    open_pixel(client, tid, ip="203.0.113.10")
    s = _stats(client, tid)
    assert s["sender_views"] == 0
    assert s["distinct_reads"] == 1
