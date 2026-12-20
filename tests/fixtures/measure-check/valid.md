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

### drain

1. Repeat while the remaining is more than 0. The remaining decreases each time.
   1. If the remaining is more than 5:
      1. Decrease the remaining by 2.
   2. Otherwise:
      1. Decrease the remaining by 1.

### drain by stride

1. Repeat while the remaining is at least the step size. The remaining decreases each time.
   1. Decrease the remaining by the step size.

### drain with a guard

1. Repeat while the label is not empty. The remaining decreases each time.
   1. If the remaining is less than 1, stop.
   2. Decrease the remaining by 1.
