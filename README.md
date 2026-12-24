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

Stack: Python 3.13, Flask 3.1, Jinja2 templates, SQLite or Postgres (`app/schema.sql`), plain CSS, and small progressive-enhancement JavaScript (every feature works with JS off).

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
| `DATABASE_URL` | Postgres connection URL. When set, all data is stored there and `DB_PATH` is ignored |
| `DB_PATH` | SQLite file (default `data/pep.db`), used when `DATABASE_URL` is not set |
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

## Keeping data: Postgres

Without `DATABASE_URL` the app uses a SQLite file, which free hosting wipes. To keep sign-ups and orders:

1. Create a Postgres database (on Vercel: **Storage → Neon**, which adds `DATABASE_URL` to the project; or any provider).
2. If it was not added for you, set `DATABASE_URL` in the host's environment settings. Use the provider's *pooled* URL.
   Never commit it: it contains the database password.
3. Redeploy. The app creates its tables, the admin account and, if the catalog is empty, the sample products.

Things to know:
- Existing SQLite data is not copied over.
- Sample products load only into an empty catalog. Deactivate or replace them before real customers use the site.
- Leave `DEMO_BUYER_PASSWORD` unset on a real site: it creates an approved buyer account. On Render, also remove
  `--demo-buyer` from the start command.
- Changing `ADMIN_PASSWORD` later does not change an existing admin's password.
- Use a separate database for preview deployments, and turn on the provider's backups.

To run the tests on Postgres: `TEST_DATABASE_URL=postgresql://user@localhost/dbname pytest`.

## Deploy on Render

`render.yaml` is a Render Blueprint. In the Render dashboard choose **New → Blueprint**, pick this repo, and fill in the
values it asks for:

| Variable | What to enter |
| --- | --- |
| `ADMIN_EMAIL` | Your admin sign-in email |
| `ADMIN_PASSWORD` | A strong password, 12+ characters (never commit it) |
| `DEMO_BUYER_PASSWORD` | Password for the sample buyer `buyer@demo-lab.example` |
| `BASE_URL` | The site URL Render gives you, e.g. `https://pep-xxxx.onrender.com` |

`SECRET_KEY` is generated by Render. On start the app seeds the sample catalog and creates the admin account if it does
not exist, then runs gunicorn.

**Free plan limits:** no persistent disk, so the SQLite database resets on every deploy or restart (sign-ups and orders
are lost; the sample catalog and admin come back). For real use, move to a paid plan with a disk (see the comment in
`render.yaml`) or a managed Postgres database.

## Deploy on Vercel (demo hosting)

`api/index.py` and `vercel.json` let Vercel run the Flask app as a Python serverless function. On vercel.com choose
**Add New → Project**, import this repo (framework preset: Other), and add these environment variables before deploying:

| Variable | What to enter |
| --- | --- |
| `SECRET_KEY` | A long random string (e.g. from a password manager), kept private |
| `ADMIN_EMAIL` | Your admin sign-in email |
| `ADMIN_PASSWORD` | A strong password, 12+ characters (never commit it) |
| `DEMO_BUYER_PASSWORD` | Optional: password for the sample buyer `buyer@demo-lab.example` |
| `BASE_URL` | The site URL Vercel gives you, e.g. `https://pep-xxxx.vercel.app` |

**Limits without `DATABASE_URL`:** Vercel has no persistent disk. The SQLite database lives in `/tmp` and is rebuilt with the sample catalog and
admin account whenever a new instance starts, so sign-ups and orders do not last and may not appear across requests.
Use it for demos only; for real use, set `DATABASE_URL` (see *Keeping data: Postgres*).

## Stripe card payments (optional, off by default)

`app/payments.py` adds Stripe Checkout as an extra way to pay **an order an admin has already approved**. Invoice
(ACH or wire) stays the default, and card payment never skips account or order review. Card details are entered on
Stripe's hosted page and never reach this server.

To turn it on, set these in Vercel or Render (never in the repo):

| Variable | Value |
| --- | --- |
| `STRIPE_ENABLED` | `1` |
| `STRIPE_SECRET_KEY` | From Stripe → Developers → API keys (`sk_test_…` first, `sk_live_…` later) |
| `STRIPE_WEBHOOK_SECRET` | From Stripe → Developers → Webhooks, after adding the endpoint `https://YOUR-SITE/payments/stripe/webhook` with the event `checkout.session.completed` (`whsec_…`) |
| `STRIPE_CURRENCY` | Optional, default `usd` |

The admin dashboard's **Integrations** table shows whether Stripe is off, in test mode or live.

**Before going live:** get written confirmation that Stripe will accept this business. Research peptides may fall
under Stripe's restricted or prohibited categories, and accounts in those categories can be closed with funds held.
On Vercel's free setup the database does not persist, so a payment recorded by the webhook can be lost; use a
persistent database before taking real payments.
