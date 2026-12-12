"""Names that vulture reports but that are in use.

`vulture` scans `src/ubiq` only, so a name that only tests call is reported.
List a name here only with the reason, and remove the entry when the name goes.
Run `vulture` to check; it fails on any unused code that is not listed.
"""
# ruff: noqa: B018, F821
# This file is read by vulture and never imported or run.

# Public API that tests exercise but no module in src/ubiq calls.
check_integrity  # integrity.py: the model check; tests/test_integrity.py drives it
load_glossary  # glossary.py: reads through a new index; commands share one through read_glossary, and step glossary-module of plan simplification cites its signature
frontmatter_fields  # records.py: the uncached reader; tests/test_field_values.py drives it
popitem  # index.py: FrozenDict blocks dict.popitem, a change no module in src/ubiq makes
record_parts  # proof.py: scripts/cited_test_edits.py and scripts/cited_checks_fail_on_base.py share it
load_data  # schemas.py: the uncached reader; scripts/review_freshness.py and tests read through it, and commands read through the index
release_inclusion  # record_maps.py: one pull request's inclusion; releases() shares one history scan instead
require  # support.py: documented for users, `from ubiq.support import require`
skip_reason  # support.py: reads the `runtime` pytest marker; tests/test_support.py drives it

# Kept for a reason the call graph cannot see.
sidecar_version  # records.py _read_fields: part of the lru_cache key, so a changed sidecar is re-read
clear, insert, reverse  # index.py FrozenDict and FrozenList: overrides that make a change raise TypeError
call  # pytest_runtest_makereport: pytest passes `call` to the hook by name
