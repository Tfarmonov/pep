"""Admin backend: account verification, orders, products, sizes, lots, audit log."""
import re

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from . import compliance as C
from .db import audit, get_db
from .security import admin_required
from .seo import page_meta

bp = Blueprint("admin", __name__)

ORG_STATUSES = ["pending", "approved", "rejected", "suspended"]
ORDER_TRANSITIONS = {"under_review": ["approved", "cancelled"], "approved": ["shipped", "cancelled"],
                     "shipped": [], "cancelled": []}
PRODUCT_FIELDS = ["name", "slug", "category", "sequence", "cas_number", "molecular_formula", "molecular_weight",
                  "purity_spec", "form", "storage", "description"]
VERIFY_CHECKS = [
    ("check_org", "Organization exists and matches the tax ID / EIN"),
    ("check_address", "Shipping address is a physical institutional address"),
    ("check_contact", "PI or lab manager confirmed by phone or institutional email"),
    ("check_use", "Research description is plausible non-clinical research"),
]
AUDIT_SQL = ("SELECT a.*, u.email FROM audit_log a LEFT JOIN users u ON u.id = a.actor_user_id "
             "{where} ORDER BY a.id DESC LIMIT {limit}")


def _meta(title):
    return page_meta(title=f"Admin: {title}", noindex=True)


def _audit_rows(where="", params=(), limit=200):
    return get_db().execute(AUDIT_SQL.format(where=where, limit=int(limit)), params).fetchall()


@bp.before_request
@admin_required
def _guard():
    return None


@bp.app_context_processor
def admin_section():
    if request.blueprint != "admin":
        return {}
    parts = request.path.split("/")
    return {"admin_section": parts[2] if len(parts) > 2 and parts[2] else "dashboard"}


@bp.get("/")
def dashboard():
    db = get_db()
    count = lambda sql: db.execute(sql).fetchone()[0]  # noqa: E731
    stats = {
        "pending_orgs": count("SELECT COUNT(*) FROM organizations WHERE status = 'pending'"),
        "review_orders": count("SELECT COUNT(*) FROM orders WHERE status = 'under_review'"),
        "to_ship": count("SELECT COUNT(*) FROM orders WHERE status = 'approved'"),
        "unverified_products": count("SELECT COUNT(*) FROM products WHERE data_verified = 0"),
        "approved_orgs": count("SELECT COUNT(*) FROM organizations WHERE status = 'approved'"),
    }
    return render_template("admin/dashboard.html", meta=_meta("Dashboard"), stats=stats, recent=_audit_rows(limit=10))


# ---- Organizations (account verification) -----------------------------------
@bp.get("/organizations")
def organizations():
    status = request.args.get("status", "pending")
    status = status if status in ORG_STATUSES else "pending"
    orgs = get_db().execute(
        """SELECT o.*, (SELECT email FROM users WHERE organization_id = o.id ORDER BY id LIMIT 1) AS contact_email
           FROM organizations o WHERE status = ? ORDER BY created_at""", (status,),
    ).fetchall()
    return render_template("admin/organizations.html", meta=_meta("Accounts"), orgs=orgs, status=status,
                           statuses=ORG_STATUSES)


@bp.get("/organizations/<int:org_id>")
def organization(org_id):
    db = get_db()
    org = db.execute("SELECT * FROM organizations WHERE id = ?", (org_id,)).fetchone()
    if org is None:
        abort(404)
    users = db.execute("SELECT id, email, full_name, job_title, phone, last_login_at, created_at FROM users "
                       "WHERE organization_id = ?", (org_id,)).fetchall()
    orders = db.execute("SELECT order_number, status, subtotal_cents, created_at FROM orders WHERE organization_id = ? "
                        "ORDER BY created_at DESC", (org_id,)).fetchall()
    log = _audit_rows("WHERE a.entity = 'organization' AND a.entity_id = ?", (org_id,))
    domains = sorted({C.email_domain(u["email"]) for u in users})
    return render_template("admin/organization.html", meta=_meta(org["name"]), org=org, users=users, orders=orders,
                           log=log, email_domains=domains, checks=VERIFY_CHECKS)


