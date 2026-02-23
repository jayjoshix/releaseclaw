#!/usr/bin/env python3
"""draft.py — produce changelog, GitHub Release body, and copy/paste commands.

Reads the collect JSON (from a file argument or stdin) and voice.json
(auto-discovered relative to this script).  Outputs a single JSON object.

Deterministic — no LLM calls, no network.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)")


def parse_semver(tag: str) -> tuple[int, int, int]:
    m = SEMVER_RE.match(tag)
    if not m:
        return (0, 1, 0)
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def format_tag(major: int, minor: int, patch: int, v_prefix: bool) -> str:
    ver = f"{major}.{minor}.{patch}"
    return f"v{ver}" if v_prefix else ver


def gh_available() -> bool:
    """Check if `gh` CLI is installed and authenticated."""
    if not shutil.which("gh"):
        return False
    try:
        result = subprocess.run(
            ["gh", "auth", "status"],
            capture_output=True,
            text=True,
        )
        return result.returncode == 0
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Semver bump
# ---------------------------------------------------------------------------

def compute_bump(commits: list[dict]) -> str:
    """Return 'major', 'minor', or 'patch'."""
    has_breaking = False
    has_feature = False
    for c in commits:
        sub = c.get("subject", "")
        body = c.get("body", "")
        full = f"{sub}\n{body}"
        # Breaking change detection
        if "BREAKING CHANGE" in full:
            has_breaking = True
        # Conventional `type!:` marker
        if re.match(r"^(feat|fix|perf|docs|refactor|test|build|ci|chore)(\(.+\))?!\s*:", sub):
            has_breaking = True
        if c.get("category") == "feature":
            has_feature = True
    if has_breaking:
        return "major"
    if has_feature:
        return "minor"
    return "patch"


# ---------------------------------------------------------------------------
# Grouping
# ---------------------------------------------------------------------------

GROUP_ORDER = ["Features", "Fixes", "Performance", "Maintenance"]
CAT_MAP = {
    "feature": "Features",
    "fix": "Fixes",
    "perf": "Performance",
    "maintenance": "Maintenance",
}


def group_commits(commits: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {g: [] for g in GROUP_ORDER}
    for c in commits:
        label = CAT_MAP.get(c.get("category", "maintenance"), "Maintenance")
        groups[label].append(c)
    return groups


# ---------------------------------------------------------------------------
# Markdown rendering
# ---------------------------------------------------------------------------

def render_changelog(groups: dict[str, list[dict]], detail: str) -> str:
    lines: list[str] = []
    for section in GROUP_ORDER:
        items = groups[section]
        if not items:
            continue
        lines.append(f"### {section}\n")
        for c in items:
            short = c["sha"][:8]
            subject = c["subject"]
            if detail == "compact":
                lines.append(f"- {subject} (`{short}`)")
            else:
                lines.append(f"- **{subject}** (`{short}`)")
                if c.get("body"):
                    for bline in c["body"].strip().splitlines():
                        lines.append(f"  {bline}")
        lines.append("")
    return "\n".join(lines).strip()


def render_release_body(
    proposed_version: str,
    groups: dict[str, list[dict]],
    rationale_by_sha: dict[str, str],
    diffstat: str,
    section_order: list[str],
    detail: str,
) -> str:
    sections: dict[str, str] = {}

    # Summary
    total = sum(len(v) for v in groups.values())
    cats_present = [g for g in GROUP_ORDER if groups[g]]
    sections["Summary"] = (
        f"Release **{proposed_version}** contains {total} change(s) "
        f"across: {', '.join(cats_present)}."
    )

    # Changes
    sections["Changes"] = render_changelog(groups, detail)

    # Rationale (optional)
    if rationale_by_sha:
        r_lines: list[str] = []
        for sha, note in rationale_by_sha.items():
            r_lines.append(f"- `{sha[:8]}`: {note}")
        sections["Rationale"] = "\n".join(r_lines)

    # Risks
    sections["Risks"] = (
        "_Review the diff and run your test suite before tagging._"
    )

    # Testing
    if diffstat:
        sections["Testing"] = (
            "Verify the following changed files:\n\n"
            f"```\n{diffstat}\n```"
        )
    else:
        sections["Testing"] = "_No diffstat available._"

    # Assemble in order
    out: list[str] = []
    for name in section_order:
        if name in sections:
            out.append(f"## {name}\n")
            out.append(sections[name])
            out.append("")
    # Append any sections not in order
    for name in sections:
        if name not in section_order:
            out.append(f"## {name}\n")
            out.append(sections[name])
            out.append("")
    return "\n".join(out).strip()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    # Load collect JSON
    if len(sys.argv) > 1 and sys.argv[1] != "-":
        with open(sys.argv[1]) as f:
            data = json.load(f)
    else:
        data = json.load(sys.stdin)

    # Load voice.json (next to this script's parent dir)
    script_dir = os.path.dirname(os.path.abspath(__file__))
    voice_path = os.path.join(script_dir, "..", "voice.json")
    if os.path.exists(voice_path):
        with open(voice_path) as f:
            voice = json.load(f)
    else:
        voice = {
            "tone": "professional",
            "emoji": False,
            "detail": "compact",
            "section_order": ["Summary", "Changes", "Rationale", "Risks", "Testing"],
        }

    detail = voice.get("detail", "compact")
    section_order = voice.get("section_order", ["Summary", "Changes", "Rationale", "Risks", "Testing"])

    # ---- Handle empty range ----
    if data.get("empty_range"):
        label = data.get("empty_range_label", "unknown")
        result = {
            "proposed_version": None,
            "release_title": None,
            "changelog_markdown": f"No changes since {label}.",
            "github_release_body_markdown": f"## Summary\n\nNo changes since `{label}`. Nothing to release.",
            "checklist": [],
            "copy_paste_commands": [],
            "commands_used": data.get("commands_used", []),
        }
        json.dump(result, sys.stdout, indent=2)
        print()
        return

    # ---- Compute version ----
    commits = data["commits"]
    latest_tag = data.get("latest_tag")
    v_prefix = data.get("v_prefix", True)

    if latest_tag:
        maj, min_, pat = parse_semver(latest_tag)
    else:
        maj, min_, pat = (0, 1, 0)

    bump = compute_bump(commits)
    if bump == "major":
        maj, min_, pat = maj + 1, 0, 0
    elif bump == "minor":
        min_ += 1
        pat = 0
    else:
        pat += 1

    proposed_version = format_tag(maj, min_, pat, v_prefix)
    release_title = f"Release {proposed_version}"

    # ---- Group & render ----
    groups = group_commits(commits)
    rationale = data.get("rationale_by_sha", {})
    diffstat = data.get("diffstat", "")

    changelog_md = render_changelog(groups, detail)
    release_body_md = render_release_body(
        proposed_version, groups, rationale, diffstat, section_order, detail,
    )

    # ---- Checklist ----
    checklist = [
        "[ ] Reviewed the changelog for accuracy",
        "[ ] Confirmed semver bump is correct",
        "[ ] All tests pass on the current HEAD",
        "[ ] Ready to tag and release",
    ]

    # ---- Copy/paste commands ----
    tmp_dir = tempfile.gettempdir()
    notes_file = os.path.join(tmp_dir, "release_notes.md").replace("\\", "/")

    commands: list[str] = []
    commands.append(f"git tag {proposed_version}")
    commands.append(f"git push origin {proposed_version}")

    has_gh = gh_available()
    if has_gh:
        safe_title = release_title.replace('"', '\\"')
        commands.append(
            "# Save the release body to a file, then create the release:"
        )
        commands.append(
            f"#   Save the 'github_release_body_markdown' field above to {notes_file}"
        )
        commands.append(
            f'gh release create {proposed_version} '
            f'--title "{safe_title}" --notes-file {notes_file}'
        )
    else:
        commands.append("")
        commands.append("# `gh` CLI not found or not authenticated.")
        commands.append("# To install: https://cli.github.com/")
        commands.append("# Then run: gh auth login")
        commands.append(
            f"# After that: gh release create {proposed_version} "
            f'--title "{release_title}" --notes-file {notes_file}'
        )

    # ---- Output ----
    from_ref = data.get("from_ref", "unknown")
    to_ref = data.get("to_ref", "HEAD")
    release_range = f"{latest_tag}..{to_ref}" if latest_tag else f"{from_ref[:10]}..{to_ref}"

    result = {
        "proposed_version": proposed_version,
        "release_title": release_title,
        "release_range": release_range,
        "changelog_markdown": changelog_md,
        "github_release_body_markdown": release_body_md,
        "checklist": checklist,
        "copy_paste_commands": commands,
        "commands_used": data.get("commands_used", []),
    }
    json.dump(result, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
