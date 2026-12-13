#!/usr/bin/env bash
# Run the Release workflow's version, pin, validation and recipe steps for the next tag,
# without the push, the tag or the GitHub release. Run from a checkout with full history
# and tags; it rewrites pyproject.toml and the pinned files, so use a throwaway checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
temp="${RUNNER_TEMP:-$(mktemp -d)}"
export GITHUB_OUTPUT="$temp/release-output"
: > "$GITHUB_OUTPUT"
export RELEASE_BUMP="${RELEASE_BUMP:-patch}" RELEASE_TAG="${RELEASE_TAG:-}"
export RELEASE_BASE_SHA="$(git rev-parse HEAD)" DEFAULT_BRANCH="${DEFAULT_BRANCH:-main}"
python scripts/release_version.py version
tag="$(sed -n 's/^tag=//p' "$GITHUB_OUTPUT")"
python scripts/check_release_docs.py --update-pin "$tag"
RUNNER_TEMP="$temp" scripts/release_validate.sh
receipt="$temp/no-code-passed"
rm -f "$receipt"
UBIQ_NO_CODE_RECEIPT="$receipt" scripts/check_no_code_recipe.sh
python scripts/check_self_adoption.py "$temp/adoption-results.json" --recipe-receipt "$receipt"
echo "Release dry run passed for $tag."
