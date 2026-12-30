---
type: session
date: 2026-12-24
title: "2026-12-24 (Slack push updates)"
summary: "send Slack updates for pushes to the pep channel. Only matching channel: #all-pep."
generated: true
cssclasses: [pep-note, pep-session]
---

# 2026-12-24 (Slack push updates)

- Asked: send Slack updates for pushes to the pep channel. Only matching channel: #all-pep.
- Done: GitHub Actions workflow posting each push (author, commits, compare link) to Slack via an incoming-webhook secret; message format tested locally with jq. Stopped at Step 0 on a WooCommerce/Stripe brief: site is Flask, not WooCommerce; Stripe approval for RUO peptides unconfirmed.
