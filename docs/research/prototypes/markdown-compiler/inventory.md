---
# Derived from the English below by english_source.py. Do not edit it.
# Rewrite it with: python english_source.py RECORD --write
name: inventory
summary: Hold units of an item for a customer, and give the units back.
state: stock
types:
  item:
    means: The name of one kind of goods.
    schema: {type: string, minLength: 1}
  count:
    means: A number of units. It can be zero.
    schema: {type: integer, minimum: 0}
  quantity:
    means: The number of units that one reservation holds. It is never zero.
    schema: {type: integer, minimum: 1}
  label:
    means: The name that a customer gives to a reservation.
    schema: {type: string, minLength: 1}
  status:
    means: The state of a reservation.
    schema:
      enum: [active, released]
  allocation:
    means: Units of one item that the shop keeps for a purpose.
    schema:
      type: object
      required: [item, quantity]
      properties:
        item: {$ref: item}
        quantity: {$ref: quantity}
  reservation:
    means: An allocation that a customer holds with a label.
    extends: allocation
    schema:
      type: object
      required: [label, status]
      properties:
        label: {$ref: label}
        status: {$ref: status}
  stock:
    means: The goods that the shop can give to customers.
    schema:
      type: object
      required: [available units, reservations]
      properties:
        available units:
          type: object
          propertyNames: {$ref: item}
          additionalProperties: {$ref: count}
        reservations:
          type: array
          items: {$ref: reservation}
errors:
  unknown item: The stock has no record of the item.
  unknown reservation: No reservation has the label.
  duplicate reservation: A reservation has the label already.
  insufficient stock: The quantity is more than the available units.
functions:
  supply:
    kind: action
    phrase: the stock has {units} units of {item}
    params: {units: count, item: item}
  reserve:
    kind: action
    phrase: I reserve {quantity} units of {item} as {label}
    params: {quantity: quantity, item: item, label: label}
    errors: [unknown item, duplicate reservation, insufficient stock]
  release:
    kind: action
    phrase: I release {label}
    params: {label: label}
    errors: [unknown reservation]
  available units:
    kind: query
    phrase: '{result} units of {item} are available'
    params: {item: item}
    result: count
  total units:
    kind: query
    phrase: the total units of {item} are {result}
    params: {item: item}
    result: count
  reservation count:
    kind: query
    phrase: the reservation count is {result}
    params: {}
    result: count
instances:
  opening stock:
    type: stock
    value:
      available units: {widget: 5, gadget: 0}
      reservations: []
---

# Inventory

Hold units of an item for a customer, and give the units back.

This module is the worked example for the [Markdown compiler design](../../markdown-compiler.md).
[compile.py](compile.py) reads it and writes the files in [generated](generated/).

The Definitions section declares the words: types, errors, the functions and their step
phrases, and the opening values. The sections after it use only those words and a small, fixed
set of grammar words. You edit only the English. [english_source.py](english_source.py) writes
the frontmatter from the heading, the paragraph above, and the Definitions section, as
[decision 0008](../../../decisions/0008-english-source.md) says. Each section has one role:

| Section | Role | Compiled to |
| --- | --- | --- |
| Definitions | The types, errors, functions, and values of the module | The frontmatter, which english_source.py writes |
| Procedures | The body of each function, one instruction per step | Lean and Python functions |
| Rules | Statements that must hold for every stock | Types, theorems, and bounded checks |
| Scenarios | Examples of behavior | A `.feature` file, Lean checks, and runs on the model |
| Rationale | Why the module works this way | Nothing. It is prose. |

## Definitions

The state of the module is a stock.

