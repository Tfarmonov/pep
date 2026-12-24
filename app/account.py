"""Buyer pages: dashboard, cart, checkout, orders, certificates of analysis, profile."""
import json
import secrets
from datetime import datetime, timezone

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from . import compliance as C
from .db import audit, get_db
from .security import approved_required, login_required
from .seo import page_meta

bp = Blueprint("account", __name__)


def _meta(title):
    return page_meta(title=title, noindex=True)


def ship_to_text(org) -> str:
    lines = [org["name"], f"Attn: {org['pi_name']}", org["address_line1"], org["address_line2"],
             f"{org['city']}, {org['state']} {org['postal_code']}", org["country"]]
    return "\n".join(line for line in lines if line)


def new_order_number() -> str:
    return f"PEP-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(3).upper()}"


def cart_rows(user_id):
    return get_db().execute(
        """SELECT ci.id, ci.qty, s.id AS size_id, s.size_label, s.sku, s.price_cents, s.max_qty_per_order,
                  p.id AS product_id, p.name, p.slug
           FROM cart_items ci
           JOIN product_sizes s ON s.id = ci.size_id AND s.active = 1
           JOIN products p ON p.id = s.product_id AND p.active = 1
           WHERE ci.user_id = ? ORDER BY p.name""", (user_id,),
    ).fetchall()


def _int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@bp.before_request
@login_required
def _require_buyer():
    if g.user["organization_id"] is None:  # admin-only accounts have no organization
        return redirect(url_for("admin.dashboard"))
    return None


@bp.get("/")
def dashboard():
    orders = get_db().execute(
        "SELECT order_number, status, subtotal_cents, created_at FROM orders WHERE organization_id = ? "
        "ORDER BY created_at DESC LIMIT 5", (g.org["id"],),
    ).fetchall()
    return render_template("account/dashboard.html", meta=_meta("Your account"), orders=orders)


# ---- Cart -------------------------------------------------------------------
@bp.get("/cart")
@approved_required
def cart():
    items = cart_rows(g.user["id"])
    subtotal = sum(i["qty"] * i["price_cents"] for i in items)
    return render_template("account/cart.html", meta=_meta("Cart"), items=items, subtotal=subtotal)


@bp.post("/cart/add")
@approved_required
def cart_add():
    db = get_db()
    size_id, qty = _int(request.form.get("size_id")), max(1, _int(request.form.get("qty"), 1))
    size = db.execute(
        """SELECT s.id, s.max_qty_per_order, p.slug FROM product_sizes s JOIN products p ON p.id = s.product_id
           WHERE s.id = ? AND s.active = 1 AND p.active = 1""", (size_id,),
    ).fetchone()
    if size is None:
        flash("That item is not available.", "error")
        return redirect(url_for("public.catalog"))
    existing = db.execute("SELECT qty FROM cart_items WHERE user_id = ? AND size_id = ?",
                          (g.user["id"], size_id)).fetchone()
    new_qty = (existing["qty"] if existing else 0) + qty
    if new_qty > size["max_qty_per_order"]:
        flash(f"The per-order limit for this item is {size['max_qty_per_order']}. "
              "Contact us for larger research quantities.", "error")
        return redirect(url_for("public.product", slug=size["slug"]))
    with db:
        db.execute("INSERT INTO cart_items (user_id, size_id, qty) VALUES (?,?,?) "
                   "ON CONFLICT(user_id, size_id) DO UPDATE SET qty = excluded.qty", (g.user["id"], size_id, new_qty))
    flash("Added to cart.", "success")
    return redirect(url_for("account.cart"))


@bp.post("/cart/update")
@approved_required
def cart_update():
    db = get_db()
    item_id, qty = _int(request.form.get("item_id")), _int(request.form.get("qty"))
    item = db.execute(
        "SELECT ci.id, s.max_qty_per_order FROM cart_items ci JOIN product_sizes s ON s.id = ci.size_id "
        "WHERE ci.id = ? AND ci.user_id = ?", (item_id, g.user["id"]),
    ).fetchone()
    if item:
        with db:
            if qty < 1:
                db.execute("DELETE FROM cart_items WHERE id = ?", (item_id,))
            elif qty > item["max_qty_per_order"]:
                flash(f"The per-order limit for this item is {item['max_qty_per_order']}.", "error")
            else:
                db.execute("UPDATE cart_items SET qty = ? WHERE id = ?", (qty, item_id))
    return redirect(url_for("account.cart"))


@bp.post("/cart/remove")
@approved_required
def cart_remove():
    db = get_db()
    with db:
        db.execute("DELETE FROM cart_items WHERE id = ? AND user_id = ?", (_int(request.form.get("item_id")), g.user["id"]))
    return redirect(url_for("account.cart"))


