import json
import re

from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD, csrf, login, register


# ---- Public pages and SEO -------------------------------------------------
def test_public_pages_render_with_seo(client):
    for path in ["/", "/catalog", "/research-use-policy", "/terms", "/about", "/login", "/register"]:
        resp = client.get(path)
        assert resp.status_code == 200, path
        html = resp.get_data(as_text=True)
        assert "<title>" in html and 'rel="canonical"' in html and 'name="description"' in html, path


def test_home_has_organization_and_website_jsonld(client):
    html = client.get("/").get_data(as_text=True)
    blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]
    flat = json.dumps(blocks)
    assert '"Organization"' in flat and '"WebSite"' in flat


def test_product_page_jsonld_has_no_public_price(client):
    html = client.get("/catalog").get_data(as_text=True)
    slug = re.search(r'href="/products/([a-z0-9-]+)"', html).group(1)
    page = client.get(f"/products/{slug}").get_data(as_text=True)
    assert '"Product"' in page and '"BreadcrumbList"' in page
    assert '"offers"' not in page and '"price"' not in page
    assert not re.search(r"\$\d", page), "prices must be hidden from visitors who are not signed in"


def test_robots_and_sitemap(client):
    robots = client.get("/robots.txt").get_data(as_text=True)
    assert "Disallow: /account" in robots and "Disallow: /admin" in robots and "Sitemap:" in robots
    sitemap = client.get("/sitemap.xml")
    assert sitemap.status_code == 200 and "<urlset" in sitemap.get_data(as_text=True)
    assert "https://example.test/catalog" in sitemap.get_data(as_text=True)


def test_security_headers(client):
    resp = client.get("/")
    assert "default-src 'self'" in resp.headers["Content-Security-Policy"]
    assert resp.headers["X-Frame-Options"] == "DENY"


def test_private_pages_are_noindex(client):
    login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    assert 'content="noindex' in client.get("/admin/").get_data(as_text=True)


# ---- Auth and access control ----------------------------------------------
def test_post_without_csrf_is_rejected(client):
    assert client.post("/login", data={"email": "x@y.z", "password": "x"}).status_code == 403


def test_bad_login(client):
    assert login(client, ADMIN_EMAIL, "wrong-password-000").status_code == 401


def test_account_requires_login(client):
    resp = client.get("/account/")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_admin_hidden_from_buyers(client):
    register(client)
    assert client.get("/admin/").status_code == 404


def test_registration_creates_pending_org_without_pricing(client, db):
    resp = register(client)
    assert resp.status_code == 302
    org = db.execute("SELECT status FROM organizations WHERE name = 'State University Biochem Lab'").fetchone()
    assert org["status"] == "pending"
    page = client.get("/catalog").get_data(as_text=True)
    slug = re.search(r'href="/products/([a-z0-9-]+)"', page).group(1)
    assert "Add to cart" not in client.get(f"/products/{slug}").get_data(as_text=True)
    assert client.get("/account/cart").status_code in (302, 403)


def test_registration_rejects_po_box(client):
    resp = register(client, address_line1="PO Box 99")
    assert resp.status_code == 422 and "PO box" in resp.get_data(as_text=True)


# ---- Full flow: approve account, order, admin review, ship ---------------
def _approve_org(admin, db):
    org_id = db.execute("SELECT id FROM organizations WHERE name = 'State University Biochem Lab'").fetchone()[0]
    token = csrf(admin, f"/admin/organizations/{org_id}")
    # Missing checklist items: approval refused.
    admin.post(f"/admin/organizations/{org_id}/status", data={"_csrf": token, "status": "approved", "review_notes": "x"})
    assert db.execute("SELECT status FROM organizations WHERE id = ?", (org_id,)).fetchone()[0] == "pending"
    data = {"_csrf": token, "status": "approved", "review_notes": "EIN checked; PI confirmed by phone.",
            "check_org": "1", "check_address": "1", "check_contact": "1", "check_use": "1"}
    admin.post(f"/admin/organizations/{org_id}/status", data=data)
    assert db.execute("SELECT status FROM organizations WHERE id = ?", (org_id,)).fetchone()[0] == "approved"


