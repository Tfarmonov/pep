"""Build an Obsidian vault (obsidian/) from PROJECT_MEMORY.md.

Every decision, open task, session and file change becomes a note with frontmatter, so Obsidian's Bases view
(obsidian/Pep.base) shows them as a grid and table that grow as context is added. Notes under obsidian/notes/
are regenerated on every run: edit PROJECT_MEMORY.md, not the notes. Home.md and Pep.base are also generated.

Usage: python tools/obsidian_sync.py [path/to/PROJECT_MEMORY.md] [path/to/vault]
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "PROJECT_MEMORY.md"
VAULT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "obsidian"
NOTES = VAULT / "notes"
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def sections(text):
    """Split on '## ' headings -> {heading: body}."""
    out, name, buf = {}, None, []
    for line in text.splitlines():
        if line.startswith("## "):
            if name:
                out[name] = buf
            name, buf = line[3:].strip(), []
        elif name:
            buf.append(line)
    if name:
        out[name] = buf
    return out


def find(secs, prefix):
    return next((v for k, v in secs.items() if k.lower().startswith(prefix)), [])


def table(lines):
    rows = [l for l in lines if l.strip().startswith("|")]
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    return [c for c in cells[2:] if any(c)]  # skip header and --- row


def plain(s):
    return re.sub(r"[`*]", "", s).strip()


def slug(s, n=60):
    s = re.sub(r"[^\w\s-]", "", plain(s)).strip()
    s = re.sub(r"\s+", " ", s)
    return (s[:n].rstrip() or "untitled")


def yaml_str(s):
    return '"' + plain(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def write(folder, name, meta, body, used):
    base, i = name, 2
    while (folder, name) in used:
        name = f"{base} ({i})"; i += 1
    used.add((folder, name))
    folder.mkdir(parents=True, exist_ok=True)
    meta = {**meta, "cssclasses": f"[pep-note, pep-{meta.get('type', 'note')}]"}
    fm = "\n".join(f"{k}: {v}" for k, v in meta.items())
    (folder / f"{name}.md").write_text(f"---\n{fm}\n---\n\n{body.strip()}\n", encoding="utf-8")
    return name


def main():
    secs = sections(SRC.read_text(encoding="utf-8"))
    if NOTES.exists():
        shutil.rmtree(NOTES)
    used, counts = set(), {}

    # Decisions
    for date, decision, why, *_ in [r + ["", "", ""] for r in table(find(secs, "key decisions"))]:
        write(NOTES / "decisions", f"{date} {slug(decision)}",
              {"type": "decision", "date": date, "title": yaml_str(decision), "why": yaml_str(why), "generated": "true"},
              f"# {plain(decision)}\n\n**Date:** {date}\n\n**Why:** {plain(why)}", used)
        counts["decision"] = counts.get("decision", 0) + 1

    # Open questions / tasks
    for i, line in enumerate(l for l in find(secs, "open questions") if re.match(r"\s*- \[[ xX]\]", l)):
        done = "[x]" in line[:8].lower()
        text = re.sub(r"^\s*- \[[ xX]\]\s*", "", line)
        write(NOTES / "tasks", f"{i + 1:02d} {slug(text)}",
              {"type": "task", "status": "done" if done else "open", "order": i + 1, "title": yaml_str(text),
               "generated": "true"},
              f"# {plain(text)}\n\n**Status:** {'done' if done else 'open'}", used)
        counts["task"] = counts.get("task", 0) + 1

    # Sessions
    current, body = None, []
    def flush():
        if current:
            date = (DATE.search(current) or [""])[0] if DATE.search(current) else ""
            summary = next((plain(re.sub(r"^- \w+:\s*", "", l)) for l in body if l.strip().startswith("- ")), "")
            write(NOTES / "sessions", slug(current),
                  {"type": "session", "date": date, "title": yaml_str(current), "summary": yaml_str(summary[:200]),
                   "generated": "true"},
                  f"# {current}\n\n" + "\n".join(body), used)
            counts["session"] = counts.get("session", 0) + 1
    for line in find(secs, "session log"):
        if line.startswith("### "):
            flush(); current, body = line[4:].strip(), []
        elif current:
            body.append(line)
    flush()

    # Change log
    for date, files, change, *_ in [r + ["", "", ""] for r in table(find(secs, "change log"))]:
        write(NOTES / "changes", f"{date} {slug(change, 50)}",
              {"type": "change", "date": date, "title": yaml_str(change), "files": yaml_str(files), "generated": "true"},
              f"# {plain(change)}\n\n**Date:** {date}\n\n**Files:** {files}", used)
        counts["change"] = counts.get("change", 0) + 1

    # Home: current state + plain tables that work even without the Bases plugin.
    state = "\n".join(l for l in find(secs, "current state") if l.strip())
    tasks = sorted((NOTES / "tasks").glob("*.md")) if (NOTES / "tasks").exists() else []
    open_tasks = [p for p in tasks if "status: open" in p.read_text(encoding="utf-8")]
    def stat(n, label, extra=""):
        return f'<div class="pep-stat{extra}"><b>{n}</b><span>{label}</span></div>'
    home = [
        "---", "generated: true", "cssclasses: [pep-dashboard]", "---", "",
        '<div class="pep-hero"><div class="pep-kicker">Pep Research Supply · project memory</div>'
        "<h1>Project dashboard</h1>"
        "<p>Decisions, open tasks, sessions and changes, rebuilt from PROJECT_MEMORY.md.</p></div>", "",
        '<div class="pep-stats">'
        + stat(counts.get("decision", 0), "Decisions")
        + stat(len(open_tasks), "Open tasks", " is-open")
        + stat(counts.get("session", 0), "Sessions")
        + stat(counts.get("change", 0), "Changes")
        + "</div>", "",
        "## Grid", "", "![[Pep.base#Grid]]", "",
        "## Open tasks", "",
        *[f"- [[{p.stem}]]" for p in open_tasks], "",
        "## Current state", "", state, "",
        "---", "",
        "> Generated by `tools/obsidian_sync.py` from `PROJECT_MEMORY.md`. Edit the memory file, not these notes.", "",
    ]
    (VAULT / "Home.md").write_text("\n".join(home) + "\n", encoding="utf-8")
    (VAULT / "Pep.base").write_text(BASE, encoding="utf-8")
    print("Obsidian vault updated:", ", ".join(f"{v} {k}s" for k, v in counts.items()))


BASE = """# Obsidian Bases file (core plugin). Generated by tools/obsidian_sync.py.
filters:
  and:
    - file.inFolder("notes")
properties:
  note.title:
    displayName: Title
  note.type:
    displayName: Type
  note.date:
    displayName: Date
  note.status:
    displayName: Status
views:
  - type: cards
    name: Grid
    order:
      - title
      - type
      - date
      - status
    sort:
      - property: date
        direction: DESC
  - type: table
    name: Decisions
    filters:
      and:
        - type == "decision"
    order:
      - date
      - title
      - why
    sort:
      - property: date
        direction: DESC
  - type: table
    name: Open tasks
    filters:
      and:
        - type == "task"
        - status == "open"
    order:
      - order
      - title
    sort:
      - property: order
        direction: ASC
  - type: table
    name: Sessions
    filters:
      and:
        - type == "session"
    order:
      - date
      - title
      - summary
    sort:
      - property: date
        direction: DESC
  - type: table
    name: Changes
    filters:
      and:
        - type == "change"
    order:
      - date
      - title
      - files
    sort:
      - property: date
        direction: DESC
"""

if __name__ == "__main__":
    main()
