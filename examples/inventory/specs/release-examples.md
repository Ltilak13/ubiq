---
requirement: REQ-RELEASE
---

# Release examples

These examples run against the service. `npm run check` ties each row to the sentences of the
[release requirement](../requirements/release.md) that it cites, runs each row against the service, and
renders the rows as `features/generated/release-examples.feature`, which cucumber then runs.
A person or an agent edits this table, and nothing else, to change what a release must do.

- `Requirement` is a requirement ID of `.ubiq/trace.json`, a colon, and the sentences of that requirement
  that the row shows, word for word. The `requirement` of the front matter is the requirement that this table owns: every sentence of it needs a row, and a requirement with no row fails.
- `Steps` are operations separated by `;`. Each step must succeed, or name its result after `=>`.
  `Result` is the result of the last step.
- `Units left` is the stock of the item after the last step.

| Example | Requirement | Stock | Steps | Result | Units left |
| --- | --- | --- | --- | --- | --- |
| Release and repeat the release | REQ-RELEASE: The service releases an active reservation. Release restores its quantity to the item and changes its status to released. Repeated release succeeds without changing stock. | widget 5 | reserve r1 widget 3; release r1; release r1 | ok | 5 |
| Reject an unknown reservation | REQ-RELEASE: The service rejects an unknown reservation. | widget 5 | release missing | unknown_reservation | 5 |
| Keep a released reservation ID in use | REQ-RELEASE: Release restores its quantity to the item and changes its status to released. | widget 5 | reserve r1 widget 3; release r1; reserve r1 widget 1 | duplicate_reservation | 5 |
