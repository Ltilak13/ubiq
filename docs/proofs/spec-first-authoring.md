# Spec-first authoring proof

This page records the [no-code authoring](../goals/no-code-spec-goal.md) proof for the
command line, the `no-code-authoring-proof` step of the
[no-code dogfood plan](../plans/no-code-dogfood.md). It shows a change to `ubiq check`
that starts in the [README membership spec](../specs/readme-membership.md), and a rule
change that needs no code. It records local runs only. The CI runs that the goal
criterion cites are the owner's to add after review.

## The change: name a missing managed section

A README that holds no managed section cannot hold a field link. Before this change,
`ubiq check` said the record "has no field link", which sends the author to look for a
link when the markers are what is missing. The spec now requires the report to name the
section.

1. The spec commit adds the scenario "A README with no managed section is reported as
   missing the section" and changes nothing else. It is `a2cb207` in the branch history.
2. The scenario fails against the CLI as it stood at that commit:

   ```sh
   git checkout a2cb207
   .venv/bin/python -m pytest tests/scenarios/test_spec_scenarios.py -q -p no:cacheprovider --tb=line
   ```

   ```text
   AssertionError: [{'code': 'E015', 'message': 'README.md has no field link to this record in a managed section', 'file': 'glossary/feat...
   FAILED tests/scenarios/test_spec_scenarios.py::test_a_readme_with_no_managed_section_is_reported_as_missing_the_section
   1 failed, 6 passed in 0.09s
   ```

3. The implementation commit changes `check_membership` in
   [readmes.py](../../src/ubiq/readmes.py) and the one test that pinned the old message.
   With it, the same command passes every scenario of the spec.

To rerun the failing half, check out the spec commit named above and run the command in
step 2. To rerun the passing half, run it on the branch tip.

## The rule change through records alone

`readme_field` in `ubiq.yaml` names the key that declares README membership. The scenario
"A configured field name declares membership" sets `readme_field: lists` in a record and
expects `ubiq check` to apply the rule to `lists`. It passes against the CLI before the
change above, so no Python edit stands behind it: the rule moved by editing
`ubiq.yaml` and the record.

## What the owner adds

- The CI run of the spec commit, where the new scenario fails.
- The CI run of the implementation commit, where it passes.
- The citation of both runs on the goal criterion, and the review that its
  [evidence policy](../policies/goal-evidence.md) requires. No criterion changed status here.
