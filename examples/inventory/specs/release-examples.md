# Release examples

These examples run against the service. `npm run check` runs each row and compares its result
and its units left, and it renders the rows as `features/generated/release-examples.feature`.
A person or an agent edits this table, and nothing else, to change what a release must do.
The [release requirement](../requirements/release.md) says why.

| Example | Stock | Steps | Result | Units left |
| --- | --- | --- | --- | --- |
| Release and repeat the release | widget 5 | reserve r1 widget 3; release r1; release r1 | ok | 5 |
| Reject an unknown reservation | widget 5 | release missing | unknown_reservation | 5 |
| Keep a released reservation ID in use | widget 5 | reserve r1 widget 3; release r1; reserve r1 widget 1 | duplicate_reservation | 5 |
