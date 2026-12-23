"""Heuristic classification of pixel requests.

``classify(headers, ip)`` inspects the request's user agent, transport
headers, and client IP to decide who most likely fetched the pixel:

- ``google_image_proxy`` — Gmail's image proxy fetches pixels at open time
  (mostly) but may cache them; timing is unreliable.
- ``apple_mpp`` — Apple Mail Privacy Protection pre-fetches all remote
  images regardless of whether the recipient ever opens the message.
- ``microsoft_defender`` — Exchange Online Protection / Safe Links
  infrastructure scanning mail content.
- ``security_scanner`` — third-party mail security gateways (Proofpoint,
  Mimecast, Barracuda, ...).
- ``bot`` — generic crawlers / non-mail fetchers.
- ``unclassified`` — insufficient identifying information to infer a read.
- ``human`` — none of the above matched.
"""

import ipaddress
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

GOOGLE_PROXY_NETBLOCKS = (
    "66.102.0.0/20",
    "66.249.80.0/20",
    "64.233.160.0/19",
    "72.14.192.0/18",
    "209.85.128.0/17",
    "74.125.0.0/16",
    "35.190.247.0/24",
    "35.191.0.0/16",
)

APPLE_NETBLOCKS = (
    "17.0.0.0/8",  # Apple
    "104.28.0.0/16",  # iCloud Private Relay egress (Cloudflare)
    "172.224.0.0/12",  # iCloud Private Relay egress
)

MICROSOFT_EOP_NETBLOCKS = (
    "40.94.0.0/16",
    "40.107.0.0/16",
    "52.100.0.0/14",
    "104.47.0.0/17",
    "2a01:111::/32",
)

# User-agent substrings identifying mail-security scanners and other bots.
# Extend at runtime with the SET_EXTRA_BOT_USER_AGENTS env var.
BOT_USER_AGENT_MARKERS = (
    "bot",
    "crawler",
    "spider",
    "scanner",
    "proofpoint",
    "mimecast",
    "barracuda",
    "symantec",
    "cisco",
    "ironport",
    "sophos",
    "trendmicro",
    "fireeye",
    "palo alto",
    "zscaler",
    "curl",
    "wget",
    "python-requests",
    "go-http-client",
    "headlesschrome",
    "phantomjs",
)

_DEFENDER_UA_MARKERS = ("microsoft-defender", "msoffice", "safe links")
_GENERIC_MSIE_UA = re.compile(r"mozilla/4\.0.*msie.*trident", re.IGNORECASE)
_GENERIC_MOZILLA_UA = re.compile(r"mozilla/[0-9.]+", re.IGNORECASE)
_CLIENT_UA_MARKERS = (
    "chrome/",
    "chromium/",
    "firefox/",
    "safari/",
    "edg/",
    "opera/",
    "opr/",
    "thunderbird/",
    "outlook",
    "applemail",
    "mail/",
    "trident/",
)


def _networks(cidrs: tuple[str, ...]):
    return tuple(ipaddress.ip_network(c) for c in cidrs)


_GOOGLE_NETS = _networks(GOOGLE_PROXY_NETBLOCKS)
# This checked-in snapshot comes from Apple's official egress feed. Load once
# at startup; pixel requests never depend on an external lookup. Keep the
# existing legacy ranges as conservative MPP fallbacks.
_APPLE_NETS = _networks(APPLE_NETBLOCKS) + _networks(
    tuple(
        line.strip()
        for line in Path(__file__).with_name("apple_relay_networks.txt").read_text().splitlines()
        if line.strip() and not line.startswith("#")
    )
)
_MS_NETS = _networks(MICROSOFT_EOP_NETBLOCKS)


def _accepts_images(accept: str) -> bool:
    """An HTTP wildcard accepts images too; q=0 explicitly excludes a range."""
    for item in accept.split(","):
        media_type, *parameters = item.strip().split(";")
        if not (media_type.startswith("image/") or media_type == "*/*"):
            continue
        quality = 1.0
        for parameter in parameters:
            name, separator, value = parameter.strip().partition("=")
            if separator and name == "q":
                try:
                    quality = float(value)
                except ValueError:
                    quality = 0.0
        if quality > 0:
            return True
    return False


def _ip_in(ip: str, nets) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(addr in n for n in nets)


@dataclass(frozen=True)
class Classification:
    # google_image_proxy | apple_mpp | microsoft_defender | security_scanner | bot | unclassified | human
    kind: str
    reason: str
    confidence: float


