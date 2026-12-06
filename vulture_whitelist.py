"""Names that vulture reports but that are in use.

`vulture` scans `src/ubiq` only, so a name that only tests call is reported.
List a name here only with the reason, and remove the entry when the name goes.
Run `vulture` to check; it fails on any unused code that is not listed.
"""
# ruff: noqa: B018, F821
# This file is read by vulture and never imported or run.

# Public API that tests exercise but no module in src/ubiq calls.
check_integrity  # integrity.py: the model check; tests/test_integrity.py drives it
frontmatter_fields  # records.py: the uncached reader; tests/test_field_values.py drives it
release_inclusion  # record_maps.py: one pull request's inclusion; releases() shares one history scan instead
require  # support.py: documented for users, `from ubiq.support import require`
skip_reason  # support.py: reads the `runtime` pytest marker; tests/test_support.py drives it

# Unused on main but in the area of open PRs, so whitelisted rather than deleted.
GitHub.bot_markers  # sync.py: no caller in src; only tests/test_sync.py calls it. Candidate for removal.

# Kept for a reason the call graph cannot see.
sidecar_version  # records.py _read_fields: part of the lru_cache key, so a changed sidecar is re-read
call  # pytest_runtest_makereport: pytest passes `call` to the hook by name
