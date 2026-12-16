# Generated from specs/release-examples.md by scripts/examples.ts. Edit the table, then run npm run examples -- --write.
Feature: Examples of release-examples
  # REQ-RELEASE: The service releases an active reservation. Release restores its quantity to the item and changes its status to released. Repeated release succeeds without changing stock.
  Scenario: Release and repeat the release
    Given item "widget" has 5 available units
    When I run "reserve r1 widget 3"
    Then the result is "ok"
    When I run "release r1"
    Then the result is "ok"
    When I run "release r1"
    Then the result is "ok"
    And "widget" has 5 units left
  # REQ-RELEASE: The service rejects an unknown reservation.
  Scenario: Reject an unknown reservation
    Given item "widget" has 5 available units
    When I run "release missing"
    Then the result is "unknown_reservation"
    And "widget" has 5 units left
  # REQ-RELEASE: Release restores its quantity to the item and changes its status to released.
  Scenario: Keep a released reservation ID in use
    Given item "widget" has 5 available units
    When I run "reserve r1 widget 3"
    Then the result is "ok"
    When I run "release r1"
    Then the result is "ok"
    When I run "reserve r1 widget 1"
    Then the result is "duplicate_reservation"
    And "widget" has 5 units left
