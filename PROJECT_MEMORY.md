# Project memory

Read this first every session. Update it before every commit. Rules are in `CLAUDE.md`.

## Current state
- Compliance research done; full plan in the living doc (https://claude.ai/artifact/WeGfvuHTwprq5DJtaGcL88) with a summary in `docs/compliance-plan.md`.
- Website built in Python/Flask (`app/`): registration with attestation, admin account verification, gated pricing, cart, checkout (PO plus invoice, attestation on every order), order review queue, products, lots and CoA, audit log, SEO (meta, JSON-LD, sitemap, robots). 34 tests pass (`pytest`); a browser smoke test showed no console errors.
- UI restyled again (2026-12-18) to a light "lab reference" theme using clearhelix.foundable.app as a visual reference only (off-white background, deep purple #4a2a7c, black pill buttons, mono uppercase labels, white cards, purple-header age modal). No name, logo, images or copy taken. Fonts self-hosted in `app/static/fonts` (Inter, JetBrains Mono; SIL OFL). Replaces the 2026-12-16 dark theme.
- Public lot lookup at `/verify?lot=...` shows a released lot's test results.
- Age gate (2026-12-18): every page except the age page, terms, research-use policy, robots and sitemap redirects to `/age-verification` until the visitor enters a birthday showing 21+. Under-21 is blocked for the browser session. Registration requires a date of birth (21+), stored in `users.date_of_birth`. Self-declared, not ID verification.
- Seed catalog is SAMPLE data (6 peptides; CAS numbers, molecular weights and prices unverified, `data_verified = 0`).
- Render Blueprint (`render.yaml`, 2026-12-18): free web service, gunicorn, seeds sample data and admin on start. Admin email/password and demo buyer password are entered in the Render dashboard, not committed. Free plan has no disk, so data resets on each deploy/restart.
- Vercel setup (`api/index.py`, `vercel.json`, `.vercelignore`, 2026-12-18): Flask as a serverless function; SQLite in /tmp, reseeded per instance, so user data does not persist (demo only). Owner imports the repo on vercel.com and sets SECRET_KEY, ADMIN_EMAIL, ADMIN_PASSWORD, BASE_URL there.
- Optional Stripe card payments (`app/payments.py`, 2026-12-24): off unless STRIPE_ENABLED=1 plus secret key and webhook secret; offered only for admin-approved orders via Stripe hosted Checkout; webhook verified by signature marks the order paid. Admin dashboard shows Integrations status.
- Slack push notifications (`.github/workflows/slack-push.yml`, 2026-12-24): posts each push to main to Slack #all-pep via the repo secret SLACK_WEBHOOK_URL (owner adds it); skips if unset.
- Obsidian vault (`obsidian/`, 2026-12-30): generated from this file by `tools/obsidian_sync.py`; Bases grid/table views in `Pep.base`, dashboard `Home.md`; GitHub workflow regenerates it when this file changes. UI: CSS snippet `obsidian/.obsidian/snippets/pep.css` (site colors, hero, stat tiles, card grid, per-type note badges), enabled via `appearance.json`.
- Code is on GitHub: https://github.com/Tfarmonov/pep (public, default branch `main`), pushed 2026-12-18.
- Clickable static demo (sample data, simulated forms, opens on the age gate): https://claude.ai/artifact/3enbbHCVambybcNCUh6ubs (private to owner). Has a demo admin sign-in (given to the owner in chat, not stored here); it is a client-side check in a static page, not real security, and not an account in any real database.

## Key decisions
| Date | Decision | Why |
| --- | --- | --- |
| 2026-12-15 | Business model: B2B research supplier to verified labs, not a consumer store | FDA's 2026 warning letters targeted consumer "research peptide" sellers despite RUO disclaimers |
| 2026-12-15 | Compounder supply only after counsel confirms peptide eligibility | 503A bulks-list status of many peptides is still unsettled |
| 2026-12-16 | Repo should be private | Compliance notes are internal planning |
| 2026-12-18 | Minimum age 21, birthday entry (month/day/year), gate on all pages | Owner's request |
| 2026-12-18 | Owner created the repo as **public** (supersedes the row above) | Owner's choice; contents were checked for secrets before the first push |
| 2026-12-16 | Website stack: Python 3.13 + Flask, Jinja2, SQLite, plain CSS, minimal JS | Owner asked for Python instead of the first Node.js draft |
| 2026-12-16 | No card payments; PO + invoice (ACH/wire) only; every order manually reviewed | Compliance plan: processors restrict peptides; manual review limits diversion |
| 2026-12-16 | Borrow only the reference site's visual style, not its consumer patterns (public prices, sale banners, reconstitution solution, add-to-cart for anyone) | Those patterns conflict with the B2B compliance plan |
| 2026-12-16 | Product JSON-LD has no Offer/price | Prices are visible only to verified accounts |
| 2026-12-18 | Host on Render (Blueprint in repo), free plan to start | Owner connected Render; Pages cannot run Flask |
| 2026-12-30 | Obsidian grid is generated from `PROJECT_MEMORY.md` (one-way); the memory file stays the single source of truth | Avoids two places to edit; CLAUDE.md already makes the memory file the hand-off record |
| 2026-12-24 | Stripe added as an optional, default-off slot; card only after admin approval of the order | Owner asked for a Stripe integration point; compliance plan (2026-12-16) chose invoice-only because processors restrict peptides, so card stays off until Stripe confirms in writing |
| 2026-12-18 | Switch to Vercel for demo hosting (supersedes Render as the first choice) | Owner's request; no Render API access from the session |
| 2026-12-18 | UI reference switched to clearhelix.foundable.app (style only) | Owner's request |
| 2026-12-18 | Age gate is a server-side redirect styled as a modal, not a client-side overlay | Content is not sent to visitors who have not passed the gate |

## Open questions / next steps
- [ ] Owner: create a Slack incoming webhook for #all-pep and add it as GitHub repo secret SLACK_WEBHOOK_URL
- [ ] Before turning Stripe on: written confirmation from Stripe that RUO peptides are accepted; persistent database (payments recorded on Vercel's /tmp DB can be lost)
- [ ] Age gate blocks search engines from indexing gated pages (SEO trade-off); decide if that is acceptable
- [ ] Ask counsel whether self-declared age is enough or ID-based age verification is needed
- [ ] Decide whether the repo stays public (compliance notes and memory file are visible to anyone)
- [ ] Owner chose Vercel (2026-12-18): import the repo on vercel.com, set env vars, then set `BASE_URL` (Render Blueprint kept as an alternative)
- [ ] Decide on persistent storage (paid disk or Postgres) before collecting real sign-ups
- [ ] `CNAME` (pep.com) is for GitHub Pages, which cannot run the app; remove it or point a domain the owner controls at Render
- [ ] Verify or replace sample catalog data, then set `data_verified`; real CoAs from an independent lab
- [ ] Choose the real company name, domain and contact details (`SITE_NAME`, `BASE_URL`)
- [ ] Before launch: Postgres or managed DB, email notifications (order received/approved), password reset, gunicorn + HTTPS hosting, backups, attorney review of terms and the research-use policy
- [ ] Retain an FDA regulatory attorney; work through the questions in `docs/compliance-plan.md`
- [ ] Verify warning-letter names and dates against FDA's warning letter database
- [ ] Check current eCFR text of 21 CFR 201.125
- [ ] Not yet researched: FTC advertising rules, state law, import alerts, controlled-substance and anti-doping screening, insurance
- [ ] Pending decision: also research a niche e-commerce alternative? (needs budget, risk appetite, owner's edge)

## Session log
Newest first.

### 2026-12-30 (Obsidian UI)
- Asked: "give me obsidian a UI".
- Done: vault theme snippet matching the website, styled dashboard (hero, stat tiles, grid, open tasks), type badges on notes via `cssclasses`. Previewed hero/tiles/cards with the same CSS in a browser; not checked inside Obsidian itself. Bases CSS class names are not a documented API (may need adjusting).

### 2026-12-30 (Obsidian grid)
- Asked: a grid system in Obsidian that updates as more context is added to the database (taken to mean `PROJECT_MEMORY.md`).
- Done: `tools/obsidian_sync.py` turns decisions, tasks, sessions and changes into notes with properties; `obsidian/Pep.base` shows a Grid (cards) and tables; `Home.md` dashboard with plain tables; workflow regenerates on change. Checked: all frontmatter and the .base file parse as YAML; adding a decision to a test copy added a note.

### 2026-12-24 (Slack push updates)
- Asked: send Slack updates for pushes to the pep channel. Only matching channel: #all-pep.
- Done: GitHub Actions workflow posting each push (author, commits, compare link) to Slack via an incoming-webhook secret; message format tested locally with jq. Stopped at Step 0 on a WooCommerce/Stripe brief: site is Flask, not WooCommerce; Stripe approval for RUO peptides unconfirmed.

### 2026-12-24 (Stripe slot, zip)
- Asked: a zip of the project (sent; Gmail blocks it because it contains a .js file, suggested GitHub download link or Drive); then "add a place for a stripe integration".
- Done: `app/payments.py` (Stripe Checkout for approved orders, signed webhook), order payment columns via migration, buyer "Pay by card" box, admin payment status and Integrations table, CSP allows checkout.stripe.com only when enabled, 4 tests (38 total pass), README section.

### 2026-12-18 (Vercel crash fix)
- First Vercel deploy failed at runtime (FUNCTION_INVOCATION_FAILED): `create_app` created `instance/` inside the read-only code directory. Removed that line (the folder was unused); reproduced the crash and the fix on a read-only copy as a non-root user.

### 2026-12-18 (Vercel)
- Asked: "now set it up" (Render), then "lets just use vercel".
- Render could not be set up from the session (no connector; API key form unavailable). Created a personal cloud environment "pep" for this repo (owner approved).
- Added Vercel entry point and config; tested the entry point locally with production settings (gate, admin login, static files). Deploying needs the owner to import the repo on vercel.com.

### 2026-12-18 (Render)
- Asked: why the site is not visible on GitHub Pages; then "render is now connected".
- Done: explained Pages serves static files only. Added `render.yaml`, gunicorn, `DEMO_BUYER_PASSWORD` support in seeding, README deploy steps. Ran the Render start command locally with production settings: gate, admin login and dashboard worked.

### 2026-12-18 (light restyle and demo)
- Asked: match the UI to clearhelix.foundable.app; then "set the website so that I can demo it, give me an admin login".
- Done: rewrote `site.css` (light theme), layout, home, catalog, product card, product page and the age modal; new Inter/JetBrains Mono fonts; `/verify` lot lookup; tests now 34. Rebuilt the static demo artifact so it opens on the age gate and has a demo admin sign-in.
- Correction: three change-log rows had been placed in the Key decisions table on 2026-12-18; moved to the Change log.

### 2026-12-18 (age verification)
- Asked: login plus an age verification page (21+, enter birthday); restyle to match clearhelix.foundable.app.
- Done: age gate module `app/age.py`, birthday fields on sign-up, `date_of_birth` column with an automatic migration for existing databases, 9 new tests (33 total pass).

### 2026-12-18
- Asked: where the project is stored; spin up a working model; then push to the new GitHub repo.
- Done: built a clickable static preview of 57 pages (visitor, buyer, admin views) from the real app and saved it as a private artifact. Connected the local repo to Tfarmonov/pep, rebased local commits onto its initial README commit, pushed to `main`.

### 2026-12-16 (UI restyle)
- Asked: use gentlemanaminos.com as a UI reference. Allowed that host in the environment network settings to view it.
- Done: new dark theme stylesheet, self-hosted fonts, two-column hero with latest released lots, catalog as product cards, chips on product pages. Tests pass; browser check showed no console errors.

### 2026-12-16 (website)
- Asked: build the website following the compliance doc: login, account creation, cart, buyer pages, SEO with schema, JS, admin backend. Then: "do it in all of the proper languages" → Python.
- Done: discarded an uncommitted Node.js draft; built a Flask app with Jinja2 templates, SQL schema, CSS, progressive-enhancement JS, JSON-LD and XML sitemap. Added tests. Fixed two bugs found by the tests: an empty CSRF token was accepted when no session existed; empty product form/storage fields crashed product creation.

### 2026-12-16
- Asked: create GitHub repo `pep`; then set up startup files and a memory file.
- Done: GitHub refused repo creation from the session (403). Built local repo with `README.md`, `docs/compliance-plan.md`, `CLAUDE.md`, `PROJECT_MEMORY.md`, `.gitignore`.

### 2026-12-15
- Asked: a doc to build the RUO peptide company out compliantly. Also floated: research a profitable niche e-commerce opportunity instead.
- Done: compliance build-out plan published as a living doc (bottom line, business model, FDA framework, KYC, marketing do/don't, sourcing, payments, entity/insurance, roadmap, counsel questions, sources). Overall confidence MEDIUM (~65%).

### 2026-12-12
- Asked: start research on peptide company compliance, especially RUO companies.
- Done: first-pass research on 2026 FDA warning letters, RUO labeling rule (21 CFR 809.10(c)), compounding status (BPC-157, 503A), payment processor restrictions.

## Change log
| Date | File | Change |
| --- | --- | --- |
| 2026-12-30 | `obsidian/.obsidian/snippets/pep.css`, `obsidian/.obsidian/appearance.json`, `tools/obsidian_sync.py` | Created: vault theme; styled dashboard and note badges |
| 2026-12-30 | `tools/obsidian_sync.py`, `.github/workflows/obsidian-sync.yml`, `obsidian/` | Created: Obsidian vault generator, sync workflow, generated vault |
| 2026-12-30 | `CLAUDE.md`, `README.md`, `.gitignore` | Sync step in memory rules; Obsidian docs; ignore Obsidian workspace files |
| 2026-12-24 | `.github/workflows/slack-push.yml` | Created: Slack update on every push to main |
| 2026-12-24 | `app/payments.py`, `tests/test_payments.py` | Created: optional Stripe card payments |
| 2026-12-24 | `app/__init__.py`, `app/db.py`, `app/security.py`, `requirements.txt`, `account/order.html`, `admin/order.html`, `admin/dashboard.html`, `README.md` | Stripe config, migration, CSRF/CSP exceptions, templates, docs |
| 2026-12-18 | `app/__init__.py` | Removed unused `instance/` mkdir (crashed on Vercel's read-only filesystem) |
| 2026-12-18 | `api/index.py`, `vercel.json`, `.vercelignore` | Created: Vercel deployment |
| 2026-12-18 | `README.md` | Vercel deploy steps |
| 2026-12-18 | `render.yaml` | Created: Render Blueprint |
| 2026-12-18 | `requirements.txt`, `app/seed.py`, `README.md` | gunicorn; demo buyer password from env; deploy docs |
| 2026-12-18 | `app/static/css/site.css`, `layout.html`, `pages/home.html`, `pages/catalog.html`, `pages/product.html`, `pages/age_verification.html` | Rewritten for the light theme |
| 2026-12-18 | `pages/_product_card.html`, `pages/_vials.html`, `pages/_lot_search.html`, `pages/verify.html` | Created |
| 2026-12-18 | `app/public.py`, `app/__init__.py` | `/verify` route, card/lot queries, inline SVG icons |
| 2026-12-18 | `app/static/fonts/*` | Inter + JetBrains Mono added; Archivo, Poppins, IBM Plex Mono removed |
| 2026-12-18 | `tests/test_public.py` | Created: `/verify` test |
| 2026-12-18 | `app/age.py`, `pages/age_verification.html`, `pages/_birthday_fields.html`, `tests/test_age.py` | Created: age gate |
| 2026-12-18 | `app/schema.sql`, `app/db.py`, `app/compliance.py`, `app/auth.py`, `app/security.py`, `app/__init__.py`, `layout.html`, `register.html`, `site.css`, `tests/conftest.py` | Date of birth, migration, gate wiring |
| 2026-12-18 | `PROJECT_MEMORY.md` | Recorded GitHub push, public repo, preview link |
| 2026-12-16 | `app/static/css/site.css`, `app/static/fonts/` | Dark theme; self-hosted fonts |
| 2026-12-16 | `app/templates/layout.html`, `pages/home.html`, `pages/catalog.html`, `pages/product.html`, `pages/_product_card.html` | Restyled header, hero, catalog cards, product chips |
| 2026-12-16 | `app/public.py` | Home shows latest released lots and product count; catalog passes sequences |
| 2026-12-16 | `.gitignore` | Ignore `*.bundle` backups |
| 2026-12-16 | `app/` (`__init__.py`, `db.py`, `schema.sql`, `compliance.py`, `security.py`, `seo.py`, `public.py`, `auth.py`, `account.py`, `admin.py`, `seed.py`) | Created: Flask application |
| 2026-12-16 | `app/templates/` (layout, pages, account, admin) | Created: Jinja2 templates |
| 2026-12-16 | `app/static/` (`css/site.css`, `js/site.js`, `favicon.svg`, `coa/sample-coa.html`) | Created |
| 2026-12-16 | `tests/` | Created: 24 tests |
| 2026-12-16 | `wsgi.py`, `requirements.txt`, `requirements-dev.txt`, `data/.gitkeep` | Created |
| 2026-12-16 | `.gitignore` | Added Python entries |
| 2026-12-16 | `README.md` | Added website overview, run instructions, configuration |
| 2026-12-16 | `CLAUDE.md` | Created: project instructions and memory protocol |
| 2026-12-16 | `PROJECT_MEMORY.md` | Created: memory file |
| 2026-12-16 | `.gitignore` | Created |
| 2026-12-16 | `README.md` | Added links to memory and instructions |
| 2026-12-16 | `README.md`, `docs/compliance-plan.md` | Created (initial commit) |
