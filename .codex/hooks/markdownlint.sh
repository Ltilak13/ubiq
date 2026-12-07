#!/usr/bin/env bash
# Gives agents markdownlint feedback after they edit Markdown, because Markdown and Mermaid are the interface people and agents edit.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

# Hooks send a JSON payload on stdin that this script does not need.
cat >/dev/null || true

files=()
while IFS= read -r file; do
  files+=("$file")
done < <(
  git diff --name-only --diff-filter=ACMR HEAD -- '*.md'
  git ls-files --others --exclude-standard -- '*.md'
)

# An edit that changed no Markdown has nothing to lint and nothing to report.
if [[ ${#files[@]} -eq 0 ]]; then
  exit 0
fi

# Without the linter the edit stands, but say so on stderr: a silent exit reads as a clean lint.
# Claude Code does not show the agent the stderr of a hook that exits 0, so this notice is not agent feedback.
if ! command -v markdownlint-cli2 >/dev/null 2>&1; then
  echo "markdownlint-cli2 is not on PATH, so the changed Markdown was not linted." \
    "Install it (npm install --global markdownlint-cli2) or run: npx markdownlint-cli2" >&2
  exit 0
fi

# --no-globs lints only these files; the rules and ignores in .markdownlint-cli2.jsonc still apply.
if ! output=$(markdownlint-cli2 --no-globs -- "${files[@]}" 2>&1); then
  printf '%s\n' "$output" >&2
  echo "Fix these Markdown issues before continuing." >&2
  exit 2
fi
exit 0