| Term | Meaning | Structure |
| --- | --- | --- |
| item | The name of one kind of goods. | An item is text that is not empty. |
| count | A number of units. It can be zero. | A count is a whole number that is 0 or more. |
| quantity | The number of units that one reservation holds. It is never zero. | A quantity is a whole number that is 1 or more. |
| label | The name that a customer gives to a reservation. | A label is text that is not empty. |
| status | The state of a reservation. | A status is active or released. |
| allocation | Units of one item that the shop keeps for a purpose. | An allocation has an item and a quantity. |
| reservation | An allocation that a customer holds with a label. | A reservation is an allocation. A reservation also has a label and a status. |
| stock | The goods that the shop can give to customers. | A stock has available units (a count for each item) and reservations (a list of reservations). |

| Error | Meaning |
| --- | --- |
| unknown item | The stock has no record of the item. |
| unknown reservation | No reservation has the label. |
| duplicate reservation | A reservation has the label already. |
| insufficient stock | The quantity is more than the available units. |

| Function | Kind | Step phrase | Takes | Returns | Can fail with |
| --- | --- | --- | --- | --- | --- |
| supply | action | `the stock has {units} units of {item}` | units (a count) and an item | nothing | nothing |
| reserve | action | `I reserve {quantity} units of {item} as {label}` | a quantity, an item, and a label | nothing | unknown item, duplicate reservation, insufficient stock |
| release | action | `I release {label}` | a label | nothing | unknown reservation |
| available units | query | `{result} units of {item} are available` | an item | a count | nothing |
| total units | query | `the total units of {item} are {result}` | an item | a count | nothing |
| reservation count | query | `the reservation count is {result}` | nothing | a count | nothing |

The opening stock is a stock with 5 available units of "widget", 0 available units of "gadget", and no reservations.

## Procedures

### reserve

1. If the item is not in the stock, fail with unknown item.
2. If a reservation has the label, fail with duplicate reservation.
3. If the quantity is more than the available units of the item, fail with insufficient stock.
4. Decrease the available units of the item by the quantity.
5. Add an active reservation with the label, the item, and the quantity.

### release

1. Find the reservation with the label, or fail with unknown reservation.
2. If the reservation is released, stop.
3. Increase the available units of the item of the reservation by the quantity of the reservation.
4. Mark the reservation as released.

### supply

1. Set the available units of the item to the units.

### available units

1. Return the available units of the item.

### total units

1. Return the available units of the item plus the sum of the quantity of each active reservation of the item.

### reservation count

1. Return the number of reservations.

## Rules

- The available units of an item are never negative.
- The quantity of a reservation is never zero.
- When an action fails, the stock does not change.
- When you release the same label again, the stock does not change.
- When you reserve or release, the total units of each item do not change.

## Scenarios

### Scenario: Reserve and release

- Given the stock has 5 units of "widget"
- When I reserve 3 units of "widget" as "r1"
- Then it succeeds
- And 2 units of "widget" are available
- When I release "r1"
- Then it succeeds
- And 5 units of "widget" are available

### Scenario: Release the same label again

- Given the stock has 5 units of "widget"
- When I reserve 3 units of "widget" as "r1"
- And I release "r1"
- And I release "r1"
- Then it succeeds
- And 5 units of "widget" are available
- And the reservation count is 1

### Scenario: Reject a quantity above the available units

- Given the opening stock
- When I reserve 6 units of "widget" as "r1"
- Then it fails with insufficient stock
- And 5 units of "widget" are available

### Scenario: Reject an unknown item

- Given the opening stock
- When I reserve 2 units of "bolt" as "r1"
- Then it fails with unknown item

### Scenario: Reject a duplicate label

- Given the stock has 5 units of "widget"
- When I reserve 2 units of "widget" as "r1"
- And I reserve 2 units of "widget" as "r1"
- Then it fails with duplicate reservation
- And 3 units of "widget" are available

### Scenario: Reject an unknown reservation

- Given the opening stock
- When I release "missing"
- Then it fails with unknown reservation

## Rationale

A reservation keeps units for a customer before the shop ships them. The shop
must never promise units that it does not have, so a reservation fails before
it can take more than the available units.

A release is safe to repeat. A customer or a retry can send the same release
twice, and the second release must not give the units back again. The rule
about the total units states the same promise for every stock, not only for the
stocks in the scenarios.
