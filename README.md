# ReleaseClaw

> **Weekly Ship Protocol** — draft GitHub Release notes + changelog from local
> git history, review them, then copy/paste the publish commands yourself.

[![local-only](https://img.shields.io/badge/network-none-green)](#security-model)
[![read-only](https://img.shields.io/badge/git-read--only-blue)](#security-model)
[![stdlib-only](https://img.shields.io/badge/deps-python%20stdlib-orange)](#security-model)

---

## 15-Minute Setup

### 1. Prerequisites

| Tool | Required | Notes |
|------|----------|-------|
| `git` | ✅ | Any modern version |
| `python3` | ✅ | 3.9+ (stdlib only — no `pip install`) |
| `gh` | optional | GitHub CLI — for the `gh release create` command |

### 2. Clone / copy

```bash
git clone <this-repo> releaseclaw   # or download and unzip
cd releaseclaw
chmod +x scripts/collect.py scripts/draft.py install.sh make_demo_repo.sh
```

### 3. Install into OpenClaw (optional)

```bash
bash install.sh
```

Or manually add to your OpenClaw config (`~/.openclaw/openclaw.json`):

```jsonc
// Add under "skills" in your openclaw.json
{
  "skills": {
    "load": {
      "extraDirs": ["/path/to/skills"],  // lowest precedence among skill directories
      "watch": true,                     // auto-reload on edits
      "watchDebounceMs": 250             // optional — smoother reloads
    },
    "entries": {
      "releaseclaw": {
        "enabled": true
      }
    }
  }
}
```

> [!NOTE]
> `extraDirs` has **lowest precedence** among skill directories — if another
> skill source has the same name, it will take priority. This avoids accidental overrides.

Or just copy the included [`releaseclaw.json`](releaseclaw.json) into your
`openclaw.json` under `"skills"` and update the path.

<details>
<summary>YAML equivalent (conceptual)</summary>

```yaml
skills:
  load:
    extraDirs:
      - "/path/to/skills"
    watch: true
    watchDebounceMs: 250
  entries:
    releaseclaw:
      enabled: true
```

</details>

---

## How to Run Locally

```bash
cd /path/to/your/repo
python3 /path/to/releaseclaw/scripts/collect.py > /tmp/rc_collect.json
python3 /path/to/releaseclaw/scripts/draft.py /tmp/rc_collect.json
```

Or as a one-liner:

```bash
cd /path/to/your/repo
python3 /path/to/releaseclaw/scripts/collect.py | python3 /path/to/releaseclaw/scripts/draft.py
```

**On Windows (PowerShell):**

```powershell
cd C:\path\to\your\repo
python C:\path\to\releaseclaw\scripts\collect.py | python C:\path\to\releaseclaw\scripts\draft.py
```

### What you get

1. **Proposed version** + release title
2. **Changelog** (Features / Fixes / Performance / Maintenance)
3. **GitHub Release body** (Summary, Changes, Rationale, Risks, Testing)
4. **Approval checklist**
5. **Copy/paste commands** — `git tag`, `git push`, and `gh release create` (if `gh` is installed)

Nothing is committed, tagged, or pushed unless **you** run the commands.

---

## Autodetection

ReleaseClaw automatically detects your repo setup:

| What | How |
|------|-----|
| **Conventional Commits** | Scans up to 80 subjects; if ≥30% match the conventional format, groups by type |
| **Tag format** | Latest semver tag determines `v` prefix; non-semver tags are ignored |
| **No tags** | Defaults to `v0.1.0` as the base version |
| **Semver bump** | `BREAKING CHANGE` or `type!:` → major; `feat:` or feature keywords → minor; else patch |
| **Rationale notes** | If `refs/notes/rk` exists, pulls notes per commit into the Rationale section |

---

## Demo / Validation

> **Windows users:** The demo script uses `/tmp/` and must be run in
> **Git Bash** or **WSL**, not PowerShell.

```bash
bash make_demo_repo.sh
```

This creates three test scenarios under `/tmp/releaseclaw_demo/`:

### Expected outputs

| Scenario | Description | Expected version | Bump reason |
|----------|-------------|------------------|-------------|
| `scenario_1` | Conventional commits + `v1.2.0` tag + rationale notes | `v2.0.0` | `feat!:` → major (BREAKING) |
| `scenario_2` | Messy commits + no tags | `v0.2.0` | "added" keyword → minor |
| `scenario_3` | Non-semver latest tag (`release-final`) + older `v0.5.0` | `v0.5.1` | Fixes only → patch |

**Snapshot assertions:**

```
# Scenario 1
proposed_version: "v2.0.0"
changelog first line contains: "### Features"
gh command: present (if gh installed)

# Scenario 2
proposed_version: "v0.2.0"
changelog first line contains: "### Features"

# Scenario 3
proposed_version: "v0.5.1"
changelog first line contains: "### Fixes"
```

Run a scenario:

```bash
cd /tmp/releaseclaw_demo/scenario_1
python3 /path/to/releaseclaw/scripts/collect.py | python3 /path/to/releaseclaw/scripts/draft.py
```

---

## Security Model

> **Local-only · Read-only · Approval-first · No network**

| Property | Details |
|----------|---------|
| **No network calls** | Scripts never open sockets, fetch URLs, or call APIs |
| **Read-only git** | Only uses: `log`, `diff --stat`, `tag -l`, `rev-list`, `show-ref`, `notes show` |
| **No auto-publish** | Tag/push/release commands are printed for you to review and run manually |
| **Python stdlib only** | Zero third-party dependencies — no supply chain risk from `pip install` |
| **Transparency** | Every git command executed is listed in `commands_used` in the output JSON |
| **Deterministic** | No LLM calls, no randomness — same input always produces same output |

### Preflight Checklist

Before running in any repo you care about:

1. **Review the scripts** — read `scripts/collect.py` and `scripts/draft.py` (they're short)
2. **Understand the commands** — check the `commands_used` list in the output
3. **Least privilege** — run from a non-admin shell; the scripts never need elevated access
4. **Verify before tagging** — always review the proposed changelog and version before running the copy/paste commands
5. **No secret exposure** — scripts never read `.env`, tokens, or credentials (except `gh auth status` which only checks if `gh` is logged in)

### Supply Chain Note

This skill has **zero** external dependencies beyond Python's standard library and
`git`.  There is nothing to audit beyond the files in this directory.  If you
fork or vendor this skill, pin to a specific commit hash for reproducibility.

---

## OpenClaw Integration

When installed as an OpenClaw skill, trigger ReleaseClaw with any of:

- *"cut release"*
- *"draft release"*
- *"weekly ship"*

The skill runs `collect.py → draft.py` and presents the output for your review.
The `disable-model-invocation: true` flag in `SKILL.md` ensures OpenClaw will
not inject AI-generated content into the workflow — it's purely deterministic.

---

## License

MIT — do whatever you want.