# ---- Checkout ---------------------------------------------------------------
@bp.route("/checkout", methods=["GET", "POST"])
@approved_required
def checkout():
    db = get_db()
    items = cart_rows(g.user["id"])
    if not items:
        return redirect(url_for("account.cart"))
    subtotal = sum(i["qty"] * i["price_cents"] for i in items)
    ship_to = ship_to_text(g.org)
    ctx = {"meta": _meta("Checkout"), "items": items, "subtotal": subtotal, "ship_to": ship_to}
    if request.method == "GET":
        return render_template("account/checkout.html", f={}, errors=[], **ctx)

    f = {
        "po_number": request.form.get("po_number", "").strip()[:60],
        "payment_method": request.form.get("payment_method", ""),
        "attest": request.form.get("attest", ""),
    }
    errors = []
    if not f["po_number"]:
        errors.append("A purchase order number is required.")
    if f["payment_method"] not in ("invoice_ach", "invoice_wire"):
        errors.append("Choose a payment method.")
    if f["attest"] != "yes":
        errors.append("Confirm the research-use attestation for this order.")
    if any(i["qty"] > i["max_qty_per_order"] for i in items):
        errors.append("One or more items are over the per-order limit.")
    if errors:
        return render_template("account/checkout.html", f=f, errors=errors, **ctx), 422

    org_id = g.org["id"]
    prior = db.execute("SELECT COUNT(*) FROM orders WHERE organization_id = ? AND status != 'cancelled'", (org_id,)).fetchone()[0]
    last7 = db.execute("SELECT COUNT(*) FROM orders WHERE organization_id = ? AND created_at >= datetime('now','-7 days')",
                       (org_id,)).fetchone()[0]
    flags = C.order_flags(prior, last7 + 1, C.is_free_email(g.user["email"]),
                          [{"qty": i["qty"], "max": i["max_qty_per_order"]} for i in items])

    number = new_order_number()
    with db:
        cur = db.execute(
            """INSERT INTO orders (order_number, organization_id, user_id, status, po_number, payment_method, ship_to,
               end_use_attested_at, subtotal_cents, flags) VALUES (?,?,?, 'under_review', ?,?,?, datetime('now'), ?, ?)""",
            (number, org_id, g.user["id"], f["po_number"], f["payment_method"], ship_to, subtotal, json.dumps(flags)),
        )
        order_id = cur.lastrowid
        for i in items:
            lot = db.execute("SELECT lot_number FROM lots WHERE product_id = ? AND released = 1 "
                             "ORDER BY manufactured_on DESC NULLS LAST LIMIT 1", (i["product_id"],)).fetchone()
            db.execute(
                "INSERT INTO order_items (order_id, product_id, product_name, size_label, sku, unit_price_cents, qty, "
                "lot_number) VALUES (?,?,?,?,?,?,?,?)",
                (order_id, i["product_id"], i["name"], i["size_label"], i["sku"], i["price_cents"], i["qty"],
                 lot["lot_number"] if lot else None),
            )
        db.execute("DELETE FROM cart_items WHERE user_id = ?", (g.user["id"],))
        audit(db, g.user["id"], "order_submitted", "order", order_id,
              {"order_number": number, "flags": flags, "attestation_version": C.ATTESTATION_VERSION})

    flash(f"Order {number} submitted. Every order is reviewed before it ships; "
          "we will email your invoice once it is approved.", "success")
    return redirect(url_for("account.order", number=number))


# ---- Orders -----------------------------------------------------------------
@bp.get("/orders")
def orders():
    rows = get_db().execute(
        "SELECT order_number, status, po_number, subtotal_cents, created_at FROM orders WHERE organization_id = ? "
        "ORDER BY created_at DESC", (g.org["id"],),
    ).fetchall()
    return render_template("account/orders.html", meta=_meta("Orders"), orders=rows)


@bp.get("/orders/<number>")
def order(number):
    db = get_db()
    o = db.execute("SELECT * FROM orders WHERE order_number = ? AND organization_id = ?", (number, g.org["id"])).fetchone()
    if o is None:
        abort(404)
    items = db.execute("SELECT * FROM order_items WHERE order_id = ?", (o["id"],)).fetchall()
    return render_template("account/order.html", meta=_meta(f"Order {number}"), order=o, items=items)


# ---- Certificates of analysis ----------------------------------------------
@bp.get("/documents")
@approved_required
def documents():
    lots = get_db().execute(
        """SELECT l.lot_number, l.manufactured_on, l.purity_result, l.test_lab, l.coa_url, p.name, p.slug
           FROM lots l JOIN products p ON p.id = l.product_id
           WHERE l.released = 1 AND p.active = 1 ORDER BY p.name, l.manufactured_on DESC NULLS LAST""",
    ).fetchall()
    return render_template("account/documents.html", meta=_meta("Certificates of analysis"), lots=lots)


# ---- Profile ----------------------------------------------------------------
@bp.route("/profile", methods=["GET", "POST"])
def profile():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        if not full_name:
            return render_template("account/profile.html", meta=_meta("Profile"), errors=["Name is required."]), 422
        db = get_db()
        with db:
            db.execute("UPDATE users SET full_name = ?, job_title = ?, phone = ? WHERE id = ?",
                       (full_name, request.form.get("job_title", "").strip() or None,
                        request.form.get("phone", "").strip() or None, g.user["id"]))
        flash("Profile updated.", "success")
        return redirect(url_for("account.profile"))
    return render_template("account/profile.html", meta=_meta("Profile"), errors=[])


@bp.post("/password")
def change_password():
    db = get_db()
    row = db.execute("SELECT password_hash FROM users WHERE id = ?", (g.user["id"],)).fetchone()
    new = request.form.get("new_password", "")
    errors = []
    if not check_password_hash(row["password_hash"], request.form.get("current_password", "")):
        errors.append("Current password is incorrect.")
    if len(new) < 12:
        errors.append("New password must be at least 12 characters.")
    if new != request.form.get("new_password_confirm", ""):
        errors.append("New passwords do not match.")
    if errors:
        return render_template("account/profile.html", meta=_meta("Profile"), errors=errors), 422
    with db:
        db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(new), g.user["id"]))
        audit(db, g.user["id"], "password_changed", "user", g.user["id"])
    flash("Password changed.", "success")
    return redirect(url_for("account.profile"))
