#!/usr/bin/env python3
"""Refresh the packaged public Apple relay snapshot, with no tracking-data access."""

import csv
import hashlib
import io
import ipaddress
import json
import urllib.request
from datetime import UTC, datetime
from pathlib import Path


def main():
    url = "https://mask-api.icloud.com/egress-ip-ranges.csv"
    with urllib.request.urlopen(url, timeout=60) as response:
        raw = response.read(32 * 1024 * 1024 + 1)
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError("Feed exceeds expected size limit")
    networks = [ipaddress.ip_network(row[0]) for row in csv.reader(io.StringIO(raw.decode())) if row]
    if not 1000 <= len(networks) <= 500000:
        raise ValueError("Unexpected relay range count; existing snapshot was not replaced")
    collapsed = []
    for version in (4, 6):
        collapsed.extend(ipaddress.collapse_addresses(n for n in networks if n.version == version))
    data = ("\n".join(map(str, collapsed)) + "\n").encode()
    package = Path(__file__).resolve().parents[1] / "smart_email_tracker"
    metadata = {
        "source": url,
        "fetched_on": datetime.now(UTC).date().isoformat(),
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "networks_sha256": hashlib.sha256(data).hexdigest(),
        "raw_networks": len(networks),
        "collapsed_networks": len(collapsed),
        "note": "Validated CIDRs, collapsed IPv4 and IPv6 separately. No runtime external lookup.",
    }
    for name, content in [
        ("apple_relay_networks.txt", data),
        ("apple_relay_snapshot.json", (json.dumps(metadata, indent=2) + "\n").encode()),
    ]:
        temporary = package / (name + ".tmp")
        temporary.write_bytes(content)
        temporary.replace(package / name)
    print("Snapshot refreshed. Inspect the diff, run checks, and rebuild before deploying.")


if __name__ == "__main__":
    main()
