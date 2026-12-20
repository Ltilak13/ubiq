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

### send to each

1. For each reservation:
   1. Set the label to sent.

### retry

1. Repeat at most 3 times:
   1. Set the label to tried.
2. Fail with out of tries.
