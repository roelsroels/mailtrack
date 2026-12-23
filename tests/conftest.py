from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from smart_email_tracker.api import create_app
from smart_email_tracker.config import Settings

T0 = datetime(2024, 6, 1, 12, 0, 0, tzinfo=UTC)


class Clock:
    def __init__(self, start: datetime = T0):
        self.t = start

    def __call__(self) -> datetime:
        return self.t

    def advance(self, seconds: float) -> datetime:
        self.t += timedelta(seconds=seconds)
        return self.t


def make_app(**settings_kwargs) -> TestClient:
    settings_kwargs.setdefault("database_url", "sqlite://")
    app = create_app(Settings(**settings_kwargs))
    clock = Clock()
    app.state.clock = clock
    client = TestClient(app)
    client.clock = clock  # type: ignore[attr-defined]
    return client


@pytest.fixture
def client() -> TestClient:
    return make_app()


def create_message(client: TestClient, **body) -> str:
    r = client.post("/messages", json=body)
    assert r.status_code == 200, r.text
    return r.json()["tracking_id"]


def open_pixel(
    client: TestClient,
    tracking_id: str,
    ua: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36",
    ext: str = "png",
    headers: dict | None = None,
    ip: str = "203.0.113.10",
):
    h = {
        "user-agent": ua,
        "accept": "image/avif,image/webp,*/*",
        "accept-language": "en-US,en;q=0.9",
        "x-forwarded-for": ip,
    }
    if headers:
        h.update(headers)
    return client.get(f"/pixel/{tracking_id}.{ext}", headers=h)
