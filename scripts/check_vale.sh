#!/usr/bin/env bash
# Run Vale on this repository's prose with the vocabulary that its glossary records export.
# `.vale.ini` says which style runs on which files; the generated files are not committed.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
bin="$(mktemp -d)"
trap 'rm -rf "$bin"' EXIT
"$root/scripts/install_vale.sh" "$bin"
cd "$root"
mkdir -p .vale/styles/config/vocabularies/Ubiq .vale/styles/Ubiq
ubiq terms --format vale-vocab > .vale/styles/config/vocabularies/Ubiq/accept.txt
ubiq terms --format vale-swap > .vale/styles/Ubiq/Swap.yml
"$bin/vale" --config .vale.ini README.md AGENTS.md docs skills src/ubiq/features
