"""Stripe card payments: off by default, offered only for approved orders, webhook verified by signature."""
import re
import sys
import types

import pytest

from app import create_app
from app.db import connect
from app.seed import seed


def _token(c, path):
    return re.search(r'name="_csrf" value="([^"]+)"', c.get(path).get_data(as_text=True)).group(1)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "admin-password-123")
    db_path = str(tmp_path / "t.db")
    conn = connect(db_path)
    seed(conn, demo_buyer=False, echo=lambda *_: None)
    conn.close()

    def make(enabled):
        cfg = {"TESTING": True, "DATABASE": db_path, "DISABLE_RATE_LIMIT": True, "AGE_GATE": False,
               "BASE_URL": "https://shop.example", "STRIPE_ENABLED": enabled,
               "STRIPE_SECRET_KEY": "sk_test_dummy" if enabled else "", "STRIPE_WEBHOOK_SECRET": "whsec_dummy" if enabled else ""}
        return create_app(cfg)
    return make, db_path


def _approved_order(db_path):
    conn = connect(db_path)
    with conn:
        org = conn.execute("INSERT INTO organizations (name, org_type, tax_id, address_line1, city, state, postal_code, country, "
                           "pi_name, pi_email, research_description, status, attestation_version, attested_at) "
                           "VALUES ('Lab', 'university', '00-1', '1 Main', 'X', 'NC', '27701', 'US', 'PI', 'pi@lab.edu', "
                           "'assays', 'approved', 'v1', datetime('now'))").lastrowid
        from werkzeug.security import generate_password_hash
        uid = conn.execute("INSERT INTO users (email, password_hash, full_name, role, organization_id) VALUES "
                           "('b@lab.edu', ?, 'B', 'buyer', ?)", (generate_password_hash("buyer-password-1"), org)).lastrowid
        conn.execute("INSERT INTO orders (order_number, organization_id, user_id, status, po_number, payment_method, ship_to, "
                     "subtotal_cents, end_use_attested_at) VALUES ('PEP-T-1', ?, ?, 'approved', 'PO1', 'invoice_ach', 'x', 12345, "
                     "datetime('now'))", (org, uid))
    conn.close()


def _login(c):
    c.post("/login", data={"_csrf": _token(c, "/login"), "email": "b@lab.edu", "password": "buyer-password-1"})


def test_off_by_default_hides_button_and_routes(setup):
    make, db_path = setup
    _approved_order(db_path)
    app = make(False)
    c = app.test_client(); _login(c)
    assert "Pay $123.45 by card" not in c.get("/account/orders/PEP-T-1").get_data(as_text=True)
    assert c.post("/payments/stripe/webhook", data="{}").status_code == 404


def test_enabled_offers_card_and_redirects_to_stripe(setup, monkeypatch):
    make, db_path = setup
    _approved_order(db_path)
    fake = types.SimpleNamespace(api_key=None)
    created = {}
    def create(**kw):
        created.update(kw); return {"id": "cs_test_1", "url": "https://checkout.stripe.com/c/pay/cs_test_1"}
    fake.checkout = types.SimpleNamespace(Session=types.SimpleNamespace(create=create))
    monkeypatch.setitem(sys.modules, "stripe", fake)
    app = make(True)
    c = app.test_client(); _login(c)
    page = c.get("/account/orders/PEP-T-1").get_data(as_text=True)
    assert "Pay $123.45 by card" in page
    resp = c.post("/payments/orders/PEP-T-1/card", data={"_csrf": _token(c, "/account/orders/PEP-T-1")})
    assert resp.status_code == 303 and resp.headers["Location"].startswith("https://checkout.stripe.com/")
    assert created["line_items"][0]["price_data"]["unit_amount"] == 12345
    assert "checkout.stripe.com" in resp.headers["Content-Security-Policy"]


def test_webhook_marks_paid_only_with_valid_signature(setup, monkeypatch):
    make, db_path = setup
    _approved_order(db_path)
    conn = connect(db_path)
    with conn:
        conn.execute("UPDATE orders SET stripe_session_id = 'cs_test_1' WHERE order_number = 'PEP-T-1'")
    conn.close()
    event = {"type": "checkout.session.completed", "data": {"object": {
        "id": "cs_test_1", "payment_status": "paid", "amount_total": 12345, "metadata": {"order_number": "PEP-T-1"}}}}

    def construct_event(payload, sig, secret):
        if sig != "good":
            raise ValueError("bad signature")
        return event
    fake = types.SimpleNamespace(api_key=None, Webhook=types.SimpleNamespace(construct_event=construct_event))
    monkeypatch.setitem(sys.modules, "stripe", fake)
    c = make(True).test_client()
    assert c.post("/payments/stripe/webhook", data="{}", headers={"Stripe-Signature": "forged"}).status_code == 400
    status = lambda: connect(db_path).execute("SELECT payment_status FROM orders WHERE order_number='PEP-T-1'").fetchone()[0]
    assert status() == "unpaid"
    assert c.post("/payments/stripe/webhook", data="{}", headers={"Stripe-Signature": "good"}).status_code == 200
    assert status() == "paid"


def test_card_not_offered_before_admin_approval(setup, monkeypatch):
    make, db_path = setup
    _approved_order(db_path)
    conn = connect(db_path)
    with conn:
        conn.execute("UPDATE orders SET status = 'under_review' WHERE order_number = 'PEP-T-1'")
    conn.close()
    c = make(True).test_client(); _login(c)
    assert "by card" not in c.get("/account/orders/PEP-T-1").get_data(as_text=True)
    resp = c.post("/payments/orders/PEP-T-1/card", data={"_csrf": _token(c, "/account/orders/PEP-T-1")})
    assert resp.status_code == 302