@bp.post("/organizations/<int:org_id>/status")
def organization_status(org_id):
    db = get_db()
    org = db.execute("SELECT * FROM organizations WHERE id = ?", (org_id,)).fetchone()
    if org is None:
        abort(404)
    status = request.form.get("status", "")
    notes = request.form.get("review_notes", "").strip()
    errors = []
    if status not in ("approved", "rejected", "suspended"):
        errors.append("Choose approve, reject or suspend.")
    if status == "approved" and any(request.form.get(k) != "1" for k, _ in VERIFY_CHECKS):
        errors.append("Complete every verification check before approving.")
    if not notes:
        errors.append("Review notes are required for the audit record.")
    if errors:
        flash(" ".join(errors), "error")
        return redirect(url_for("admin.organization", org_id=org_id))
    with db:
        db.execute("UPDATE organizations SET status = ?, review_notes = ?, reviewed_by = ?, reviewed_at = datetime('now') "
                   "WHERE id = ?", (status, notes, g.user["id"], org_id))
        if status != "approved":
            db.execute("DELETE FROM cart_items WHERE user_id IN (SELECT id FROM users WHERE organization_id = ?)", (org_id,))
        details = {"from": org["status"], "to": status, "notes": notes}
        if status == "approved":
            details["checks"] = [k for k, _ in VERIFY_CHECKS]
        audit(db, g.user["id"], f"organization_{status}", "organization", org_id, details)
    flash(f"{org['name']} is now {status}.", "success")
    return redirect(url_for("admin.organization", org_id=org_id))


# ---- Products ---------------------------------------------------------------
def _read_product(form) -> dict:
    p = {k: form.get(k, "").strip() for k in PRODUCT_FIELDS}
    p["slug"] = re.sub(r"[^a-z0-9-]+", "-", p["slug"].lower()).strip("-")
    p["form"] = p["form"] or "Lyophilized powder"
    p["storage"] = p["storage"] or "Store at -20 °C, desiccated"
    p["active"] = 1 if form.get("active") == "1" else 0
    p["data_verified"] = 1 if form.get("data_verified") == "1" else 0
    return p


def _validate_product(p: dict, product_id=None) -> list[str]:
    errors = [f"{k.replace('_', ' ').capitalize()} is required." for k in
              ("name", "slug", "category", "purity_spec", "description") if not p[k]]
    for hit in C.check_marketing_copy(p["name"], p["description"], p["category"]):
        errors.append(f'Compliance: "{hit["term"]}" is not allowed ({hit["reason"]}).')
    if p["active"] and not p["data_verified"]:
        errors.append("A product can only be listed once its technical data is verified.")
    if p["slug"] and get_db().execute("SELECT 1 FROM products WHERE slug = ? AND id IS NOT ?",
                                      (p["slug"], product_id)).fetchone():
        errors.append("That slug is already used.")
    return errors


def _product_page(p, errors=(), status=200):
    db = get_db()
    pid = p.get("id") if isinstance(p, dict) else p["id"]
    sizes = db.execute("SELECT * FROM product_sizes WHERE product_id = ? ORDER BY price_cents", (pid,)).fetchall() if pid else []
    lots = db.execute("SELECT * FROM lots WHERE product_id = ? ORDER BY created_at DESC", (pid,)).fetchall() if pid else []
    title = p["name"] if pid else "New product"
    return render_template("admin/product_form.html", meta=_meta(title), p=p, sizes=sizes, lots=lots,
                           errors=list(errors)), status


@bp.get("/products")
def products():
    rows = get_db().execute(
        """SELECT p.*, (SELECT COUNT(*) FROM product_sizes s WHERE s.product_id = p.id) AS sizes,
                  (SELECT COUNT(*) FROM lots l WHERE l.product_id = p.id AND l.released = 1) AS released_lots
           FROM products p ORDER BY name""",
    ).fetchall()
    return render_template("admin/products.html", meta=_meta("Products"), products=rows)


@bp.get("/products/new")
def product_new():
    return _product_page({"form": "Lyophilized powder", "storage": "Store at -20 °C, desiccated", "active": 0,
                          "data_verified": 0})


@bp.post("/products")
def product_create():
    p = _read_product(request.form)
    errors = _validate_product(p)
    if errors:
        return _product_page(p, errors, 422)
    db = get_db()
    with db:
        cur = db.execute(
            f"INSERT INTO products ({', '.join(PRODUCT_FIELDS)}, active, data_verified) "
            f"VALUES ({', '.join('?' * len(PRODUCT_FIELDS))}, ?, ?)",
            [p[k] or None for k in PRODUCT_FIELDS] + [p["active"], p["data_verified"]],
        )
        audit(db, g.user["id"], "product_created", "product", cur.lastrowid, {"slug": p["slug"]})
    flash("Product created. Add sizes and lots below.", "success")
    return redirect(url_for("admin.product_edit", product_id=cur.lastrowid))


