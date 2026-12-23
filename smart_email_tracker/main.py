"""ASGI entrypoint: ``uvicorn smart_email_tracker.main:app``."""

from .api import create_app

app = create_app()
