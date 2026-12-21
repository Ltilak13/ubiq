# Native schema validation

`ubiq check` validates explicitly selected files against JSON Schema Draft 2020-12.
Repositories without `schemas:` keep their existing behavior.

```yaml
schemas:
  - schema: .ubiq/schemas/domain.schema.json
    files: [.ubiq/knowledge/model.yaml]
    format: document
  - schema: .ubiq/schemas/frontmatter.json#/$defs/rule
    files: [rules/*.md]
    format: frontmatter
```

`schema` names a local JSON or YAML schema. An optional fragment selects a definition.
`files` is a nonempty list of repository glob patterns. Every pattern must match a file.
`format` is `document` (the default) or `frontmatter`.
Frontmatter mode requires a YAML mapping between opening and closing `---` markers.
All bindings that select a file apply to it.

Schemas can share definitions through fragment references, in the same document or in
another schema file of the repository, named relative to the referencing file
(`"$ref": "tracking.yaml#/properties/pr"`). Ubiq copies each referenced file into the
schema's `$defs` before validating, so every reference is checked as same-document.
Fragments must select declared schema locations, such as `$defs`, `properties`, or `items`.
Annotation data in `examples`, `default`, or `const` cannot be a schema target.
A file outside the repository and a remote URL are unsupported and never fetched. An omitted `$schema` selects Draft 2020-12.
Other explicit dialects fail validation.

The schema parser preserves JSON value types. YAML `true` and `false` are booleans,
while legacy spellings such as `on` remain strings. Decimal integers and numbers
are numeric values. Duplicate keys, cyclic values, non-string object keys, and
non-finite numbers fail validation. The existing vocabulary parser still preserves
its lexical values: term names such as `No` and IDs such as `007` remain strings.

JSON Schema `format` remains annotation-only. Use explicit constraints for required guarantees.
Use `required`, `enum`, `const`, `if`/`then`, and composition to define each type's form.
The array's `items` reference selects its type definition. Keep one canonical definition
for each type and specialize it where the domain requires different fields.

## Record graph integrity

JSON Schema checks an individual document's shape. The optional root `x-ubiq`
extension adds cross-record checks and coverage against the registered glossary.
Its declarations belong to the schema and travel with the schema version.

```json
{
  "x-ubiq": {
    "collections": {"scripts": "script", "hooks": "hook"},
    "domains": "domains",
    "relationships": "relationships",
    "interactions": "interactions",
    "roles": {
      "invokes": {"from": ["hook"], "to": ["script"]}
    },
    "references": [
      {"kind": "hook", "field": "handler", "target_kind": "script", "relationship": "invokes"}
    ],
    "coverage": {"glossary": true, "exclude": []},
    "evidence": true
  }
}
```

Selectors name top-level arrays and must be distinct. A record contains `id`,
`kind`, `domain`, `source`, and nonempty `evidence`. A domain contains `id` and
nonempty `evidence`. A relationship contains `id`, `from`, `to`, `kind`, and one
evidence object. An interaction contains domain IDs in `from` and `to`, plus a
nonempty `via` array of relationship IDs. Schemas can require more fields.

The normal check enforces:

- Unique identities within records, domains, and relationships, plus unique record sources.
- Existing domains and relationship endpoints, with endpoint types permitted by `roles`.
- Each configured reference field resolves to its target type and has exactly one matching relationship.
- Each cross-domain relationship has an interaction with the same endpoint domains.
- Every registered glossary source has a typed record or an explicit coverage exclusion.
- Every record has evidence for its primary source. Evidence files remain within the repository.

Each evidence object contains `path`, a SHA-256 digest in `sha256`, and an exact
nonempty source excerpt in `anchor`. The digest covers the paragraph that holds the
first occurrence of the anchor: the run of lines around it that are not blank, joined
with newlines, as UTF-8. A file with no blank lines is one paragraph. An edit elsewhere
in the file is not drift, so drift means the supporting text changed and needs review.
The check rejects missing files, changed digests, and missing excerpts. The drift
error names the paragraph's current digest; `ubiq check` never writes it. Matching evidence proves source freshness, not the truth of an interpretation.

Coverage exclusions have this form:

```json
{"source": "skills/upstream/SKILL.md", "reason": "This repository does not own the upstream skill."}
```

A `glob` entry replaces `source` when one reason holds for every registered file the
glob matches, so a new file under it needs no entry:

```json
{"glob": "skills/upstream/*/SKILL.md", "reason": "This repository does not own the upstream skills."}
```

