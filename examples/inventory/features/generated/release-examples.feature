# Generated from specs/release-examples.md by scripts/examples.ts. Edit the table, then run npm run examples -- --write.
Feature: Examples of the release record
  Scenario: Release and repeat the release
    Given item "widget" has 5 available units
    When I run "reserve r1 widget 3"
    And I run "release r1"
    And I run "release r1"
    Then the last result is "ok"
    And 5 units remain available
  Scenario: Reject an unknown reservation
    Given item "widget" has 5 available units
    When I run "release missing"
    Then the last result is "unknown_reservation"
    And 5 units remain available
  Scenario: Keep a released reservation ID in use
    Given item "widget" has 5 available units
    When I run "reserve r1 widget 3"
    And I run "release r1"
    And I run "reserve r1 widget 1"
    Then the last result is "duplicate_reservation"
    And 5 units remain available
