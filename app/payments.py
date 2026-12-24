"""Optional card payments through Stripe Checkout. OFF unless STRIPE_ENABLED=1 and the keys are set.

Compliance guardrails (see docs/compliance-plan.md):
- A card payment is offered only AFTER an admin has approved the order (status 'approved'), so manual
  review of the buyer and the order still happens first. Card is never a way to skip review.
- Before turning this on, confirm in writing that Stripe will accept this business: research peptides
  may fall under Stripe's restricted or prohibited business categories, and an account can be closed
  and funds held if the business is not approved.
- Card data never touches this server: buyers pay on Stripe's hosted Checkout page.
"""
import json

from flask import Blueprint, abort, current_app, flash, g, redirect, request, url_for

from .db import audit, get_db

bp = Blueprint("payments", __name__, url_prefix="/payments")

WEBHOOK_ENDPOINT = "payments.stripe_webhook"
CHECKOUT_ORIGIN = "https://checkout.stripe.com"


def card_enabled() -> bool:
    cfg = current_app.config
    return bool(cfg.get("STRIPE_ENABLED") and cfg.get("STRIPE_SECRET_KEY") and cfg.get("STRIPE_WEBHOOK_SECRET"))


def stripe_mode() -> str:
    """'off', 'test' or 'live', for the admin dashboard."""
    if not card_enabled():
        return "off"
    return "live" if current_app.config["STRIPE_SECRET_KEY"].startswith("sk_live_") else "test"


def _stripe():
    import stripe  # imported only when card payments are on

    stripe.api_key = current_app.config["STRIPE_SECRET_KEY"]
    return stripe


def can_pay_by_card(order) -> bool:
    return card_enabled() and order["status"] == "approved" and (order["payment_status"] or "unpaid") != "paid"


@bp.post("/orders/<number>/card")
def pay_by_card(number):
    if not card_enabled():
        abort(404)
    if g.user is None or not g.is_approved:
        abort(403)
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE order_number = ? AND organization_id = ?",
                       (number, g.org["id"])).fetchone()
    if order is None:
        abort(404)
    if not can_pay_by_card(order):
        flash("This order cannot be paid by card right now.", "error")
        return redirect(url_for("account.order", number=number))

    base = current_app.config["BASE_URL"].rstrip("/")
    session = _stripe().checkout.Session.create(
        mode="payment",
        client_reference_id=order["order_number"],
        customer_email=g.user["email"],
        metadata={"order_number": order["order_number"]},
        line_items=[{
            "quantity": 1,
            "price_data": {
                "currency": current_app.config["STRIPE_CURRENCY"],
                "unit_amount": order["subtotal_cents"],
                "product_data": {"name": f"Order {order['order_number']} (research use only)"},
            },
        }],
        success_url=f"{base}{url_for('account.order', number=number)}?paid=1",
        cancel_url=f"{base}{url_for('account.order', number=number)}",
    )
    with db:
        db.execute("UPDATE orders SET stripe_session_id = ? WHERE id = ?", (session["id"], order["id"]))
        audit(db, g.user["id"], "card_checkout_started", "order", order["id"], {"session": session["id"]})
    return redirect(session["url"], code=303)


@bp.post("/stripe/webhook")
def stripe_webhook():
    """Stripe calls this after payment. The signature check is the only trust: no session, no CSRF token."""
    if not card_enabled():
        abort(404)
    stripe = _stripe()
    try:
        event = stripe.Webhook.construct_event(
            request.get_data(), request.headers.get("Stripe-Signature", ""),
            current_app.config["STRIPE_WEBHOOK_SECRET"],
        )
    except Exception:  # bad payload or signature
        abort(400)

    if event["type"] == "checkout.session.completed":
        obj = event["data"]["object"]
        number = (obj.get("metadata") or {}).get("order_number")
        db = get_db()
        order = db.execute("SELECT * FROM orders WHERE order_number = ?", (number,)).fetchone()
        if order and obj.get("payment_status") == "paid" and obj.get("id") == order["stripe_session_id"]:
            if obj.get("amount_total") != order["subtotal_cents"]:
                with db:
                    audit(db, None, "card_payment_amount_mismatch", "order", order["id"],
                          {"expected": order["subtotal_cents"], "got": obj.get("amount_total")})
            elif order["payment_status"] != "paid":
                with db:
                    db.execute("UPDATE orders SET payment_status = 'paid', paid_at = datetime('now') WHERE id = ?",
                               (order["id"],))
                    audit(db, None, "card_payment_received", "order", order["id"],
                          {"session": obj.get("id"), "amount": obj.get("amount_total")})
    return json.dumps({"received": True}), 200, {"Content-Type": "application/json"}
