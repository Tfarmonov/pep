"""Vercel entry point. Vercel runs this file as a serverless function and serves the Flask `app` object.

Set DATABASE_URL to a Postgres database to keep data. Without it this is a demo: Vercel has no persistent disk, so
the SQLite file lives in /tmp and is rebuilt (sample catalog plus the admin account from ADMIN_EMAIL /
ADMIN_PASSWORD) whenever a new instance starts, and data written by users does not last.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault("APP_ENV", "production")
os.environ.setdefault("TRUST_PROXY", "1")
os.environ.setdefault("DB_PATH", "/tmp/pep.db")

from app import create_app  # noqa: E402
from app.db import connect, default_database  # noqa: E402
from app.seed import seed  # noqa: E402

if not os.environ.get("ADMIN_PASSWORD"):
    raise RuntimeError("Set ADMIN_EMAIL and ADMIN_PASSWORD in the Vercel project's environment variables")

_db = connect(default_database(str(Path(__file__).resolve().parent.parent / "app")))
try:
    seed(_db, demo_buyer=bool(os.environ.get("DEMO_BUYER_PASSWORD")), echo=lambda *_: None)
finally:
    _db.close()

app = create_app()
