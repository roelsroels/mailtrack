"""Client fingerprinting for deduplication."""

import hashlib


def fingerprint(ip: str, user_agent: str, accept_language: str) -> str:
    """Stable SHA-256 fingerprint (hex, first 32 chars) of the requesting client."""
    material = "|".join([ip or "", user_agent or "", accept_language or ""])
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]
