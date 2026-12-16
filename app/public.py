"""Public pages: home, catalog, product pages, policies, robots.txt, sitemap.xml."""
from xml.sax.saxutils import escape

from flask import Blueprint, Response, abort, g, render_template, request

from . import seo
from .db import get_db

bp = Blueprint("public", __name__)

FAQ = [
    ("Who can buy from us?",
     "Only verified research organizations: universities, contract research organizations, biotech and "
     "pharmaceutical R&D labs, and government or nonprofit research institutes. We do not sell to individuals."),
    ("How are accounts verified?",
     "We confirm the organization, its tax ID, a physical institutional shipping address and a principal "
     "investigator or lab manager before the first order. Every account accepts a research-use attestation."),
    ("What does \"research use only\" mean here?",
     "Products are for in vitro and non-clinical laboratory research. They are not for use in humans or animals, "
     "as a drug, food, cosmetic or supplement, or for diagnostic purposes."),
    ("How do you document quality?",
     "Every lot is tested for identity and purity by an independent laboratory (HPLC and mass spectrometry). "
     "Certificates of analysis are available to verified accounts for each released lot."),
    ("How do I pay?",
     "Verified organizations order against a purchase order and pay by invoice through ACH or wire transfer."),
]


@bp.get("/")
def home():
    featured = get_db().execute(
        "SELECT slug, name, category, purity_spec, cas_number, sequence FROM products WHERE active = 1 "
        "ORDER BY name LIMIT 6"
    ).fetchall()
    latest_lots = get_db().execute(
        "SELECT l.lot_number, l.purity_result, l.test_lab, p.name, p.slug FROM lots l "
        "JOIN products p ON p.id = l.product_id WHERE l.released = 1 AND p.active = 1 "
        "ORDER BY l.created_at DESC, l.id DESC LIMIT 2"
    ).fetchall()
    product_count = get_db().execute("SELECT COUNT(*) FROM products WHERE active = 1").fetchone()[0]
    meta = seo.page_meta(path="/", jsonld=[seo.organization_ld(), seo.website_ld()])
    return render_template("pages/home.html", meta=meta, featured=featured, latest_lots=latest_lots,
                           product_count=product_count)


@bp.get("/catalog")
def catalog():
    db = get_db()
    q = request.args.get("q", "").strip()[:80]
    category = request.args.get("category", "").strip()[:60]
    where, params = ["active = 1"], []
    if q:
        where.append("(name LIKE ? OR cas_number LIKE ? OR sequence LIKE ?)")
        params += [f"%{q}%"] * 3
    if category:
        where.append("category = ?")
        params.append(category)
    products = db.execute(
        f"SELECT slug, name, category, purity_spec, cas_number, molecular_weight, sequence FROM products "
        f"WHERE {' AND '.join(where)} ORDER BY name", params,
    ).fetchall()
    categories = [r[0] for r in db.execute("SELECT DISTINCT category FROM products WHERE active = 1 ORDER BY category")]
    filtered = bool(q or category)
    jsonld = [seo.breadcrumb_ld([("Home", "/"), ("Catalog", "/catalog")])]
    if not filtered:
        jsonld.append(seo.item_list_ld(products))
    meta = seo.page_meta(
        title="Peptide catalog",
        description="Browse characterized research peptides with sequences, CAS numbers, molecular weights and "
                    "purity specifications. Pricing for verified research accounts.",
        path="/catalog", noindex=filtered, jsonld=jsonld,  # filtered results are thin duplicates
    )
    return render_template("pages/catalog.html", meta=meta, products=products, categories=categories,
                           q=q, category=category)


@bp.get("/products/<slug>")
def product(slug):
    db = get_db()
    p = db.execute("SELECT * FROM products WHERE slug = ? AND active = 1", (slug,)).fetchone()
    if p is None:
        abort(404)
    sizes = db.execute(
        "SELECT id, size_label, sku, price_cents, max_qty_per_order FROM product_sizes "
        "WHERE product_id = ? AND active = 1 ORDER BY price_cents", (p["id"],),
    ).fetchall()
    lots = db.execute(
        "SELECT lot_number, manufactured_on, purity_result, test_lab, coa_url FROM lots "
        "WHERE product_id = ? AND released = 1 ORDER BY manufactured_on DESC", (p["id"],),
    ).fetchall()
    title = p["name"] + (f" (CAS {p['cas_number']})" if p["cas_number"] else "")
    meta = seo.page_meta(
        title=title,
        description=f"{p['name']}: {p['purity_spec']} purity, {p['form'].lower()}. {p['description']}",
        path=f"/products/{slug}", og_type="product",
        jsonld=[seo.product_ld(p, sizes),
                seo.breadcrumb_ld([("Home", "/"), ("Catalog", "/catalog"), (p["name"], f"/products/{slug}")])],
    )
    return render_template("pages/product.html", meta=meta, p=p, sizes=sizes, lots=lots)


@bp.get("/research-use-policy")
def research_use():
    meta = seo.page_meta(title="Research-use policy",
                         description="Who we sell to, how accounts are verified, and the research-use terms every "
                                     "buyer accepts.",
                         path="/research-use-policy", jsonld=[seo.faq_ld(FAQ)])
    return render_template("pages/research_use.html", meta=meta, faq=FAQ)


@bp.get("/terms")
def terms():
    meta = seo.page_meta(title="Terms of sale", description="Terms of sale for verified research organizations.",
                         path="/terms")
    return render_template("pages/terms.html", meta=meta)


@bp.get("/about")
def about():
    meta = seo.page_meta(title="About us",
                         description="A B2B supplier of characterized synthetic peptides for laboratory research.",
                         path="/about")
    return render_template("pages/about.html", meta=meta)


@bp.get("/robots.txt")
def robots():
    body = "\n".join([
        "User-agent: *", "Disallow: /account", "Disallow: /admin", "Disallow: /login", "Disallow: /register",
        "Disallow: /catalog?", "", f"Sitemap: {seo.base_url()}/sitemap.xml", "",
    ])
    return Response(body, mimetype="text/plain")


@bp.get("/sitemap.xml")
def sitemap():
    base = seo.base_url()
    urls = [("/", None, "1.0"), ("/catalog", None, "0.9"), ("/research-use-policy", None, "0.6"),
            ("/about", None, "0.4"), ("/terms", None, "0.3")]
    for row in get_db().execute("SELECT slug, updated_at FROM products WHERE active = 1"):
        urls.append((f"/products/{row['slug']}", row["updated_at"][:10], "0.8"))
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, lastmod, pri in urls:
        lm = f"<lastmod>{lastmod}</lastmod>" if lastmod else ""
        lines.append(f"  <url><loc>{escape(base + loc)}</loc>{lm}<priority>{pri}</priority></url>")
    lines.append("</urlset>")
    return Response("\n".join(lines) + "\n", mimetype="application/xml")


@bp.app_context_processor
def nav_state():
    return {"current_path": request.path if request else "", "g": g}
