"""`flask --app app seed`: load SAMPLE catalog data and create the admin account.

    ADMIN_EMAIL=you@yourco.com ADMIN_PASSWORD='long-password' flask --app app seed
    flask --app app seed --demo-buyer      # also create an approved demo lab account

Sample product data (sequences, CAS numbers, molecular weights, prices) is stored with
data_verified = 0. Verify every value against supplier documentation before going live.
"""
import os
import secrets

import click
from werkzeug.security import generate_password_hash

from .compliance import ATTESTATION_VERSION
from .db import audit, connect, init_schema, lock_setup

PRODUCTS = [
    dict(slug="substance-p", name="Substance P", category="Neuropeptides", sequence="RPKPQQFFGLM-NH2",
         cas_number="33507-63-0", molecular_formula="C63H98N18O13S", molecular_weight="1347.6 g/mol",
         purity_spec="≥95% (HPLC)",
         description="Undecapeptide of the tachykinin family. Used as a reference ligand in NK1 receptor binding "
                     "and signaling assays.",
         sizes=[("1 mg", "SP-1MG", 4900), ("5 mg", "SP-5MG", 17900)]),
    dict(slug="bradykinin", name="Bradykinin", category="Vasoactive peptides", sequence="RPPGFSPFR",
         cas_number="58-82-2", molecular_formula="C50H73N15O11", molecular_weight="1060.2 g/mol",
         purity_spec="≥95% (HPLC)",
         description="Nonapeptide of the kinin system. Used as a B2 receptor agonist in in vitro vascular and cell "
                     "signaling studies.",
         sizes=[("5 mg", "BK-5MG", 5900), ("25 mg", "BK-25MG", 19900)]),
    dict(slug="angiotensin-ii-human", name="Angiotensin II, human", category="Vasoactive peptides",
         sequence="DRVYIHPF", cas_number="4474-91-3", molecular_formula="C50H71N13O12",
         molecular_weight="1046.2 g/mol", purity_spec="≥97% (HPLC)",
         description="Octapeptide of the renin-angiotensin system. Used in AT1 and AT2 receptor binding and "
                     "cell-based signaling assays.",
         sizes=[("5 mg", "ANG2-5MG", 6900), ("25 mg", "ANG2-25MG", 22900)]),
    dict(slug="leu-enkephalin", name="Leu-Enkephalin", category="Neuropeptides", sequence="YGGFL",
         cas_number="58822-25-6", molecular_formula="C28H37N5O7", molecular_weight="555.6 g/mol",
         purity_spec="≥98% (HPLC)",
         description="Endogenous opioid pentapeptide. Used as a delta-opioid receptor reference ligand in binding "
                     "and enzymatic stability assays.",
         sizes=[("10 mg", "LENK-10MG", 3900), ("50 mg", "LENK-50MG", 12900)]),
    dict(slug="amyloid-beta-1-42-human", name="Amyloid-β (1-42), human", category="Neurodegeneration research",
         sequence="DAEFRHDSGYEVHHQKLVFFAEDVGSNKGAIIGLMVGGVVIA", cas_number="107761-42-2",
         molecular_formula="C203H311N55O60S", molecular_weight="4514.0 g/mol", purity_spec="≥95% (HPLC)",
         description="Full-length 42-residue amyloid-β peptide. Used in in vitro aggregation, fibril formation and "
                     "oligomer characterization studies.",
         sizes=[("0.5 mg", "AB42-05MG", 12900), ("1 mg", "AB42-1MG", 21900)]),
    dict(slug="neuropeptide-y-human", name="Neuropeptide Y, human", category="Neuropeptides",
         sequence="YPSKPDNPGEDAPAEDMARYYSALRHYINLITRQRY-NH2", cas_number="90880-35-6",
         molecular_formula="C189H285N55O57S", molecular_weight="4271.7 g/mol", purity_spec="≥95% (HPLC)",
         description="36-residue amidated peptide of the pancreatic polypeptide family. Used in Y-receptor binding "
                     "and second-messenger assays.",
         sizes=[("0.5 mg", "NPY-05MG", 11900), ("1 mg", "NPY-1MG", 19900)]),
]

DEMO_BUYER_EMAIL = "buyer@demo-lab.example"


