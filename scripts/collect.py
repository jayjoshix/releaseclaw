#!/usr/bin/env python3
"""collect.py — gather release-relevant data from the current git repo.

Outputs a single JSON object to stdout.  All git operations are read-only.
"""

import json
import os
import re
import subprocess
import sys

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

COMMANDS_USED: list[str] = []

SEMVER_RE = re.compile(
    r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+].+)?$"
)

CONVENTIONAL_RE = re.compile(
    r"^(feat|fix|perf|docs|refactor|test|build|ci|chore)(\(.+\))?(!)?\s*:"
)


def run_git(*args: str, check: bool = True, allow_fail: bool = False) -> str:
    """Run a git command and return stripped stdout."""
    cmd = ["git"] + list(args)
    COMMANDS_USED.append(" ".join(cmd))
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=check,
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError:
        if allow_fail:
            return ""
        raise


def is_semver_tag(tag: str) -> bool:
    return SEMVER_RE.match(tag) is not None


def parse_semver(tag: str) -> tuple[int, int, int]:
    m = SEMVER_RE.match(tag)
    assert m, f"Not a semver tag: {tag}"
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


# ---------------------------------------------------------------------------
# Detection helpers
# ---------------------------------------------------------------------------

def detect_latest_semver_tag() -> tuple[str | None, bool]:
    """Return (latest_semver_tag_or_None, uses_v_prefix).

    Walks all tags reachable from HEAD sorted by version, picks the highest
    semver-conforming one.  Falls back to None / default prefix ``v``.
    """
    # List tags merged into HEAD, sorted by creatordate descending.
    raw = run_git(
        "tag", "-l", "--sort=-v:refname", "--merged", "HEAD",
        allow_fail=True,
    )
    if not raw:
        return None, True  # no tags at all → default prefix v

    for tag in raw.splitlines():
        tag = tag.strip()
        if is_semver_tag(tag):
            prefix = tag.startswith("v")
            return tag, prefix

    # Tags exist but none are semver-like → treat as "no tags"
    return None, True


def detect_conventional(subjects: list[str]) -> bool:
    """Return True if ≥30 % of subjects look like Conventional Commits."""
    if not subjects:
        return False
    matches = sum(1 for s in subjects if CONVENTIONAL_RE.match(s))
    return matches / len(subjects) >= 0.30


def detect_notes_ref_exists() -> bool:
    """Check if refs/notes/rk exists without erroring."""
    out = run_git(
        "show-ref", "--verify", "refs/notes/rk",
        allow_fail=True,
    )
    return bool(out)


# ---------------------------------------------------------------------------
# Main collection
# ---------------------------------------------------------------------------

def collect() -> dict:
    # 1. Latest semver tag ------------------------------------------------
    latest_tag, v_prefix = detect_latest_semver_tag()

    if latest_tag:
        from_ref = latest_tag
    else:
        # First commit in the repo
        from_ref = run_git("rev-list", "--max-parents=0", "HEAD").splitlines()[0].strip()

    to_ref = "HEAD"

    # 2. Commits in range -------------------------------------------------
    # Use a unique record separator to avoid body/SHA misalignment when
    # commits have empty bodies.
    record_sep = "---8<--RELEASECLAW-RECORD--8<---"
    log_format = f"%H%x00%s%x00%b{record_sep}"
    range_spec = f"{from_ref}..{to_ref}" if latest_tag else ""

    if latest_tag:
        raw_log = run_git(
            "log", "--format=" + log_format, range_spec,
            allow_fail=True,
        )
    else:
        raw_log = run_git(
            "log", "--format=" + log_format,
            allow_fail=True,
        )

    commits: list[dict] = []
    if raw_log:
        records = raw_log.split(record_sep)
        for rec in records:
            rec = rec.strip()
            if not rec:
                continue
            parts = rec.split("\x00", 2)
            if len(parts) < 2:
                continue
            sha = parts[0].strip()
            subject = parts[1].strip()
            body = parts[2].strip() if len(parts) > 2 else ""
            # Validate: sha must be 40 hex chars
            if len(sha) == 40 and all(c in "0123456789abcdef" for c in sha):
                commits.append({
                    "sha": sha,
                    "subject": subject,
                    "body": body,
                })

    # Empty range check
    if not commits:
        tag_label = latest_tag if latest_tag else from_ref[:10]
        return {
            "from_ref": from_ref,
            "to_ref": to_ref,
            "latest_tag": latest_tag,
            "v_prefix": v_prefix,
            "is_conventional": False,
            "commits": [],
            "diffstat": "",
            "rationale_by_sha": {},
            "empty_range": True,
            "empty_range_label": tag_label,
            "commands_used": COMMANDS_USED,
        }

    # 3. Conventional Commits detection (up to 80 subjects) ---------------
    subjects = [c["subject"] for c in commits[:80]]
    is_conv = detect_conventional(subjects)

    # 4. Add category hint per commit -------------------------------------
    for c in commits:
        c["category"] = _categorise(c["subject"], c["body"], is_conv)

    # 5. Diffstat ---------------------------------------------------------
    if latest_tag:
        diffstat = run_git("diff", "--stat", f"{from_ref}..{to_ref}", allow_fail=True)
    else:
        # Well-known git empty tree SHA — works on every OS without /dev/null.
        empty_tree = "4b825dc642cb6eb9a060e54bf899d69f7cb0cab5"
        diffstat = run_git("diff", "--stat", empty_tree, to_ref, allow_fail=True)

    # 6. Rationale notes --------------------------------------------------
    rationale_by_sha: dict[str, str] = {}
    if detect_notes_ref_exists():
        for c in commits:
            note = run_git(
                "notes", "--ref=refs/notes/rk", "show", c["sha"],
                allow_fail=True,
            )
            if note:
                rationale_by_sha[c["sha"]] = note

    # 7. Assemble ---------------------------------------------------------
    return {
        "from_ref": from_ref,
        "to_ref": to_ref,
        "latest_tag": latest_tag,
        "v_prefix": v_prefix,
        "is_conventional": is_conv,
        "commits": commits,
        "diffstat": diffstat,
        "rationale_by_sha": rationale_by_sha,
        "empty_range": False,
        "commands_used": COMMANDS_USED,
    }


# ---------------------------------------------------------------------------
# Categorisation
# ---------------------------------------------------------------------------

_FEAT_KW = re.compile(r"\b(add|introduce|implement|support|feature|new)\b", re.I)
_FIX_KW = re.compile(r"\b(fix|bug|bugfix|patch|resolve|correct|hotfix)\b", re.I)
_PERF_KW = re.compile(r"\b(perf|optim|speed|fast)\b", re.I)


def _categorise(subject: str, body: str, is_conv: bool) -> str:
    """Return one of: feature, fix, perf, maintenance."""
    if is_conv:
        m = CONVENTIONAL_RE.match(subject)
        if m:
            t = m.group(1)
            if t == "feat":
                return "feature"
            if t == "fix":
                return "fix"
            if t == "perf":
                return "perf"
            return "maintenance"
    # Keyword heuristics
    text = f"{subject} {body}"
    if _FIX_KW.search(text):
        return "fix"
    if _PERF_KW.search(text):
        return "perf"
    if _FEAT_KW.search(text):
        return "feature"
    return "maintenance"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    try:
        data = collect()
    except Exception as exc:
        print(json.dumps({"error": str(exc), "commands_used": COMMANDS_USED}), file=sys.stderr)
        sys.exit(1)
    json.dump(data, sys.stdout, indent=2)
    print()  # trailing newline
