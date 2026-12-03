#!/usr/bin/env bash
# Check the generated capsule with intentionally strict, inspectable queries.
set -euo pipefail

if [ "$#" -ne 2 ]; then
  echo "usage: $0 HTML_OUTPUT_DIR GEMINI_CONTENT_DIR" >&2
  exit 2
fi
html=$1
capsule=$2

expected=$(find "$html" -maxdepth 1 -type f -name '*.html' ! -name '.*.html' | wc -l | tr -d ' ')
actual=$(find -L "$capsule" -type f -name 'index.gmi' | wc -l | tr -d ' ')
printf 'public HTML pages: %s; Gemini index pages: %s\n' "$expected" "$actual"
[ "$expected" = "$actual" ] || {
  echo 'page count mismatch' >&2
  exit 1
}

# No HTML shell, site chrome, or active content should leak into gemtext. The
# converter checks this too; running it independently here makes inspection easy.
# Strip fenced code first: a programming article may deliberately quote HTML.
if find -L "$capsule" -type f -name '*.gmi' -exec awk '
  /^```/ { fenced = !fenced; next }
  !fenced { print FILENAME ":" FNR ":" $0 }
' {} + | grep -E \
  '<!DOCTYPE html>|<html([[:space:]>])|</?(main|nav|footer|body)([[:space:]>])|<script([[:space:]>])'; then
  echo 'unconverted HTML outside fenced code found' >&2
  exit 1
fi

# Every link must have a URL, and no unsafe script/data URL may be published.
if grep -RInE --include='*.gmi' \
  '^=>[[:space:]]*$|^=>[[:space:]]+(javascript:|data:)' \
  "$capsule"; then
  echo 'invalid Gemini link found' >&2
  exit 1
fi

# Placeholders from the serving module itself must never leak into generated
# pages. Deliberate source-code examples elsewhere in the capsule are untouched.
if grep -RInE --include='*.gmi' \
  '\$\{(cfg|config|converter|contentDir|sourceDir)(\.|\})' \
  "$capsule"; then
  echo 'unevaluated module interpolation found' >&2
  exit 1
fi

grep -nFx '# 1. emile.space' "$capsule/index.gmi" >/dev/null
grep -nFx '=> gemini://emile.space/all/ all pages' "$capsule/index.gmi" >/dev/null
printf 'No HTML shell, active content, bad links, or module placeholders found.\n'
