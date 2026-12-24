"""SQLite access: one connection per request, schema from schema.sql, audit helper."""
import json
import os
import sqlite3
from pathlib import Path

from flask import current_app, g

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def connect(path: str) -> sqlite3.Connection:
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, detect_types=0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# Columns added after the first release: (table, column, type). Applied to existing databases on start.
MIGRATIONS = [
    ("users", "date_of_birth", "TEXT"),
    ("orders", "payment_status", "TEXT NOT NULL DEFAULT 'unpaid'"),
    ("orders", "stripe_session_id", "TEXT"),
    ("orders", "paid_at", "TEXT"),
]


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    for table, column, col_type in MIGRATIONS:
        if column not in {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
    conn.commit()


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def audit(db: sqlite3.Connection, actor_id, action: str, entity: str, entity_id=None, details=None) -> None:
    """Append to the audit log. Call inside the caller's transaction."""
    db.execute(
        "INSERT INTO audit_log (actor_user_id, action, entity, entity_id, details) VALUES (?,?,?,?,?)",
        (actor_id, action, entity, entity_id, json.dumps(details) if details else None),
    )


def init_app(app) -> None:
    app.teardown_appcontext(close_db)
    with app.app_context():
        db = connect(app.config["DATABASE"])
        init_schema(db)
        db.close()


def default_db_path(root: str) -> str:
    return os.environ.get("DB_PATH") or str(Path(root).parent / "data" / "pep.db")
