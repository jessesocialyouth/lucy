#!/usr/bin/env bash
#
# new-idea.sh — scaffold a new idea folder from the template.
#
# Usage:
#   scripts/new-idea.sh "Title of the idea"
#   scripts/new-idea.sh "Title of the idea" "The raw idea text, verbatim."
#   echo "The raw idea text" | scripts/new-idea.sh "Title of the idea"
#
# Creates ideas/YYYY-MM-DD-slug/ with raw-idea, findings, conclusions, sources,
# and a README, then registers the idea in ideas/INDEX.md.
#
# The raw idea (3rd arg or stdin) is written VERBATIM into raw-idea.md. If none
# is given, raw-idea.md is left with a placeholder for you to paste into.

set -euo pipefail

# --- locate repo root (this script lives in <root>/scripts) ----------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
IDEAS_DIR="$ROOT/ideas"
TEMPLATE_DIR="$IDEAS_DIR/_TEMPLATE"
INDEX="$IDEAS_DIR/INDEX.md"

# --- args ------------------------------------------------------------------
TITLE="${1:-}"
if [[ -z "$TITLE" ]]; then
  echo "error: a title is required." >&2
  echo "usage: scripts/new-idea.sh \"Title of the idea\" [\"raw idea text\"]" >&2
  exit 1
fi

# Raw idea: prefer the 2nd arg; otherwise read stdin if it's piped.
RAW=""
if [[ $# -ge 2 ]]; then
  RAW="$2"
elif [[ ! -t 0 ]]; then
  RAW="$(cat)"
fi

# --- derive date + slug ----------------------------------------------------
DATE="$(date +%Y-%m-%d)"

slugify() {
  printf '%s' "$1" \
    | tr '[:upper:]' '[:lower:]' \
    | sed -E 's/[^a-z0-9]+/-/g; s/^-+//; s/-+$//' \
    | cut -c1-60
}
SLUG="$(slugify "$TITLE")"
[[ -z "$SLUG" ]] && SLUG="idea"

FOLDER="$IDEAS_DIR/$DATE-$SLUG"

# Avoid clobbering an existing folder on the same day.
if [[ -e "$FOLDER" ]]; then
  n=2
  while [[ -e "$FOLDER-$n" ]]; do n=$((n + 1)); done
  FOLDER="$FOLDER-$n"
fi

# --- create folder from template ------------------------------------------
mkdir -p "$FOLDER"

# Fill placeholders. TITLE and DATE are simple; RAW_IDEA is handled separately
# so multi-line / special characters survive intact.
render() {
  # $1 = template file, $2 = destination
  sed -e "s/{{TITLE}}/$(printf '%s' "$TITLE" | sed 's/[&/\]/\\&/g')/g" \
      -e "s/{{DATE}}/$DATE/g" \
      "$1" > "$2"
}

for f in README.md raw-idea.md findings.md conclusions.md sources.md; do
  render "$TEMPLATE_DIR/$f" "$FOLDER/$f"
done

# Inject the raw idea verbatim (replace the {{RAW_IDEA}} marker, or placeholder).
RAW_FILE="$FOLDER/raw-idea.md"
if [[ -n "$RAW" ]]; then
  # Replace the {{RAW_IDEA}} line with the literal raw text using awk
  # so no shell/sed metacharacter interpretation touches the content.
  tmp="$(mktemp)"
  awk -v raw="$RAW" '
    /{{RAW_IDEA}}/ { print raw; next }
    { print }
  ' "$RAW_FILE" > "$tmp"
  mv "$tmp" "$RAW_FILE"
else
  tmp="$(mktemp)"
  awk '
    /{{RAW_IDEA}}/ { print "_Paste the idea here, exactly as it was spoken or written._"; next }
    { print }
  ' "$RAW_FILE" > "$tmp"
  mv "$tmp" "$RAW_FILE"
fi

# --- register in INDEX.md --------------------------------------------------
REL="ideas/$(basename "$FOLDER")"
ROW="| $DATE | [$TITLE]($(basename "$FOLDER")/README.md) | 🌱 seed | \`$REL\` |"

if [[ -f "$INDEX" ]]; then
  # Drop the placeholder row if present, then insert the new row right under
  # the table header separator (the line starting with "| ---").
  tmp="$(mktemp)"
  awk -v row="$ROW" '
    /No ideas captured yet/ { next }                 # remove placeholder
    { print }
    /^\| --- \| --- \| --- \| --- \|/ && !done {      # after header separator
      print row
      done = 1
    }
  ' "$INDEX" > "$tmp"
  mv "$tmp" "$INDEX"
fi

# --- done ------------------------------------------------------------------
echo "Created idea folder: $REL"
echo "  raw idea : $REL/raw-idea.md"
echo "  findings : $REL/findings.md"
echo "  decisions: $REL/conclusions.md"
echo "  sources  : $REL/sources.md"
