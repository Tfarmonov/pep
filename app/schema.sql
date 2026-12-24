-- pep database schema, in SQLite's dialect (app/postgres.py translates it for Postgres). Applied on every start; all statements are idempotent.
-- Dates are UTC text from datetime('now'): 'YYYY-MM-DD HH:MM:SS'.

PRAGMA foreign_keys = ON;

-- Buyer organizations. Ordering is allowed only when status = 'approved'.
CREATE TABLE IF NOT EXISTS organizations (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  org_type TEXT NOT NULL,
  tax_id TEXT NOT NULL,
  website TEXT,
  address_line1 TEXT NOT NULL,
  address_line2 TEXT,
  city TEXT NOT NULL,
  state TEXT NOT NULL,
  postal_code TEXT NOT NULL,
  country TEXT NOT NULL DEFAULT 'US',
  pi_name TEXT NOT NULL,
  pi_email TEXT NOT NULL,
  research_description TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected','suspended')),
  free_email_flag INTEGER NOT NULL DEFAULT 0,
  attestation_version TEXT NOT NULL,
  attested_at TEXT NOT NULL,
  review_notes TEXT,
  reviewed_by INTEGER,
  reviewed_at TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY,
  email TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,
  full_name TEXT NOT NULL,
  job_title TEXT,
  phone TEXT,
  date_of_birth TEXT,
  role TEXT NOT NULL DEFAULT 'buyer' CHECK (role IN ('buyer','admin')),
  organization_id INTEGER REFERENCES organizations(id),
  last_login_at TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- A product can be active only after its technical data is verified (enforced in admin).
CREATE TABLE IF NOT EXISTS products (
  id INTEGER PRIMARY KEY,
  slug TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  category TEXT NOT NULL,
  sequence TEXT,
  cas_number TEXT,
  molecular_formula TEXT,
  molecular_weight TEXT,
  purity_spec TEXT NOT NULL,
  form TEXT NOT NULL DEFAULT 'Lyophilized powder',
  storage TEXT NOT NULL DEFAULT 'Store at -20 °C, desiccated',
  description TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1,
  data_verified INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS product_sizes (
  id INTEGER PRIMARY KEY,
  product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  size_label TEXT NOT NULL,
  sku TEXT NOT NULL UNIQUE,
  price_cents INTEGER NOT NULL CHECK (price_cents >= 0),
  max_qty_per_order INTEGER NOT NULL DEFAULT 10,
  active INTEGER NOT NULL DEFAULT 1
);

-- Manufacturing lots. A lot is shown to buyers only when released, and release requires a CoA.
CREATE TABLE IF NOT EXISTS lots (
  id INTEGER PRIMARY KEY,
  product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  lot_number TEXT NOT NULL UNIQUE,
  manufactured_on TEXT,
  purity_result TEXT NOT NULL,
  test_lab TEXT NOT NULL,
  coa_url TEXT,
  released INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS cart_items (
  id INTEGER PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  size_id INTEGER NOT NULL REFERENCES product_sizes(id) ON DELETE CASCADE,
  qty INTEGER NOT NULL CHECK (qty > 0),
  UNIQUE (user_id, size_id)
);

-- Every order starts under_review; an admin approves it before it ships.
CREATE TABLE IF NOT EXISTS orders (
  id INTEGER PRIMARY KEY,
  order_number TEXT NOT NULL UNIQUE,
  organization_id INTEGER NOT NULL REFERENCES organizations(id),
  user_id INTEGER NOT NULL REFERENCES users(id),
  status TEXT NOT NULL CHECK (status IN ('under_review','approved','shipped','cancelled')),
  po_number TEXT NOT NULL,
  payment_method TEXT NOT NULL CHECK (payment_method IN ('invoice_ach','invoice_wire')),
  ship_to TEXT NOT NULL,
  end_use_attested_at TEXT NOT NULL,
  subtotal_cents INTEGER NOT NULL,
  flags TEXT NOT NULL DEFAULT '[]',
  admin_notes TEXT,
  tracking_number TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS order_items (
  id INTEGER PRIMARY KEY,
  order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  product_id INTEGER NOT NULL,
  product_name TEXT NOT NULL,
  size_label TEXT NOT NULL,
  sku TEXT NOT NULL,
  unit_price_cents INTEGER NOT NULL,
  qty INTEGER NOT NULL,
  lot_number TEXT
);

-- Append-only record of verification decisions, orders and catalog changes.
CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY,
  actor_user_id INTEGER,
  action TEXT NOT NULL,
  entity TEXT NOT NULL,
  entity_id INTEGER,
  details TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_orders_org ON orders(organization_id, created_at);
CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_log(entity, entity_id);