def seed(db, demo_buyer=False, echo=print):
    init_schema(db)
    with db:
        lock_setup(db)
        # Only into an empty catalog: once real products exist, a restart must not bring samples back.
        load_samples = db.execute("SELECT 1 FROM products LIMIT 1").fetchone() is None
        for p in PRODUCTS if load_samples else ():
            db.execute(
                "INSERT INTO products (slug, name, category, sequence, cas_number, molecular_formula, molecular_weight, "
                "purity_spec, description, active, data_verified) VALUES (?,?,?,?,?,?,?,?,?,1,0) "
                "ON CONFLICT(slug) DO NOTHING",
                (p["slug"], p["name"], p["category"], p["sequence"], p["cas_number"], p["molecular_formula"],
                 p["molecular_weight"], p["purity_spec"], p["description"]),
            )
            pid = db.execute("SELECT id FROM products WHERE slug = ?", (p["slug"],)).fetchone()[0]
            for label, sku, cents in p["sizes"]:
                db.execute("INSERT INTO product_sizes (product_id, size_label, sku, price_cents, max_qty_per_order) "
                           "VALUES (?,?,?,?,5) ON CONFLICT(sku) DO NOTHING", (pid, label, sku, cents))
            lot_no = f"SAMPLE-{p['sizes'][0][1].split('-')[0]}-0001"
            db.execute(
                "INSERT INTO lots (product_id, lot_number, manufactured_on, purity_result, test_lab, coa_url, released) "
                "VALUES (?,?, '2026-11-01', 'SAMPLE: not a real result', 'SAMPLE: independent lab TBD', "
                "'/static/coa/sample-coa.html', 1) ON CONFLICT(lot_number) DO NOTHING", (pid, lot_no),
            )
    echo(f"Seeded {len(PRODUCTS)} sample products (data_verified = 0)." if load_samples
         else "Catalog already has products; sample products not loaded.")

    def missing(email):
        return db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone() is None

    # Each account is checked twice: cheaply first, then again under the lock in case another process just made it.
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@example.com").strip().lower()
    if missing(admin_email):
        password = os.environ.get("ADMIN_PASSWORD") or secrets.token_urlsafe(18)
        if len(password) < 12:
            raise click.ClickException("ADMIN_PASSWORD must be at least 12 characters")
        password_hash = generate_password_hash(password)
        with db:
            lock_setup(db)
            created = missing(admin_email)
            if created:
                cur = db.execute("INSERT INTO users (email, password_hash, full_name, role) VALUES (?,?,?, 'admin')",
                                 (admin_email, password_hash, "Administrator"))
                audit(db, None, "admin_created", "user", cur.lastrowid, {"email": admin_email})
        echo(f"Admin account: {admin_email}")
        if created and not os.environ.get("ADMIN_PASSWORD"):
            echo(f"Generated admin password (shown once; change it after first sign-in): {password}")

    if demo_buyer and missing(DEMO_BUYER_EMAIL):
        password = os.environ.get("DEMO_BUYER_PASSWORD") or secrets.token_urlsafe(18)
        password_hash = generate_password_hash(password)
        with db:
            lock_setup(db)
            created = missing(DEMO_BUYER_EMAIL)
            if created:
                cur = db.execute(
                    """INSERT INTO organizations (name, org_type, tax_id, address_line1, city, state, postal_code, country,
                       pi_name, pi_email, research_description, status, attestation_version, attested_at, review_notes,
                       reviewed_at) VALUES ('Demo University Biochemistry Lab', 'university', '00-0000000',
                       '100 Demo Science Way', 'Boston', 'MA', '02115', 'US', 'Dr. Demo PI', 'pi@demo-lab.example',
                       'DEMO ACCOUNT: receptor binding assays in cultured cell lines for method development.', 'approved',
                       ?, datetime('now'), 'Demo account created by seed command', datetime('now'))""",
                    (ATTESTATION_VERSION,),
                )
                db.execute("INSERT INTO users (email, password_hash, full_name, organization_id) VALUES (?,?,?,?)",
                           (DEMO_BUYER_EMAIL, password_hash, "Demo Buyer", cur.lastrowid))
        if created:
            echo(f"Demo buyer: {DEMO_BUYER_EMAIL}" + ("" if os.environ.get("DEMO_BUYER_PASSWORD") else f" / {password}"))


def register_cli(app):
    @app.cli.command("seed")
    @click.option("--demo-buyer", is_flag=True, help="Also create an approved demo lab account.")
    def seed_command(demo_buyer):
        """Load sample catalog data and create the admin account."""
        db = connect(app.config["DATABASE"])
        try:
            seed(db, demo_buyer=demo_buyer, echo=click.echo)
        finally:
            db.close()
