#!/usr/bin/env python3
"""Download a monthly public DB-IP database locally; never query recipient IPs."""

import argparse
import gzip
import hashlib
import json
import re
import tempfile
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import maxminddb


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", default=datetime.now(UTC).strftime("%Y-%m"))
    parser.add_argument("--destination", type=Path, default=Path("geoip"))
    parser.add_argument("--expected-sha1", help="Publisher checksum of the uncompressed MMDB")
    args = parser.parse_args()
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", args.release):
        parser.error("release must use YYYY-MM")
    if args.expected_sha1 and not re.fullmatch(r"[a-fA-F0-9]{40}", args.expected_sha1):
        parser.error("expected-sha1 must contain 40 hexadecimal characters")
    args.destination.mkdir(parents=True, exist_ok=True)
    url = f"https://download.db-ip.com/free/dbip-city-lite-{args.release}.mmdb.gz"
    with tempfile.TemporaryDirectory(dir=args.destination) as scratch:
        compressed = Path(scratch) / "city.gz"
        with urllib.request.urlopen(url, timeout=60) as response, compressed.open("wb") as output:
            total = 0
            while chunk := response.read(1024 * 1024):
                total += len(chunk)
                if total > 200 * 1024 * 1024:
                    raise ValueError("Compressed download exceeds expected size limit")
                output.write(chunk)
        database = Path(scratch) / "city.mmdb"
        sha1 = hashlib.sha1()  # Published content checksum, not a security primitive.
        sha256 = hashlib.sha256()
        with gzip.open(compressed, "rb") as source, database.open("wb") as output:
            total = 0
            while chunk := source.read(1024 * 1024):
                total += len(chunk)
                if total > 500 * 1024 * 1024:
                    raise ValueError("Database exceeds expected size limit")
                output.write(chunk)
                sha1.update(chunk)
                sha256.update(chunk)
        if args.expected_sha1 and sha1.hexdigest() != args.expected_sha1.lower():
            raise ValueError("Publisher checksum mismatch; existing database was not replaced")
        with maxminddb.open_database(str(database)) as reader:
            if "City" not in reader.metadata().database_type:
                raise ValueError("Downloaded MMDB is not a city database")
        database.chmod(0o644)
        database.replace(args.destination / "city.mmdb")
        provenance = {
            "source": url,
            "release": args.release,
            "sha256": sha256.hexdigest(),
            "publisher_sha1_verified": bool(args.expected_sha1),
            "license": "CC BY 4.0",
        }
        metadata = Path(scratch) / "metadata.json"
        metadata.write_text(json.dumps(provenance, indent=2) + "\n")
        metadata.replace(args.destination / "metadata.json")
    print("Local database installed. Restart MailTrack to reopen it. Attribution: https://db-ip.com")


if __name__ == "__main__":
    main()
