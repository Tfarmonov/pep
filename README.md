# pep

Research-use-only (RUO) peptide supply company, built as a B2B supplier to verified research buyers (universities, CROs, biotech labs).

## Website (Python / Flask)

A B2B ordering site built around the compliance plan:

- **Accounts:** organizations register with a research-use attestation. Every account starts *pending*; an admin verifies it before pricing or ordering opens. Free email domains are flagged and PO boxes are refused.
- **Buyer pages:** cart, checkout (PO number, invoice by ACH or wire, an attestation on every order), order history, certificates of analysis, profile and password.
- **Admin backend** (`/admin`): account verification checklist, an order review queue (every order is reviewed before it ships; a tracking number is required to ship), products, sizes, lots (a lot can be released only once its CoA is attached) and an append-only audit log.
- **Compliance guards:** product copy is checked for dosing, injection, health and performance language, and for products named in FDA's 2026 warning letters. A product can only be listed once its technical data is verified.
- **SEO:** per-page titles, descriptions, canonical URLs and Open Graph tags. JSON-LD for Organization, WebSite, BreadcrumbList, Product (without public prices), ItemList and FAQPage. Plus `robots.txt` and `sitemap.xml`. Private pages are `noindex`.
- **Security:** hashed passwords, CSRF tokens on every form, rate-limited login and registration, a strict Content-Security-Policy, and session-fixation protection.

Stack: Python 3.13, Flask 3.1, Jinja2 templates, SQLite (`app/schema.sql`), plain CSS, and small progressive-enhancement JavaScript (every feature works with JS off).

### Run locally

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
flask --app app seed --demo-buyer   # sample catalog + admin account (+ an approved demo buyer)
flask --app app run                 # http://localhost:5000
pytest                              # test suite
```

The seed command prints any generated passwords once. To choose the admin login yourself, set `ADMIN_EMAIL` and `ADMIN_PASSWORD` (12 characters or more) before seeding.

### Configuration (environment variables)

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Session signing key. Required when `APP_ENV=production` |
| `APP_ENV` | Set to `production` to turn on secure cookies and require `SECRET_KEY` |
| `BASE_URL` | Public site URL, used for canonical links, the sitemap and JSON-LD |
| `SITE_NAME` | Display name (default "Pep Research Supply", a placeholder) |
| `DB_PATH` | SQLite file (default `data/pep.db`) |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Admin account created by `flask --app app seed` |
| `TRUST_PROXY` | Set to `1` behind a reverse proxy |

Production: run behind HTTPS with a WSGI server, for example `gunicorn wsgi:app` (not yet in `requirements.txt`).

> **Sample data:** the six seeded products, their CAS numbers, molecular weights, prices and lots are placeholders, marked unverified on every page. Replace or verify them before launch.

## Docs

- [Compliance build-out plan](docs/compliance-plan.md): business model, FDA framework, customer verification, marketing rules, sourcing, payments, launch roadmap.

> Research notes, not legal advice. Have an FDA regulatory attorney review before launch.

## Working in this repo
- `PROJECT_MEMORY.md`: project memory (current state, decisions, session log, change log). Read first, update every session.
- `CLAUDE.md`: instructions and conventions for contributors and Claude sessions.
