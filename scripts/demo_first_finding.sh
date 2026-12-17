#!/usr/bin/env bash
# Reach a first finding on a fresh repository: init, then check a broken link.
# Fails unless `ubiq check` prints an unresolved-reference finding within 60 seconds.
# Set UBIQ to the ubiq executable to use (default: ubiq on PATH).
set -euo pipefail

UBIQ="${UBIQ:-ubiq}"
LIMIT=60
demo="$(mktemp -d)"
trap 'rm -rf "$demo"' EXIT
cd "$demo"
start=$SECONDS

git init -q
mkdir -p .ubiq/glossary
printf -- '---\nterm: session\n---\n\nA period of play.\n' > .ubiq/glossary/session.md
# The link misspells "session", so no record defines its destination.
printf 'Start a [session](.ubiq/glossary/sesion.md).\n' > README.md

echo "$ ubiq init"
"$UBIQ" init
echo "$ ubiq check"
status=0
# macOS has no `timeout`; the elapsed-time check below still enforces the limit there.
run=("$UBIQ" check)
if command -v timeout >/dev/null 2>&1; then run=(timeout "$LIMIT" "${run[@]}"); fi
output="$("${run[@]}")" || status=$?
echo "$output"

elapsed=$((SECONDS - start))
if [ "$status" -eq 0 ] || ! grep -q "E002 unresolved reference" <<<"$output"; then
  echo "demo: no finding printed (ubiq check exited $status)" >&2
  exit 1
fi
if [ "$elapsed" -gt "$LIMIT" ]; then
  echo "demo: first finding took ${elapsed}s, over ${LIMIT}s" >&2
  exit 1
fi
echo "demo: first finding in ${elapsed}s"
