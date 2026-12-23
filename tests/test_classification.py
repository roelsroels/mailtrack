from smart_email_tracker.classification import classify

GOOGLE_UA = "Mozilla/5.0 (Windows NT 5.1; rv:11.0) Gecko Firefox/11.0 (via ggpht.com GoogleImageProxy)"
CHROME_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)


def H(**kw):
    headers = {
        "user-agent": CHROME_UA,
        "accept": "image/avif,image/webp,*/*",
        "accept-language": "en-US,en;q=0.9",
        "referer": "https://mail.example/",
    }
    headers.update(kw)
    return headers


def test_google_proxy_by_user_agent():
    c = classify(H(**{"user-agent": GOOGLE_UA}), "203.0.113.1")
    assert c.kind == "google_image_proxy"
    assert c.confidence >= 0.9


def test_google_proxy_by_via_header():
    c = classify(H(via="1.1 ggpht.com"), "203.0.113.1")
    assert c.kind == "google_image_proxy"


def test_google_proxy_by_ip_only():
    c = classify(H(), "74.125.10.20")
    assert c.kind == "google_image_proxy"
    assert c.reason == "ip_in_google_netblocks"


def test_apple_mpp_by_user_agent():
    ua = "Mozilla/5.0 AppleWebKit/605.1.15 (KHTML, like Gecko) AppleMail"
    c = classify(H(**{"user-agent": ua}), "203.0.113.1")
    assert c.kind == "apple_mpp"


def test_apple_mpp_by_relay_ip():
    c = classify(H(**{"user-agent": "Mozilla/5.0"}), "104.28.9.9")
    assert c.kind == "apple_mpp"


def test_defender_by_eop_ip_and_generic_ua():
    ua = "Mozilla/4.0 (compatible; MSIE 7.0; Windows NT 6.1; Trident/7.0)"
    h = {"user-agent": ua, "accept": "*/*"}
    c = classify(h, "40.107.5.5")
    assert c.kind == "microsoft_defender"


def test_defender_by_ua_marker():
    c = classify(H(**{"user-agent": "Microsoft-Defender scanner"}), "203.0.113.1")
    assert c.kind == "microsoft_defender"


def test_defender_by_ms_exchange_header():
    c = classify(H(**{"x-ms-exchange-organization": "x"}), "203.0.113.1")
    assert c.kind == "microsoft_defender"


def test_outlook_client_is_not_defender():
    # Outlook-iOS is a real mail client: from a normal IP it must stay human.
    ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Outlook-iOS/4.0"
    c = classify(H(**{"user-agent": ua}), "203.0.113.9")
    assert c.kind == "human"


def test_proofpoint_scanner():
    c = classify(H(**{"user-agent": "Proofpoint URL Protection scanner"}), "203.0.113.1")
    assert c.kind == "security_scanner"


def test_curl_is_bot():
    c = classify(H(**{"user-agent": "curl/8.1.0"}), "203.0.113.1")
    assert c.kind == "security_scanner"


def test_empty_user_agent_is_bot():
    c = classify({"accept": "image/png"}, "203.0.113.1")
    assert c.kind == "bot"


def test_extra_bot_marker_configurable():
    c = classify(
        H(**{"user-agent": "AcmeCorpLinkChecker/1.0"}),
        "203.0.113.1",
        extra_bot_markers=("AcmeCorpLinkChecker",),
    )
    assert c.kind == "security_scanner"


def test_plain_chrome_is_human():
    c = classify(H(), "203.0.113.9")
    assert c.kind == "human"


def test_observed_ipv6_apple_relay_is_mpp():
    # Published relay fixture: IPv6 must be recognized.
    c = classify({"user-agent": "Mozilla/5.0"}, "2606:54c0::1")
    assert c.kind == "apple_mpp"
    assert c.reason == "ip_in_apple_relay_ranges"


def test_full_browser_on_apple_relay_is_not_mpp():
    # Private Relay also carries ordinary browsing; Chrome lacks Version/ too.
    c = classify(H(), "2606:54c0::1")
    assert c.kind == "human"


def test_safari_on_apple_relay_is_not_mpp():
    ua = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15"
    )
    c = classify(H(**{"user-agent": ua}), "2606:54c0::1")
    assert c.kind == "human"


def test_generic_mozilla_outside_known_relays_remains_ambiguous():
    for headers in (
        {"user-agent": "Mozilla/5.0"},
        H(**{"user-agent": "Mozilla/5.0"}),
    ):
        c = classify(headers, "203.0.113.9")
        assert c.kind == "unclassified"
        assert c.reason == "generic_user_agent_ambiguous"


def test_image_client_does_not_need_language_or_referer():
    c = classify({"user-agent": CHROME_UA, "accept": "image/gif"}, "203.0.113.9")
    assert c.kind == "human"


def test_accept_wildcard_includes_images():
    c = classify(H(accept="*/*"), "203.0.113.9")
    assert c.kind == "human"


def test_accept_mixed_wildcard_includes_images():
    c = classify(H(accept="text/html, */*;q=0.8"), "203.0.113.9")
    assert c.kind == "human"


def test_accept_without_images_remains_bot():
    c = classify(H(accept="text/html, application/json"), "203.0.113.9")
    assert c.kind == "bot"
    assert c.reason == "accept_header_no_images"


def test_accept_only_disabled_image_ranges_is_not_image_fetch():
    c = classify(H(accept="image/*;q=0, */*;q=0"), "203.0.113.9")
    assert c.kind == "bot"


def test_unidentified_fetch_without_language_is_not_labelled_bot_or_human():
    c = classify({"user-agent": "UnknownMailAgent/1.0", "accept": "*/*"}, "203.0.113.9")
    assert c.kind == "unclassified"


def test_explicit_scanner_with_wildcard_remains_scanner():
    c = classify({"user-agent": "Proofpoint scanner", "accept": "*/*"}, "203.0.113.9")
    assert c.kind == "security_scanner"
