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

# Lint through the pinned markdownlint-cli2 hook in .pre-commit-config.yaml, as CI and AGENTS.md do,
# so agents and CI run one version. Without the worktree venv the edit stands, but say so on stderr:
# a silent exit reads as a clean lint. Claude Code does not show the agent the stderr of a hook that
# exits 0, so this notice is not agent feedback.
if [[ ! -x .venv/bin/pre-commit ]]; then
  echo "The changed Markdown was not linted: .venv/bin/pre-commit is missing." \
    "Set up this worktree with scripts/dev-env.sh." >&2
  exit 0
fi

# The hook's args (--no-globs) lint only these files; the rules and ignores in .markdownlint-cli2.jsonc still apply.
# pre-commit exits 1 when the hook fails. markdownlint-cli2 exits 1 on findings and 2 on its own
# failure, such as an unreadable config, which pre-commit reports as "- exit code: 2". That and any
# failure of pre-commit itself, such as a failed linter install, leave the edit standing.
status=0
output=$(.venv/bin/pre-commit run markdownlint-cli2 --files "${files[@]}" 2>&1) || status=$?
if [[ $status -eq 1 && $output == *"- exit code: 2"* ]]; then
  printf '%s\n' "$output" >&2
  echo "markdownlint-cli2 failed (exit 2), so the changed Markdown was not linted." >&2
elif [[ $status -eq 1 ]]; then
  printf '%s\n' "$output" >&2
  echo "Fix these Markdown issues before continuing." >&2
  exit 2
elif [[ $status -ne 0 ]]; then
  printf '%s\n' "$output" >&2
  echo "pre-commit failed (exit $status), so the changed Markdown was not linted." >&2
fi
exit 0