def _load_product(product_id):
    p = get_db().execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if p is None:
        abort(404)
    return p


@bp.get("/products/<int:product_id>")
def product_edit(product_id):
    return _product_page(_load_product(product_id))


@bp.post("/products/<int:product_id>")
def product_update(product_id):
    _load_product(product_id)
    p = {**_read_product(request.form), "id": product_id}
    errors = _validate_product(p, product_id)
    if errors:
        return _product_page(p, errors, 422)
    db = get_db()
    with db:
        db.execute(
            f"UPDATE products SET {', '.join(f'{k} = ?' for k in PRODUCT_FIELDS)}, active = ?, data_verified = ?, "
            f"updated_at = datetime('now') WHERE id = ?",
            [p[k] or None for k in PRODUCT_FIELDS] + [p["active"], p["data_verified"], product_id],
        )
        audit(db, g.user["id"], "product_updated", "product", product_id,
              {"slug": p["slug"], "active": p["active"], "data_verified": p["data_verified"]})
    flash("Product saved.", "success")
    return redirect(url_for("admin.product_edit", product_id=product_id))


def _price_cents(value):
    try:
        cents = round(float(value) * 100)
    except (TypeError, ValueError):
        return None
    return cents if cents >= 0 else None


@bp.post("/products/<int:product_id>/sizes")
def size_add(product_id):
    _load_product(product_id)
    db = get_db()
    label = request.form.get("size_label", "").strip()
    sku = request.form.get("sku", "").strip().upper()
    price = _price_cents(request.form.get("price"))
    try:
        max_qty = max(1, int(request.form.get("max_qty_per_order") or 10))
    except ValueError:
        max_qty = 10
    if not label or not sku or price is None:
        flash("Size, SKU and a valid price are required.", "error")
    elif db.execute("SELECT 1 FROM product_sizes WHERE sku = ?", (sku,)).fetchone():
        flash("That SKU is already used.", "error")
    else:
        with db:
            cur = db.execute("INSERT INTO product_sizes (product_id, size_label, sku, price_cents, max_qty_per_order) "
                             "VALUES (?,?,?,?,?)", (product_id, label, sku, price, max_qty))
            audit(db, g.user["id"], "size_added", "product", product_id,
                  {"size_id": cur.lastrowid, "sku": sku, "price_cents": price})
        flash("Size added.", "success")
    return redirect(url_for("admin.product_edit", product_id=product_id))


@bp.post("/sizes/<int:size_id>")
def size_update(size_id):
    db = get_db()
    s = db.execute("SELECT * FROM product_sizes WHERE id = ?", (size_id,)).fetchone()
    if s is None:
        abort(404)
    price = _price_cents(request.form.get("price"))
    try:
        max_qty = max(1, int(request.form.get("max_qty_per_order") or s["max_qty_per_order"]))
    except ValueError:
        max_qty = s["max_qty_per_order"]
    active = 1 if request.form.get("active") == "1" else 0
    if price is None:
        flash("Enter a valid price.", "error")
    else:
        with db:
            db.execute("UPDATE product_sizes SET price_cents = ?, max_qty_per_order = ?, active = ? WHERE id = ?",
                       (price, max_qty, active, size_id))
            audit(db, g.user["id"], "size_updated", "product", s["product_id"],
                  {"sku": s["sku"], "price_cents": price, "max": max_qty, "active": active})
        flash(f"Size {s['sku']} saved.", "success")
    return redirect(url_for("admin.product_edit", product_id=s["product_id"]))


@bp.post("/products/<int:product_id>/lots")
def lot_add(product_id):
    _load_product(product_id)
    db = get_db()
    lot = {k: request.form.get(k, "").strip() for k in ("lot_number", "manufactured_on", "purity_result", "test_lab", "coa_url")}
    if not lot["lot_number"] or not lot["purity_result"] or not lot["test_lab"]:
        flash("Lot number, purity result and testing lab are required.", "error")
    elif lot["coa_url"] and not (lot["coa_url"].startswith("https://") or lot["coa_url"].startswith("/")):
        flash("CoA link must start with https:// or /.", "error")
    elif db.execute("SELECT 1 FROM lots WHERE lot_number = ?", (lot["lot_number"],)).fetchone():
        flash("That lot number already exists.", "error")
    else:
        with db:
            db.execute("INSERT INTO lots (product_id, lot_number, manufactured_on, purity_result, test_lab, coa_url) "
                       "VALUES (?,?,?,?,?,?)", (product_id, lot["lot_number"], lot["manufactured_on"] or None,
                                                lot["purity_result"], lot["test_lab"], lot["coa_url"] or None))
            audit(db, g.user["id"], "lot_added", "product", product_id, {"lot_number": lot["lot_number"]})
        flash("Lot added (not yet released).", "success")
    return redirect(url_for("admin.product_edit", product_id=product_id))


