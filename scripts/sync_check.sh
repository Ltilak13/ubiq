#!/usr/bin/env bash
# The steps of the `sync-check` job in .github/workflows/ci.yml, one subcommand each, so that
# the tests run the same code as CI. The checkout is the pull request's merge commit, and its
# first parent is the base. RUNNER_TEMP holds the base worktree and the files that pass between steps.
#
#   base-sha         print the base commit, the key of the cache of the base's files
#   prepare          check out the base and install it
#   base-scenarios   run the base's goal scenarios, unless a cache restored their results
#   base-drift       read the drift of the base revision (needs GITHUB_TOKEN), unless a
#                    cache restored it
#   head-scenarios   run this pull request's goal scenarios
#   compare          fail on drift that the pull request adds, and add the pending list to
#                    the job summary
#
# `results.json` in RUNNER_TEMP depends only on the base commit, so the job caches it by base
# commit, under the key that the `apply` job of github-sync.yml saves on `main`. That job runs in
# another directory, so a restored file is reused only when the base worktree can read its
# feature paths. With UBIQ_GITHUB_READS set, the base and head checks share one read
# of GitHub, so they compare against the same state and the second check reads nothing again.
# A rate-limit error is final: another read would fail the same way and use more of the quota.
set -euo pipefail

temp="${RUNNER_TEMP:?RUNNER_TEMP is not set}"
base_tree="$temp/ubiq-sync-base"

# 1 with a list is drift, which `compare` reads. A crash also exits 1, but prints nothing.
read_base_drift() {
  local status=0
  bash "$temp/base-drift.sh" > "$temp/base-drift.json" || status=$?
  [[ $status -eq 0 || ($status -eq 1 && -s "$temp/base-drift.json") ]]
}

# `--results` drops a result whose feature path is outside its root, so a file with an absolute
# path into another checkout would read as scenarios that never ran.
readable_in_base() {
  python - "$1" "$base_tree" <<'PY'
import json, sys
from pathlib import Path

try:
    features = [Path(item["feature"]) for item in json.loads(Path(sys.argv[1]).read_text())["results"]]
except (OSError, ValueError, KeyError, TypeError):
    sys.exit(1)
base = Path(sys.argv[2]).resolve()
sys.exit(any(f.is_absolute() and not f.resolve().is_relative_to(base) for f in features))
PY
}

case "${1:-}" in
  base-sha)
    git rev-parse HEAD^1
    ;;
  prepare)
    # The event's base SHA can lag the merge commit when main has moved.
    git worktree add --detach "$base_tree" HEAD^1
    cd "$base_tree"
    python -m pip install -e '.[dev]'
    ;;
  base-scenarios)
    if [[ -s "$temp/results.json" ]]; then
      if readable_in_base "$temp/results.json"; then
        echo "reusing the cached scenario results of the base"
        exit 0
      fi
      echo "not reusing the cached scenario results: their feature paths are in another checkout"
    fi
    cd "$base_tree"
    export UBIQ_RUN_RECIPE=1 PYTHONPATH="$PWD/src"
    python scripts/run_sync_scenarios.py "$temp/results.json"
    ;;
  base-drift)
    cd "$base_tree"
    rm -f "$temp/base-drift.sh"
    if [[ -z "${GITHUB_TOKEN:-}" ]]; then
      echo "skipped: the drift check needs GITHUB_TOKEN to read issues"
      exit 0
    fi
    GITHUB_SHA="$(git rev-parse HEAD)"
    export GITHUB_SHA PYTHONPATH="$PWD/src"
    # The derived in-review labels follow open pull requests, so this pull
    # request's own opening can change them before github-sync applies.
    # The last step runs this command again if GitHub changes during the job.
    printf 'cd %q && GITHUB_SHA=%q PYTHONPATH=%q exec python -m ubiq.cli sync github --check --ref HEAD --ignore-derived --results %q\n' \
      "$PWD" "$GITHUB_SHA" "$PYTHONPATH" "$temp/results.json" > "$temp/base-drift.sh"
    if [[ -s "$temp/base-drift.json" ]]; then
      echo "reusing the cached drift of the base" >&2
      cat "$temp/base-drift.json"
      exit 0
    fi
    ok=0
    read_base_drift || ok=1
    cat "$temp/base-drift.json"
    exit "$ok"
    ;;
  head-scenarios)
    python -m pip install -e '.[dev]'
    UBIQ_RUN_RECIPE=1 python scripts/run_sync_scenarios.py "$temp/head-results.json"
    ;;
  compare)
    # What the check prints also goes to the job summary: it lists what merging will change.
    compare() {
      local status=0
      python -m ubiq.cli sync github --check --ignore-derived \
        --results "$temp/head-results.json" --baseline "$temp/base-drift.json" \
        > "$temp/compare.out" 2> "$temp/compare.log" || status=$?
      cat "$temp/compare.out"
      cat "$temp/compare.log" >&2
      {
        echo "Pending on merge:"
        echo '```json'
        cat "$temp/compare.out"
        echo '```'
        cat "$temp/compare.log"
      } >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
      return "$status"
    }
    compare && exit 0
    [[ -f "$temp/base-drift.sh" ]] || exit 1
    if grep -q 'rate limit' "$temp/compare.log"; then
      echo "Not reading the base drift again: the API rate limit is used up." >&2
      exit 1
    fi
    # Another pull request can merge after the base read, so the head sees GitHub
    # changes that the base drift misses. Read the base again and compare once more.
    echo "Reading the base drift again: GitHub can change during this job." >&2
    read_base_drift || exit 1
    compare
    ;;
  *)
    echo "usage: $0 prepare|base-scenarios|base-drift|head-scenarios|compare" >&2
    exit 2
    ;;
esac
