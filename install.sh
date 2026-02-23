#!/usr/bin/env bash
# install.sh — copy the releaseclaw skill into a target directory and print
#               an OpenClaw config snippet.  Never edits config automatically.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SKILL_NAME="releaseclaw"
DEFAULT_TARGET="$HOME/.openclaw/skills"

echo "╔══════════════════════════════════════════╗"
echo "║  ReleaseClaw Installer                   ║"
echo "╚══════════════════════════════════════════╝"
echo

read -rp "Target skills directory [$DEFAULT_TARGET]: " TARGET_DIR
TARGET_DIR="${TARGET_DIR:-$DEFAULT_TARGET}"

DEST="$TARGET_DIR/$SKILL_NAME"

if [ -d "$DEST" ]; then
    echo
    echo "⚠  $DEST already exists."
    read -rp "Overwrite? [y/N]: " CONFIRM
    if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
        echo "Aborted."
        exit 0
    fi
    rm -rf "$DEST"
fi

mkdir -p "$TARGET_DIR"
cp -R "$SCRIPT_DIR" "$DEST"

echo
echo "✓ Installed to $DEST"
echo
echo "────────────────────────────────────────────"
echo "Add the following to your OpenClaw config:"
echo "────────────────────────────────────────────"
echo
cat <<EOF
# --- ReleaseClaw skill ---
skills:
  load:
    extraDirs:
      - "$TARGET_DIR"          # lowest-precedence scan
    watch: true                # optional — auto-reload on edits
  entries:
    releaseclaw:
      enabled: true
EOF
echo
echo "────────────────────────────────────────────"
echo "Done.  Say \"draft release\" in OpenClaw to trigger the skill."
