Feature: No-code dogfood
  Scenarios that prove the steps of the no-code dogfood plan (no-code-dogfood.md).
  A scenario tagged @<step> proves that step: the sync closes the step's issue when
  every scenario tagged with it passes.
  Steps: tests/scenarios/test_plan_scenarios.py.

  @scoped-record-maps
  Scenario: Eligible views come from presets
    Given the configured record-type presets
    When I preview map generation
    Then it lists each eligible view with its owner, question, and destination
    And a view with an empty selection is reported, not generated

  @scoped-record-maps
  Scenario: Preview by default, write only managed content
    Given the configured record-type presets
    When I run generation without "--write"
    Then nothing is written
    And with "--write" only managed destinations change

  @scoped-record-maps
  Scenario: A changed relationship makes the map stale
    Given current maps
    When a source relationship changes
    Then "ubiq check" flags the map, and passes after regeneration

  @scoped-record-maps
  Scenario: Markdown links match the diagram's targets
    Given current maps
    Then every node's click target in each map has the same link in the Markdown list

  @scoped-record-maps
  Scenario: Release inclusion comes from merge ancestry
    Given a step with "pr: 40", a release tag that contains its merge, and one that doesn't
    Then the first release includes the step and the second doesn't
    And a release tag that does not exist is an error, not "unknown"

  @scoped-record-maps
  Scenario: One selection drives both outputs
    Given the two pilot views from #220
    When a node's canonical target changes and I regenerate
    Then the Mermaid click target and the Markdown link both change
    And two paths to the same record produce one node
    And a repeat generation is byte-for-byte identical

  @candidate-scope-review
  Scenario: The report carries evidence with locations
    When I run the scope review on the fixture repository
    Then each candidate lists its occurrences, owners, resolved meaning, and overlapping text with file and line
    And evidence that isn't available is marked as unavailable

  @candidate-scope-review
  Scenario: The report is deterministic and agentless
    Given model credentials are unset
    When I run the scope review twice
    Then both reports are identical

  @candidate-scope-review
  Scenario: Discovery advises, declarations enforce
    Given the review finds new candidates and a declared reference is broken
    When I run "ubiq check --json"
    Then it fails only on the broken declared reference

  @candidate-scope-review
  Scenario: The scorecard shows the review
    When I generate the adoption scorecard
    Then it links to the review or says whether it ran

  @readme-generation
  Scenario: Generation previews, then writes only the managed section
    Given a README with prose around a managed feature section
    When I run the generator
    Then it prints a diff and writes nothing
    And with "--write" only the text between the markers changes

  @readme-generation
  Scenario: A collapsed section is still validated
    Given the managed section inside a "<details>" block with a missing member and a stale value
    When I run "ubiq check"
    Then it reports both with their source locations

  @readme-generation
  Scenario: Field links outside the managed section are checked
    Given a stale field link in README prose outside the markers
    When I run "ubiq check"
    Then it reports the link

  @readme-generation
  Scenario: A claim links to a goal criterion
    Given a README link to a goal record and its "AC6"
    When I run "ubiq check"
    Then the link resolves
    And a reference cycle between criteria is reported, not followed

  @readme-generation
  Scenario: Regeneration is idempotent
    Given the README after one "--write"
    When I run the generator again
    Then it reports no changes
