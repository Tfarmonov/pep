# Project memory

Read this first every session. Update it before every commit. Rules are in `CLAUDE.md`.

## Current state
- Compliance research done; full plan in the living doc (https://claude.ai/artifact/WeGfvuHTwprq5DJtaGcL88) with a summary in `docs/compliance-plan.md`.
- Repo scaffolded locally. Not yet pushed: GitHub repo `pep` still needs to be created by the owner (the Claude session could not create repos).

## Key decisions
| Date | Decision | Why |
| --- | --- | --- |
| 2026-12-15 | Business model: B2B research supplier to verified labs, not a consumer store | FDA's 2026 warning letters targeted consumer "research peptide" sellers despite RUO disclaimers |
| 2026-12-15 | Compounder supply only after counsel confirms peptide eligibility | 503A bulks-list status of many peptides is still unsettled |
| 2026-12-16 | Repo should be private | Compliance notes are internal planning |

## Open questions / next steps
- [ ] Owner creates the empty GitHub repo `pep` (private), connects GitHub to Claude, then push
- [ ] Retain an FDA regulatory attorney; work through the questions in `docs/compliance-plan.md`
- [ ] Verify warning-letter names and dates against FDA's warning letter database
- [ ] Check current eCFR text of 21 CFR 201.125
- [ ] Not yet researched: FTC advertising rules, state law, import alerts, controlled-substance and anti-doping screening, insurance
- [ ] Pending decision: also research a niche e-commerce alternative? (needs budget, risk appetite, owner's edge)

## Session log
Newest first.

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
| 2026-12-16 | `CLAUDE.md` | Created: project instructions and memory protocol |
| 2026-12-16 | `PROJECT_MEMORY.md` | Created: memory file |
| 2026-12-16 | `.gitignore` | Created |
| 2026-12-16 | `README.md` | Added links to memory and instructions |
| 2026-12-16 | `README.md`, `docs/compliance-plan.md` | Created (initial commit) |
