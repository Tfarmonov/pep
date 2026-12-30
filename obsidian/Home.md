---
generated: true
---

# Pep project dashboard

> Generated from `PROJECT_MEMORY.md` by `tools/obsidian_sync.py`. Edit the memory file, not these notes.

## Grid

![[Pep.base#Grid]]

## Counts

| Type | Notes |
| --- | --- |
| decision | 15 |
| task | 16 |
| session | 14 |
| change | 34 |

## Open tasks

- [[01 Owner create a Slack incoming webhook for all-pep and add it]]
- [[02 Before turning Stripe on written confirmation from Stripe th]]
- [[03 Age gate blocks search engines from indexing gated pages SEO]]
- [[04 Ask counsel whether self-declared age is enough or ID-based]]
- [[05 Decide whether the repo stays public compliance notes and me]]
- [[06 Owner chose Vercel 2026-12-18 import the repo on vercelcom s]]
- [[07 Decide on persistent storage paid disk or Postgres before co]]
- [[08 CNAME pepcom is for GitHub Pages which cannot run the app re]]
- [[09 Verify or replace sample catalog data then set data_verified]]
- [[10 Choose the real company name domain and contact details SITE]]
- [[11 Before launch Postgres or managed DB email notifications ord]]
- [[12 Retain an FDA regulatory attorney work through the questions]]
- [[13 Verify warning-letter names and dates against FDAs warning l]]
- [[14 Check current eCFR text of 21 CFR 201125]]
- [[15 Not yet researched FTC advertising rules state law import al]]
- [[16 Pending decision also research a niche e-commerce alternativ]]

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
- Obsidian vault (`obsidian/`, 2026-12-30): generated from this file by `tools/obsidian_sync.py`; Bases grid/table views in `Pep.base`, dashboard `Home.md`; GitHub workflow regenerates it when this file changes.
- Code is on GitHub: https://github.com/Tfarmonov/pep (public, default branch `main`), pushed 2026-12-18.
- Clickable static demo (sample data, simulated forms, opens on the age gate): https://claude.ai/artifact/3enbbHCVambybcNCUh6ubs (private to owner). Has a demo admin sign-in (given to the owner in chat, not stored here); it is a client-side check in a static page, not real security, and not an account in any real database.

