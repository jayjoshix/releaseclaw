---
name: releaseclaw
description: >
  Weekly Ship Protocol — drafts GitHub Release notes and a structured changelog
  from local git history. Read-only, local-only, approval-first. Never
  auto-publishes; prints copy/paste commands for the user to review and run.
requires:
  bins:
    - git
    - python3
  anyBins:
    - gh
os:
  - darwin
  - linux
user-invocable: true
disable-model-invocation: true
---

# ReleaseClaw — Weekly Ship Protocol

## Triggers

Use any of these phrases to invoke ReleaseClaw:

- "cut release"
- "draft release"
- "weekly ship"

## What it does

1. **Collect** — `scripts/collect.py` inspects the local git repo (read-only)
   to gather commits since the last semver tag, detect Conventional Commits
   usage, compute a diffstat, and optionally pull rationale notes from
   `refs/notes/rk`.

2. **Draft** — `scripts/draft.py` consumes the collect output and `voice.json`
   to produce:
   - A structured **Changelog** (Features / Fixes / Perf / Maintenance).
   - A **GitHub Release body** (Summary, Changes, Rationale, Risks, Testing).
   - A proposed **semver bump** and next tag.
   - An **approval checklist** followed by **copy/paste commands** (tag + optional `gh release create`).

3. **Display** — The output is printed for the user to review. Nothing is
   committed, tagged, or pushed unless the user manually runs the provided
   commands.

## Security model

| Property | Guarantee |
|---|---|
| Network calls | None — fully offline |
| Git writes | None — only read commands (`log`, `show`, `diff --stat`, `describe`, `tag -l`, `rev-list`, `show-ref`) |
| Dependencies | Python standard library only |
| Transparency | Every git command executed is listed under "Commands used" |
| Publishing | Never automatic — copy/paste commands only |

## Quick run (manual)

```bash
cd /path/to/your/repo
python3 /path/to/releaseclaw/scripts/collect.py | python3 /path/to/releaseclaw/scripts/draft.py
```
