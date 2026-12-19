---
symbols:
  Membership:
    id: symbol:ubiq.readmes.Membership
    feature: field-links
    term: Membership
    unreferenced: It is the item type of the lists that declarations returns and check_membership takes, so callers read its fields without naming it.
    scenarios: [tests/test_readme_composition.py::test_overlay_membership_uses_source_location_and_overlay_line]
    params:
      type: object
      additionalProperties: false
      properties:
        readme: {"x-python-kind": "positional-or-keyword", "x-python-type": "Path"}
        record: {"x-python-kind": "positional-or-keyword", "x-python-type": "Path"}
        source: {"x-python-kind": "positional-or-keyword", "x-python-type": "Path"}
        line: {"x-python-kind": "positional-or-keyword", "type": "integer", "x-python-type": "int"}
      required: [readme, record, source, line]
    result: {}
    errors: false
  declarations:
    id: symbol:ubiq.readmes.declarations
    feature: field-links
    term: declarations
    scenarios: [tests/test_readme_composition.py::test_overlay_membership_uses_source_location_and_overlay_line]
    params:
      type: object
      additionalProperties: false
      properties:
        cfg: {"x-python-kind": "positional-or-keyword", "x-python-type": "Config"}
        glossary: {"x-python-kind": "positional-or-keyword", "x-python-type": "Glossary"}
      required: [cfg, glossary]
    result: {"x-python-type": "tuple[list[Membership], list[Diagnostic]]"}
    errors: false
  check_membership:
    id: symbol:ubiq.readmes.check_membership
    feature: field-links
    term: check membership
    scenarios: [tests/test_readme_composition.py::test_only_managed_links_are_memberships]
    params:
      type: object
      additionalProperties: false
      properties:
        cfg: {"x-python-kind": "positional-or-keyword", "x-python-type": "Config"}
        glossary: {"x-python-kind": "positional-or-keyword", "x-python-type": "Glossary"}
        declarations: {"x-python-kind": "positional-or-keyword", "x-python-type": "list[Membership]"}
        refs: {"x-python-kind": "positional-or-keyword", "x-python-type": "list[Ref]"}
        historical: {"x-python-kind": "positional-or-keyword", "x-python-type": "set[Path]"}
      required: [cfg, glossary, declarations, refs, historical]
    result: {"type": "array", "x-python-type": "list[Diagnostic]"}
    errors: false
  generated:
    id: symbol:ubiq.readmes.generated
    feature: field-links
    term: generated
    scenarios: [tests/test_readme_generation.py::test_maps_previews_then_writes_only_the_managed_section]
    params:
      type: object
      additionalProperties: false
      properties:
        cfg: {"x-python-kind": "positional-or-keyword", "x-python-type": "Config"}
        glossary: {"x-python-kind": "positional-or-keyword", "x-python-type": "Glossary"}
        historical: {"x-python-kind": "positional-or-keyword", "x-python-type": "set[Path]"}
      required: [cfg, glossary, historical]
    result: {"x-python-type": "list[tuple[Path, Callable[[str], str | None]]]"}
    errors: false
---

# readmes.py

## `Membership`

A record's declaration of its intended README and declaration location.

## `declarations`

Resolve record and overlay declarations and report invalid targets.

## `check_membership`

Check managed field links against declared memberships, respecting historical pages.

## `generated`

List each live README with declared members and the rewrite that `ubiq maps` applies to its one managed section.
