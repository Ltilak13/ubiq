"""Names that vulture reports but that are in use.

`vulture` scans `src/ubiq` only, so a name that only tests call is reported.
List a name here only with the reason, and remove the entry when the name goes.
Run `vulture` to check; it fails on any unused code that is not listed.
"""
# ruff: noqa: B018, F821
# This file is read by vulture and never imported or run.

# Public API that tests exercise but no module in src/ubiq calls.
load_data  # schemas.py: reads a data file without an index, for scripts/review_freshness.py and tests; commands read through their index
load_glossary  # glossary.py: reads through a new index; commands share one through read_glossary, and step glossary-module of plan simplification cites its signature
popitem  # index.py: FrozenDict blocks dict.popitem, a change no module in src/ubiq makes
strength  # proof.py: Checker.strength, the strength of each formal checker (decision 0030); step evidence-strength of plan checked-evidence puts it in the proof text
record_parts  # proof.py: scripts/cited_test_edits.py and scripts/cited_checks_fail_on_base.py share it
release_inclusion  # record_maps.py: one pull request's inclusion; releases() shares one history scan instead, and step scoped-record-maps of plan no-code-dogfood cites its tests

# Kept for a reason the call graph cannot see.
clear, insert, reverse  # index.py FrozenDict and FrozenList: overrides that make a change raise TypeError
call  # pytest_runtest_makereport: pytest passes `call` to the hook by name
