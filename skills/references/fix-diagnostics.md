---
term: diagnostic fixes
---

# Fix ubiq diagnostics

Run `ubiq check --json`, group the diagnostics by code, and fix errors before warnings.
Fix through `ubiq.yaml`, `.ubiq/glossary/`, and `.ubiq/overlays/` unless the owner allows
edits to owned docs.

- **E002 unresolved:** for a typo, fix the reference (if editing is allowed) or add an
  overlay alias. For a rename, add the old name as an alias, or update the references.
  For a missing record, add a record or an overlay. For a delimiter match that is not
  a reference, add it to the delimiter's `except` or set `only_known`.
- **E003 ambiguous:** qualify it: `[[ns:term]]`.
- **E001 duplicate:** keep one record and move the other name into its `aliases`. When
  a glob registers a copy of a record, stop globbing the copy.
- **E006 / E007 catalog:** bring the inventory and the records back in sync.
- **E013 field value:** set the link label to the value the message names, or fix the
  field in frontmatter. When the fragment names no field or heading, fix its spelling.
- **E005 / E008:** fix the file or setting the message names.
- **W001 orphan:** a warning, not an error. The [maintain-ubiq](../maintain-ubiq/SKILL.md)
  pass reviews orphans.

Never delete a failing reference, mark a live doc `historical`, widen a delimiter
`except`, or lower a kind's severity or `scans` under `references:` just to pass.