An entry has a `source` or a `glob`, not both. Keep a `source` entry only for a file no glob
describes; one that a glob already matches fails as redundant. A glob excludes only the
registered files that no typed record represents: a typed record that matches stays covered,
while a `source` entry that names a typed record's source still fails.

Exclusions must identify registered sources. Stale exclusions, globs that match no registered
source, and sources that are both represented and excluded fail. Upstream symlinks can be excluded without
copying their records into the owned corpus. Coverage concerns registered sources;
it does not discover every unregistered file in a repository.

## Relationships declared in the schema

A property that holds record names can say what they name. The annotation
`"x-ubiq-ref": {"ns": "feature", "edge": "requires"}` (optional `acyclic` and
`single`, booleans) on a string or string-list property makes each value resolve to a
record in `ns` (E006 otherwise, at the field's line) and makes an edge named `edge`
that `ubiq graph --kind requires` selects. An invalid annotation is E008. It applies
to files bound with `format: frontmatter`. `ref_fields` keeps working; a top-level
field that `ref_fields` already names is resolved once, by `ref_fields`.
With `"within": "steps"` the values are instead keys of the file's top-level `steps`
mapping (plan step `requires`); no edge is made.
Decision records (`docs/decisions/[0-9]*.md`, `.ubiq/schemas/decision.yaml`) use it for
`supersedes`; `ubiq maps --write` regenerates the index list that `ubiq check` verifies.

## Errors and maintenance

| Code | Meaning |
| --- | --- |
| E008 | Invalid binding, schema, or graph declaration |
| E009 | Unreadable or missing selected data, or a schema conformance failure |
| E010 | Record graph, source coverage, or evidence integrity failure |
| E021 | A field of a schema that declares readers names none, or names an unknown reader |
| W018 | A frontmatter field that has one value in every record that sets it, or a stale `x-ubiq-constant` reason |
| W035 | A plural property name that is not a list of its singular, a property that takes a value or a list of it, or a name with two shapes |

Schema conformance errors include the file and JSON Pointer. These errors fail
`ubiq check`, including `--json`, pre-commit, and the GitHub action.

A field that has the same value in every record holds no information: drop it, or
let a default stand for the value. W018 is a warning, so it does not fail the check.
Each bound file is one record, so steps of one plan count once. A field that fewer
than `constant_fields.min_records` records set is exempt (3 by default, set in
`ubiq.yaml`), so the first records of a new collection do not warn when they agree by
chance. A field whose schema allows a single value (`const` or a one-item `enum`) is
exempt too, because setting that field is the information.

When a field has one value by policy, say why beside it in the schema, and W018 skips it:

```yaml
by:
  x-ubiq-constant: One owner signs every review in this repository.
```

The reason must be a non-empty string (E008 otherwise). When a second value appears, W018
reports the reason as stale at the annotation: remove it.

`ubiq check` also compares the property names of the frontmatter schemas and of the files they
`$ref`. When one name is another with `s` or `es` added, the plural must be an array whose
`items` have a shape that the singular has somewhere. Otherwise W035 is reported at the plural
property. A property whose `oneOf` or `anyOf` has two branches, one an array of the shape of the
other, takes one value or a list of them, and W035 is reported at it. A property name that has two
shapes is reported at each later property, with the first as the one it is compared with; a
property under `if`, `then`, `else`, or `not` is not compared, a property with no keyword but
annotations is not compared, and a property with a reason is left out of the comparison. A shape is the schema with each `$ref` resolved and without `description`, `title`,
`default`, `examples`, `$comment`, or an `x-ubiq` keyword. When the difference is on purpose, say
why on the property with `x-ubiq-name: "<why>"`, a non-empty string. A value that is not one is E008.
Only schemas bound with `format: frontmatter`, and the files they `$ref`, are compared.

A field can name what reads it: `"x-ubiq": {"readers": ["symbol:pkg.module.name"]}`,
or `"people"` for a field that only people read. A symbol reader is the `id` of a
symbol record under `symbols.coverage`. Once a schema names a reader for one field,
every field of that schema needs one, or the check fails with E021. A nested field
takes the readers of the field that contains it unless it names its own.

When a source changes, inspect its meaning before updating its evidence digest.
Stage the schema and corresponding metadata changes together. Use the
[schema change workflow](../../references/schema-workflow.md) for migration, review, and promotion.
The normal checker validates; it never rewrites source files or promotes a candidate.
