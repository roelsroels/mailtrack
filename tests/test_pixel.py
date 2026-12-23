import struct
import zlib

from sqlalchemy import func, select

from smart_email_tracker.models import OpenEvent
from tests.conftest import create_message, make_app, open_pixel


def test_gif_pixel_valid(client):
    tid = create_message(client)
    r = open_pixel(client, tid, ext="gif")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/gif"
    body = r.content
    assert body[:6] == b"GIF89a"
    assert body[-1] == 0x3B
    assert len(body) == 43


def test_png_pixel_valid(client):
    app_client = make_app(pixel_format="png")
    tid = create_message(app_client)
    r = open_pixel(app_client, tid, ext="png")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    body = r.content
    assert body[:8] == b"\x89PNG\r\n\x1a\n"
    # Parse IHDR: first chunk after signature.
    length, tag = struct.unpack(">I4s", body[8:16])
    assert tag == b"IHDR" and length == 13
    width, height, bit_depth, color_type = struct.unpack(">IIBB", body[16:26])
    assert (width, height, bit_depth, color_type) == (1, 1, 8, 6)
    # IDAT chunk decompresses to filter byte + 4 zero RGBA bytes.
    idat_start = 8 + 12 + length
    ilen, itag = struct.unpack(">I4s", body[idat_start : idat_start + 8])
    assert itag == b"IDAT"
    raw = zlib.decompress(body[idat_start + 8 : idat_start + 8 + ilen])
    assert raw == b"\x00\x00\x00\x00\x00"
    assert body[-8:-4] == b"IEND"


def test_no_cache_headers(client):
    tid = create_message(client)
    r = open_pixel(client, tid)
    assert r.headers["cache-control"] == "no-store, no-cache, must-revalidate, max-age=0"
    assert r.headers["pragma"] == "no-cache"
    assert r.headers["expires"] == "0"


def test_unknown_tracking_id_still_returns_pixel(client):
    r = open_pixel(client, "does-not-exist")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/gif"


def test_unknown_ids_do_not_write_events(client):
    tid = "ghost123"
    for unknown_id in (tid, "a" * 32, "b" * 32):
        response = open_pixel(client, unknown_id)
        assert response.status_code == 200
    r = client.get(f"/stats/{tid}")
    assert r.status_code == 404  # message truly unknown
    with client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(OpenEvent)) == 0


def test_extension_is_cosmetic_gif_served_for_png_path(client):
    tid = create_message(client)
    r = open_pixel(client, tid, ext="png")
    assert r.headers["content-type"] == "image/gif"  # default pixel_format=gif


def test_bad_extension_404(client):
    tid = create_message(client)
    assert client.get(f"/pixel/{tid}.bmp").status_code == 404
