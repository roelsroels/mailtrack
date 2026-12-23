from smart_email_tracker.location_map import location_maps


def event(**updates):
    value = {
        "counted": True,
        "occurred_at": "2024-06-01 12:00:00",
        "classification": "google_image_proxy",
        "geo": {"lat": 52.1, "lon": 5.1, "city": "<script>bad</script>", "country": "NL"},
    }
    value.update(updates)
    return value


def test_counted_proxy_map_is_offline_and_escaped():
    output = location_maps([event()])
    assert "<svg" in output and 'cx="5.1"' in output
    assert "<script>" not in output and "&lt;script&gt;" in output
    assert "<iframe" not in output and "src=" not in output
    assert "google_image_proxy" in output and "rather than the recipient" in output
    assert "IP Geolocation by DB-IP" in output


def test_privacy_fetch_is_never_mapped():
    assert "<svg" not in location_maps([event(counted=False, classification="apple_mpp")])


def test_missing_or_invalid_location_has_clear_empty_state():
    for geo in (None, {}, {"lat": float("nan"), "lon": 5}, {"lat": 91, "lon": 5}):
        output = location_maps([event(geo=geo)])
        assert "<svg" not in output
        assert "No counted image fetch with location data yet" in output