def test_order_flow(app, db):
    buyer, admin = app.test_client(), app.test_client()
    register(buyer)
    login(admin, ADMIN_EMAIL, ADMIN_PASSWORD)
    _approve_org(admin, db)

    size_id = db.execute("SELECT id FROM product_sizes ORDER BY id LIMIT 1").fetchone()[0]
    buyer.post("/account/cart/add", data={"_csrf": csrf(buyer, "/account/"), "size_id": size_id, "qty": 2})
    assert "Continue to checkout" in buyer.get("/account/cart").get_data(as_text=True)

    token = csrf(buyer, "/account/checkout")
    # No attestation: refused.
    resp = buyer.post("/account/checkout", data={"_csrf": token, "po_number": "PO-1", "payment_method": "invoice_ach"})
    assert resp.status_code == 422
    resp = buyer.post("/account/checkout", data={"_csrf": token, "po_number": "PO-1", "payment_method": "invoice_ach",
                                                 "attest": "yes"})
    assert resp.status_code == 302
    order = db.execute("SELECT * FROM orders").fetchone()
    assert order["status"] == "under_review" and "first_order" in json.loads(order["flags"])
    assert db.execute("SELECT COUNT(*) FROM cart_items").fetchone()[0] == 0
    assert buyer.get(f"/account/orders/{order['order_number']}").status_code == 200

    num = order["order_number"]
    token = csrf(admin, f"/admin/orders/{num}")
    admin.post(f"/admin/orders/{num}/status", data={"_csrf": token, "status": "shipped", "tracking_number": "T1"})
    assert db.execute("SELECT status FROM orders").fetchone()[0] == "under_review"  # must be approved first
    admin.post(f"/admin/orders/{num}/status", data={"_csrf": token, "status": "approved"})
    admin.post(f"/admin/orders/{num}/status", data={"_csrf": token, "status": "shipped"})
    assert db.execute("SELECT status FROM orders").fetchone()[0] == "approved"  # tracking number required
    admin.post(f"/admin/orders/{num}/status", data={"_csrf": token, "status": "shipped", "tracking_number": "1Z999"})
    assert db.execute("SELECT status, tracking_number FROM orders").fetchone()[:] == ("shipped", "1Z999")

    actions = {r[0] for r in db.execute("SELECT action FROM audit_log")}
    assert {"org_registered", "order_placed", "order_approved", "order_shipped"} <= actions or \
        {"order_approved", "order_shipped"} <= actions


# ---- Admin catalog guards -------------------------------------------------
def test_admin_blocks_prohibited_copy_and_unverified_listing(client, db):
    login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    token = csrf(client, "/admin/products/new")
    base = {"_csrf": token, "name": "Test Peptide", "slug": "test-peptide", "category": "Reference standards",
            "purity_spec": "≥95% (HPLC)", "description": "Reference standard for assay development."}
    resp = client.post("/admin/products", data={**base, "description": "Best dosage for muscle growth"})
    assert resp.status_code == 422 and "Compliance" in resp.get_data(as_text=True)
    resp = client.post("/admin/products", data={**base, "active": "1"})
    assert resp.status_code == 422 and "verified" in resp.get_data(as_text=True)
    resp = client.post("/admin/products", data=base)
    assert resp.status_code == 302


def test_lot_release_requires_coa(client, db):
    login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    pid = db.execute("SELECT id FROM products LIMIT 1").fetchone()[0]
    token = csrf(client, f"/admin/products/{pid}")
    client.post(f"/admin/products/{pid}/lots", data={"_csrf": token, "lot_number": "L-NO-COA", "purity_result": "99%",
                                                      "test_lab": "Lab"})
    lot_id = db.execute("SELECT id FROM lots WHERE lot_number = 'L-NO-COA'").fetchone()[0]
    client.post(f"/admin/lots/{lot_id}/release", data={"_csrf": token, "released": "1"})
    assert db.execute("SELECT released FROM lots WHERE id = ?", (lot_id,)).fetchone()[0] == 0


def test_all_admin_pages_render(client, db):
    login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    pid = db.execute("SELECT id FROM products LIMIT 1").fetchone()[0]
    for path in ["/admin/", "/admin/organizations", "/admin/products", "/admin/products/new",
                 f"/admin/products/{pid}", "/admin/orders", "/admin/audit"]:
        assert client.get(path).status_code == 200, path