def classify(
    headers: Mapping[str, str],
    ip: str,
    extra_bot_markers: tuple[str, ...] = (),
) -> Classification:
    """Classify a pixel request. ``headers`` keys must be lower-cased."""
    ua = (headers.get("user-agent") or "").strip()
    ua_l = ua.lower()
    via = (headers.get("via") or "").lower()
    accept = (headers.get("accept") or "").lower()
    accept_language = headers.get("accept-language") or ""
    referer = headers.get("referer") or ""

    # --- Google Image Proxy -------------------------------------------------
    # Canonical UA: "Mozilla/5.0 (Windows NT 5.1; rv:11.0) Gecko Firefox/11.0
    # (via ggpht.com GoogleImageProxy)". Gmail may cache images, so a hit from
    # this proxy means "proxied open, timing unreliable".
    if "googleimageproxy" in ua_l:
        return Classification("google_image_proxy", "user_agent:GoogleImageProxy", 0.99)
    if "ggpht.com" in via or "google" in via:
        return Classification("google_image_proxy", "via_header:google", 0.9)
    if _ip_in(ip, _GOOGLE_NETS):
        return Classification("google_image_proxy", "ip_in_google_netblocks", 0.8)

    # --- Apple Mail Privacy Protection --------------------------------------
    # MPP fetches are served from Apple / iCloud Private Relay egress IPs and
    # carry a bare "Mozilla/5.0" WebKit-style UA with no Version/ token and no
    # meaningful product identifier.
    # Strip "AppleWebKit" first: every WebKit-derived browser (Chrome, Safari,
    # Edge, Outlook clients) carries it, and it is not an MPP signal.
    ua_no_webkit = ua_l.replace("applewebkit", "")
    if "apple" in ua_no_webkit and "mozilla/5.0" in ua_l and "version/" not in ua_l:
        return Classification("apple_mpp", "user_agent:apple_no_version_token", 0.85)
    # Private Relay also serves ordinary browsing. A full browser or mail-client
    # UA is not an MPP signal merely because its IP is a relay egress.
    if ua_l == "mozilla/5.0" and _ip_in(ip, _APPLE_NETS):
        return Classification("apple_mpp", "ip_in_apple_relay_ranges", 0.75)

    # --- Microsoft Defender / Exchange Online Protection --------------------
    # NOTE: "Microsoft Outlook" and "Outlook-iOS/" are *real* mail clients and
    # are intentionally NOT treated as Defender hits. Only EOP egress IPs,
    # explicit Defender UA tokens, or X-MS-Exchange-* headers qualify.
    if any(m in ua_l for m in _DEFENDER_UA_MARKERS):
        return Classification("microsoft_defender", "user_agent:defender_marker", 0.95)
    if any(k.startswith("x-ms-exchange-") for k in headers):
        return Classification("microsoft_defender", "header:x-ms-exchange", 0.9)
    if _ip_in(ip, _MS_NETS):
        if not ua or (_GENERIC_MSIE_UA.search(ua_l) and not accept_language):
            return Classification("microsoft_defender", "eop_ip_generic_ua", 0.85)
        return Classification("microsoft_defender", "ip_in_eop_ranges", 0.7)

    # --- Security scanners / generic bots ------------------------------------
    markers = BOT_USER_AGENT_MARKERS + tuple(m.lower() for m in extra_bot_markers)
    if any(m in ua_l for m in markers):
        return Classification("security_scanner", "user_agent:bot_marker", 0.9)
    if accept and not _accepts_images(accept):
        return Classification("bot", "accept_header_no_images", 0.6)
    if not ua:
        return Classification("bot", "empty_user_agent", 0.7)
    if _GENERIC_MOZILLA_UA.fullmatch(ua_l):
        # This is also used by Apple Mail, including outside known relay ranges.
        # Language/referrer headers cannot turn it into proof of a human open.
        return Classification("unclassified", "generic_user_agent_ambiguous", 0.2)
    if not accept_language and not referer:
        # Mail clients legitimately omit these headers. Absence alone is not a
        # bot signal; retain uncertainty for UAs without a recognizable client.
        if any(marker in ua_l for marker in _CLIENT_UA_MARKERS):
            return Classification("human", "client_user_agent_no_bot_signals", 0.6)
        return Classification("unclassified", "unidentified_image_fetch", 0.2)

    return Classification("human", "no_proxy_or_bot_signals", 0.8)
