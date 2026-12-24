"""Database behavior that must match on SQLite and Postgres. Run against Postgres with TEST_DATABASE_URL set."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.db import connect, default_database, init_schema
from app.postgres import translate
from app.seed import seed
from conftest import login, register


def test_translate():
    assert translate("SELECT '?', '5%' FROM t WHERE a = ?") == "SELECT '?', '5%%' FROM t WHERE a = %s"
    assert translate("a LIKE ? AND id IS NOT ?") == "a ILIKE %s ESCAPE '' AND id IS DISTINCT FROM %s"
    assert "interval '7 days'" in translate("x >= datetime('now','-7 days')")


def test_database_url_wins_and_is_checked(monkeypatch):
    monkeypatch.setenv("DB_PATH", "/tmp/x.db")
    monkeypatch.setenv("DATABASE_URL", "")
    assert default_database("/srv/app") == "/tmp/x.db"
    monkeypatch.setenv("DATABASE_URL", "postgresql://h/db")
    assert default_database("/srv/app") == "postgresql://h/db"
    monkeypatch.setenv("DATABASE_URL", "mysql://h/db")
    with pytest.raises(RuntimeError):
        default_database("/srv/app")


def test_failed_transaction_rolls_back(db):
    before = db.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    with pytest.raises(ZeroDivisionError):
        with db:
            db.execute("INSERT INTO audit_log (action, entity) VALUES ('x', 'y')")
            1 / 0
    assert db.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == before


def test_data_survives_restart(client, db, app):
    """Starting again keeps accounts and does not bring back a sample product the owner replaced."""
    register(client)
    with db:
        db.execute("UPDATE products SET slug = 'real-product' WHERE slug = 'bradykinin'")
    conn = connect(app.config["DATABASE"])
    seed(conn, demo_buyer=True, echo=lambda *_: None)
    seed(conn, demo_buyer=True, echo=lambda *_: None)
    conn.close()
    count = lambda sql: db.execute(sql).fetchone()[0]  # noqa: E731
    assert count("SELECT COUNT(*) FROM users WHERE email = 'ada@lab.university.edu'") == 1
    assert count("SELECT COUNT(*) FROM users") == 3  # admin, Ada, demo buyer
    assert count("SELECT COUNT(*) FROM products WHERE slug = 'bradykinin'") == 0


def test_undated_lots_sort_last(db):
    pid = db.execute("SELECT id FROM products ORDER BY id LIMIT 1").fetchone()[0]
    with db:
        db.execute("INSERT INTO lots (product_id, lot_number, purity_result, test_lab, released) "
                   "VALUES (?, 'UNDATED', 'x', 'y', 1)", (pid,))
    lot = db.execute("SELECT lot_number FROM lots WHERE product_id = ? AND released = 1 "
                     "ORDER BY manufactured_on DESC NULLS LAST LIMIT 1", (pid,)).fetchone()
    assert lot["lot_number"] != "UNDATED"


def test_search_ignores_case_and_odd_input(client):
    assert "Bradykinin" in client.get("/catalog?q=BRADY").get_data(as_text=True)
    for q in ("%5C", "%25", "%00", "%27"):
        assert client.get(f"/catalog?q={q}").status_code == 200


def test_admin_pages_load(client):
    login(client, "admin@test.example", "admin-password-123")
    for path in ("", "organizations", "products", "products/new", "products/1", "orders", "audit"):
        assert client.get(f"/admin/{path}").status_code == 200, path


def test_simultaneous_starts(database, monkeypatch):
    if not database.startswith("postgres"):
        pytest.skip("Postgres only: SQLite demo instances each have their own file")
    monkeypatch.setenv("ADMIN_PASSWORD", "admin-password-123")

    def start(_):
        conn = connect(database)
        seed(conn, demo_buyer=True, echo=lambda *_: None)
        conn.close()

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(start, range(6)))
    conn = connect(database)
    init_schema(conn)
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM organizations").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 6
    conn.close()
