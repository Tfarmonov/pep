# CLAUDE.md

Instructions for Claude (and any other contributor) working in this repo.

## Project
`pep` is the planning and build-out repo for a research-use-only (RUO) peptide supply company,
structured as a B2B supplier to verified research buyers (universities, CROs, biotech labs).
See `README.md` and `docs/compliance-plan.md`.

## Memory system: PROJECT_MEMORY.md
`PROJECT_MEMORY.md` is the project's memory. It is how one session hands off to the next.

**At the start of every session**
1. Read `PROJECT_MEMORY.md` in full before doing anything else.
2. Treat "Current state" and "Open questions / next steps" as the starting point.

**During and at the end of every session**
1. Add a dated entry at the top of "Session log": what was asked, what was done, what was decided.
2. Add a row to "Change log" for every file created, changed or deleted.
3. Update "Current state", "Key decisions" and "Open questions / next steps" so they stay true.
4. Commit the memory update together with the changes it describes.
5. Run `python tools/obsidian_sync.py` so the Obsidian vault (`obsidian/`) matches the memory file. A GitHub
   workflow also does this on every push that changes `PROJECT_MEMORY.md`. Never edit `obsidian/notes/` by hand.

**Rules for the memory file**
- Record facts and decisions, not chat transcripts. Keep entries short.
- Dates are absolute (YYYY-MM-DD), never "yesterday" or "last week".
- Never store secrets, credentials, API keys or personal contact details.
- If something recorded turns out to be wrong, correct it and note the correction in the session log.

## Conventions
- Research claims carry a confidence label: HIGH (primary source), MEDIUM (consistent secondary
  sources), LOW (single or vendor source), INFERRED (reasoning from cited facts).
- Cite sources with links. Mark unsupported gaps with `[]`.
- Compliance content is research, not legal advice. Anything going to customers, banks, suppliers
  or regulators needs attorney review first.
