---
name: countdown
types:
  count: {schema: {type: integer, minimum: 0}}
  stride: {schema: {type: integer, minimum: 1}}
  amount: {schema: {type: integer}}
  note: {schema: {type: string}}
fields:
  remaining: count
  step size: stride
  balance: amount
  label: note
  tries: count
errors:
  out of tries: The procedure ran out of repeats.
---

# Countdown

## Procedures

### serve

This procedure may not end.

1. Repeat while the label is not empty.
   1. Set the label to served.
