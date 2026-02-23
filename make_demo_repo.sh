#!/usr/bin/env bash
# make_demo_repo.sh — create throwaway git repos to validate ReleaseClaw.
#
# Creates three scenarios under /tmp/releaseclaw_demo/:
#   scenario_1/  — conventional commits + semver tags + rationale notes
#   scenario_2/  — messy commits + no tags at all
#   scenario_3/  — latest tag is non-semver ("release-final"), older semver tag exists

set -euo pipefail

BASE="/tmp/releaseclaw_demo"
rm -rf "$BASE"
mkdir -p "$BASE"

# ═══════════════════════════════════════════════════════════════════
# Scenario 1 — Conventional commits, semver tag, rationale notes
# ═══════════════════════════════════════════════════════════════════
REPO1="$BASE/scenario_1"
git init "$REPO1"
pushd "$REPO1" > /dev/null
git config user.email "demo@releaseclaw.local"
git config user.name "Demo User"

echo "init" > file.txt && git add . && git commit -m "chore: initial commit"
echo "a" >> file.txt && git add . && git commit -m "feat: add user authentication"
echo "b" >> file.txt && git add . && git commit -m "fix: resolve login race condition"
git tag v1.2.0

echo "c" >> file.txt && git add . && git commit -m "feat: add dark mode support"
echo "d" >> file.txt && git add . && git commit -m "fix: correct theme flicker on load"
echo "e" >> file.txt && git add . && git commit -m "perf: optimise CSS bundle size"
echo "f" >> file.txt && git add . && git commit -m "docs: update README with dark mode instructions"
echo "g" >> file.txt && git add . && git commit -m "feat!: redesign settings panel"

# Add a rationale note
SHA_LAST=$(git rev-parse HEAD)
git notes --ref=refs/notes/rk add -m "Redesign justified by user research showing 40% drop-off on old settings page." "$SHA_LAST"

popd > /dev/null
echo "✓ Scenario 1 created at $REPO1"
echo "  Expected: v1.3.0 → v2.0.0 (BREAKING), conventional detected"

# ═══════════════════════════════════════════════════════════════════
# Scenario 2 — Messy commits, no tags
# ═══════════════════════════════════════════════════════════════════
REPO2="$BASE/scenario_2"
git init "$REPO2"
pushd "$REPO2" > /dev/null
git config user.email "demo@releaseclaw.local"
git config user.name "Demo User"

echo "init" > file.txt && git add . && git commit -m "first commit"
echo "a" >> file.txt && git add . && git commit -m "added new dashboard widget"
echo "b" >> file.txt && git add . && git commit -m "bugfix: crash on empty input"
echo "c" >> file.txt && git add . && git commit -m "refactored helpers"
echo "d" >> file.txt && git add . && git commit -m "speed up search queries"
echo "e" >> file.txt && git add . && git commit -m "misc cleanup"

popd > /dev/null
echo "✓ Scenario 2 created at $REPO2"
echo "  Expected: base v0.1.0 → v0.2.0 (minor, 'added' keyword), messy detected"

# ═══════════════════════════════════════════════════════════════════
# Scenario 3 — Non-semver latest tag + older semver tag
# ═══════════════════════════════════════════════════════════════════
REPO3="$BASE/scenario_3"
git init "$REPO3"
pushd "$REPO3" > /dev/null
git config user.email "demo@releaseclaw.local"
git config user.name "Demo User"

echo "init" > file.txt && git add . && git commit -m "initial"
echo "a" >> file.txt && git add . && git commit -m "feat: baseline feature"
git tag v0.5.0
echo "b" >> file.txt && git add . && git commit -m "fix: edge case in parser"
git tag "release-final"
echo "c" >> file.txt && git add . && git commit -m "fix: null pointer in serializer"
echo "d" >> file.txt && git add . && git commit -m "chore: update CI config"

popd > /dev/null
echo "✓ Scenario 3 created at $REPO3"
echo "  Expected: picks v0.5.0 (ignores 'release-final'), bumps to v0.5.1 (patch)"

echo
echo "═══════════════════════════════════════════════════════════════════"
echo "All scenarios ready.  Run:"
echo "  cd <scenario_dir>"
echo "  python3 /path/to/releaseclaw/scripts/collect.py | python3 /path/to/releaseclaw/scripts/draft.py"
echo "═══════════════════════════════════════════════════════════════════"