@bp.post("/lots/<int:lot_id>/release")
def lot_release(lot_id):
    db = get_db()
    lot = db.execute("SELECT * FROM lots WHERE id = ?", (lot_id,)).fetchone()
    if lot is None:
        abort(404)
    released = 1 if request.form.get("released") == "1" else 0
    if released and not lot["coa_url"]:
        flash("Attach a CoA link before releasing a lot.", "error")
    else:
        with db:
            db.execute("UPDATE lots SET released = ? WHERE id = ?", (released, lot_id))
            audit(db, g.user["id"], "lot_released" if released else "lot_withdrawn", "product", lot["product_id"],
                  {"lot_number": lot["lot_number"]})
        flash(f"Lot {lot['lot_number']} {'released' if released else 'withdrawn'}.", "success")
    return redirect(url_for("admin.product_edit", product_id=lot["product_id"]))


# ---- Orders -----------------------------------------------------------------
@bp.get("/orders")
def orders():
    status = request.args.get("status", "under_review")
    status = status if status in ORDER_TRANSITIONS else "under_review"
    rows = get_db().execute(
        "SELECT o.*, g.name AS org_name FROM orders o JOIN organizations g ON g.id = o.organization_id "
        "WHERE o.status = ? ORDER BY o.created_at", (status,),
    ).fetchall()
    return render_template("admin/orders.html", meta=_meta("Orders"), orders=rows, status=status,
                           statuses=list(ORDER_TRANSITIONS))


@bp.get("/orders/<number>")
def order(number):
    db = get_db()
    o = db.execute(
        """SELECT o.*, g.name AS org_name, g.status AS org_status, g.id AS org_id, u.email AS buyer_email,
                  u.full_name AS buyer_name
           FROM orders o JOIN organizations g ON g.id = o.organization_id JOIN users u ON u.id = o.user_id
           WHERE o.order_number = ?""", (number,),
    ).fetchone()
    if o is None:
        abort(404)
    items = db.execute("SELECT * FROM order_items WHERE order_id = ?", (o["id"],)).fetchall()
    log = _audit_rows("WHERE a.entity = 'order' AND a.entity_id = ?", (o["id"],))
    return render_template("admin/order.html", meta=_meta(number), order=o, items=items, log=log,
                           next_statuses=ORDER_TRANSITIONS[o["status"]])


@bp.post("/orders/<number>/status")
def order_status(number):
    db = get_db()
    o = db.execute("SELECT o.*, g.status AS org_status FROM orders o JOIN organizations g ON g.id = o.organization_id "
                   "WHERE o.order_number = ?", (number,)).fetchone()
    if o is None:
        abort(404)
    status = request.form.get("status", "")
    notes = request.form.get("admin_notes", "").strip() or None
    tracking = request.form.get("tracking_number", "").strip() or None
    back = redirect(url_for("admin.order", number=number))
    if status not in ORDER_TRANSITIONS[o["status"]]:
        flash(f"An order that is {o['status'].replace('_', ' ')} cannot move to {status or 'that status'}.", "error")
        return back
    if status == "approved" and o["org_status"] != "approved":
        flash("The organization is not approved, so this order cannot be approved.", "error")
        return back
    if status == "shipped" and not tracking:
        flash("Add a tracking number to mark the order shipped.", "error")
        return back
    with db:
        db.execute("UPDATE orders SET status = ?, admin_notes = COALESCE(?, admin_notes), "
                   "tracking_number = COALESCE(?, tracking_number), updated_at = datetime('now') WHERE id = ?",
                   (status, notes, tracking, o["id"]))
        audit(db, g.user["id"], f"order_{status}", "order", o["id"],
              {"from": o["status"], "to": status, "notes": notes, "tracking": tracking})
    flash(f"Order {number} is now {status}.", "success")
    return back


# ---- Audit log --------------------------------------------------------------
@bp.get("/audit")
def audit_log():
    return render_template("admin/audit.html", meta=_meta("Audit log"), rows=_audit_rows())
