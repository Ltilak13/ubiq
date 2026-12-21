# ubiq spec (stage 1 — deterministic linker)

This document is itself checked. Its explicit references must resolve, or
`ubiq check` fails this repo.

## Model

The vocabulary is a set of terms. Each [term](../glossary/term.md) (UB-1) is defined by exactly one
[glossary record](../glossary/glossary-record.md) (UB-2) within its [namespace](../glossary/namespace.md) (UB-3). Documents use terms via
references (UB-4); the linker resolves every [reference](../glossary/reference.md) against the glossary and emits a
[diagnostic](../glossary/diagnostic.md) (UB-5) for anything broken. A [delimiter](../glossary/delimiter.md) (UB-6) is an extra explicit
wrapper; an [overlay](../glossary/overlay.md) (UB-7) is sidecar frontmatter for a file the linter does not own;
a [catalog](../glossary/catalog.md) (UB-8) is a JSON/YAML inventory of terms that is not itself a glossary.

Resolution rules, in order: an explicit qualified reference resolves within its namespace
only; an explicit unqualified reference resolves across all namespaces and must land on
exactly one [record](../glossary/glossary-record.md). A colon qualifies a reference only when the text before it
names a [namespace](../glossary/namespace.md) in the glossary; otherwise the colon is part of the name, so a
term such as `ratio:2` stays linkable. `::` is never a separator, so `stitch::x` is one
unqualified name. Markdown links to registered records or configured
glossary locations resolve by destination, regardless of the visible label.
A missing destination or a file without a defining record is E002.
An id reference resolves against record `id:` fields. Configured
[delimiters](../glossary/delimiter.md) (UB-6) are explicit references with the same rules. An [overlay](../glossary/overlay.md) (UB-7)
is sidecar frontmatter linked to a source file the linter does not own. A [catalog](../glossary/catalog.md)
is an inventory (not a second glossary): entries must resolve, and optional `cover`
globs require every matching record to be listed. Catalog entries resolve by ID
before name; coverage credits only a uniquely resolved record. An ambiguous entry
can produce E003 and leave its candidate records uncovered (E007). `items` names the array of entries:
a plain key such as `skills`, or a JSONPath subset of dotted member names with `[*]` and an optional
leading `$.`, such as `plugins[*].name` or `$.capabilities.skills[*].id`. Each selected value must be a
string, or E005 names the catalog and path. Filters, slices, indexes, `..`, and quoted names are config
errors. The subset is valid RFC 9535; the library choice in
[decision 0005](decisions/0005-jsonpath-selection.md) applies if full JSONPath is needed.
With `term: path`, each entry is a repository-relative file path, not a record: an entry
that names no file is E006 at its line, and a file matching `cover` that no entry lists is
E007. A catalog may name a `glob` instead of `cover`, alone or with a `file`: every file the
glob matches is listed, by the records it defines (or by its path, with `term: path`), so
there is no E007. A matched file that defines no record is E006, and a glob that matches
no file is E005. A `file` beside a glob holds only the exceptions: entries for records
outside the glob. A catalog with a glob takes no `cover`. This repository describes its GitHub workflows, `action.yml`, and
`.pre-commit-hooks.yaml` this way in `.ubiq/catalogs/workflows.json`, because GitHub
validates workflow YAML and the description cannot live inside it; each entry's
`implements` names the feature records it implements, through [x-ubiq-ref](../glossary/x-ubiq-ref.md), and `reads` names, one list per namespace, the records it reads or
enforces (an unknown record is E006 at its line). Each of those files
also validates against a SchemaStore schema vendored in `.ubiq/schemas/vendor/`; `pins.json` there names each file's
source, retrieval date, and hash. Docs listed under `historical`
are scanned for mentions and resolved refs. Unresolved vocabulary links,
`[[old]]`, and `/old-name` do not fail the build.

A glossary glob may set `ns` and `term_field` for every file it matches, so existing
frontmatter (`name:`) can be a record without adding fields to those files.
A glob may set `term_from: stem` instead of `term_field`, for files with no name field
(such as `commands/web3-audit.md`): each file is a record named after its file name
without the extension, in the glob's `ns`. Setting both is E008, as is any other
`term_from` value. Aliases, `id`, and `ref_fields` still come from frontmatter or an overlay.
`only_known: true` on a [delimiter](../glossary/delimiter.md) matches a token only if it is already a
glossary name. A delimiter's `ns` is the namespace that an unqualified token resolves
in; a qualified `/ns:name` overrides it. An ordered list `ns: [skill, command]` resolves
an unqualified token in the first namespace that defines it, so a name in both is one
reference to the first. Each `ns` entry must name a namespace in the glossary (E008).

A source path is registered once, including symlink aliases. Equivalent matching
glossary rules deduplicate; conflicting effective `term_field` or `ns` rules
report E008 with both rules. A file's own namespace does not override a conflict
between its selection rules. Distinct overlays targeting one resolved source
report E005; consolidate them instead of relying on filename order. Malformed
overlay metadata and missing sources also report E005.

An overlay on a source without a defining term is valid when it contains at least
one configured `ref_fields` key and no `term`, `ns`, `aliases`, `use_instead`, or `id` keys.
This applies whether a glossary glob selects the source or not. An empty reference
list is valid. The overlay creates no term. Its reference fields are checked
normally, so unresolved targets report E006. Other overlays still require a
defining term in the source or a nonempty `term` in the overlay.

An overlay `source:` can name a heading, such as `CONCEPTS.md#discovery`, so a
section of a document the linter does not own is a record. The fragment is one of
the file's heading slugs, compared without case. The record is named after the
heading text unless the overlay sets `term`, and its `ns`, `aliases`, `use_instead`, and `id`
come from the overlay. A Markdown link resolves to it only when its fragment
names that heading; other links to the file resolve to the file's own record.
A section record owns no file. A missing heading and two overlays on one heading
report E005.

## Reference kinds

Each kind of [reference](../glossary/reference.md) has one policy: the regions it matches in, how it
resolves, what it reports, and whether it links its term for W002.

| Kind | Reported as | Resolves by | Reports | Scans by default | Can scan |
|---|---|---|---|---|---|
| `wiki` | explicit | name, then id | E002 | address, comment | inline_code, address, comment |
| `delimiter` | explicit | name, then id | E002 | inline_code, comment | inline_code, address, comment |
| `markdown` | markdown | destination | E002 | comment | comment |
| `id` | id | id | E004 | comment | inline_code, address, comment |
| `field` | field | id, then name | E006 | frontmatter only | nothing |
| `catalog` | catalog | id, then name | E006, E007 | inventory only | nothing |
| `value` | value | destination | E013 | prose only | comment |
| `mention` | mention | name | W002 | prose only | inline_code, address, comment |
| `link` | link | nothing | W007 | prose only | comment |

Every prose kind also matches plain prose. An address is a link or image
destination, a bare URL or email, or a raw HTML tag. `references:` composes
overrides onto the table, per kind: `severity` (`error`, `warn`, or `off`) and
`scans` (the list of regions, replacing the default). A `warn` kind reports its
codes as warnings, which never fail the check, and an ambiguous ref (E003) takes
its kind's severity too. An `off` kind reports nothing, and its refs stay indexed
for `ubiq terms --refs`. `unlinked_mentions` is shorthand for the mention severity, off by default.

A `link` ref is a relative Markdown link to a file or directory that does not
exist, when no record or glossary rule claims the destination; such a link
would otherwise be a `markdown` ref. It never resolves, so it always reports
W007, a warning by default. URLs, anchor-only links, root-relative paths, and
links outside the repository are not `link` refs. W004 handles Markdown links that leave an `edges.install` directory and
resolve only after installation, or target an external installed directory.
Other missing destinations still report W007. A path-shaped wiki-link to
a missing file (`[[MISSION.md]]`) is not a reference of any kind.

A `value` ref names a frontmatter field instead of copying its value into prose,
so the value keeps one home. It is an ordinary Markdown link whose fragment is a
top-level frontmatter field name of the link's target, and whose label is the
field's value:

```markdown
Takes [10](#pct) percent off.                  pct of the file it is written in
Orders save [10](glossary/discount.md#pct)%.   pct of another record's file
```

In a link to an existing local Markdown file that has frontmatter, a fragment
names either an anchor or a field. Anchors are the file's GitHub-style heading
slugs and the HTML `id` and `name` attributes in its prose, the same set W004
uses. Slugs come from ATX headings, also after block quote or list markers, and
from setext headings over a whole paragraph, with `-1` suffixes for duplicates.
Heading text drops HTML tags after decoding entities, emphasis markers, and
link brackets and destinations. Frontmatter is never a heading, and anchors in
code or HTML comments do not count. Known gaps: no other inline markup is
interpreted, and container nesting beyond a marker prefix is not tracked.

A fragment that names an anchor is an ordinary link, so an anchor wins over a
same-named field: to value-link that field, rename the heading. Any other
fragment is a `value` ref for a top-level field of the file or of an overlay on
it, whose non-null fields win. Field names are case-sensitive; headings are not.
A fragment that names no such field reports E013, so a misspelled field fails;
W004 leaves those fragments to E013. Fragments into files without frontmatter
stay unchecked, and so do links with a query. A repository whose anchors ubiq
cannot slug sets `references.value.severity: warn` (or `off`).

The label must equal the field's value as plain text: one enclosing emphasis is
dropped, one enclosing code span is literal, other backslash escapes are undone, and whitespace runs, including
a line break in the value, compare as one space on both sides. A label that
wraps across lines is a known gap: it is not read as a link, so it is not checked. A list of strings reads as
its items joined by `, `. A null field, a mapping or other non-text value, or a
label that differs reports E013, which names the current value. A link to
another record still counts as its Markdown reference, and the restated-value
warning (W008) masks link labels, so the label is not a restated value.
`scan.value_of` returns the text a ref names, so a renderer and the check read
fields the same way; another repository's record reads that repository's
overlays.

No configuration can contradict a guarantee: a setting that would is E008, and a
test fails if this spec stops stating one. The guarantees are that fenced code
blocks are excluded from prose scanning, frontmatter is never scanned as prose, definition lines
produce no references, a plain-prose mention can never fail the build, and an
include link that resolves nowhere always fails it (see Composition edges).

## README composition

A registered record can declare which READMEs list it with a frontmatter string
or list of strings. The field is `readme` by default. Set `readme_field` in
`ubiq.yaml` to use a different key. A non-null declaration in an overlay takes
precedence over the record's own field. An empty list declares no memberships.

| Value | README |
|---|---|
| `root` | The repository's top-level `README.md` |
| `parent` | The nearest `README.md` above the record's containing folder, looking up to the repository root |
| A path | An existing Markdown file at that repository-relative path, such as `skills/README.md` |

Declared targets are scanned even when the `docs` globs do not select them.
Paths that are missing, ignored, or outside the repository report E015.

In each README, mark the entries for ubiq to check for membership with
standalone comments. Authors choose which field each link displays.

```markdown
<!-- ubiq:readme:start -->
- [Runs the close-out audit.](skills/closeout/SKILL.md#summary)
<!-- ubiq:readme:end -->
```

Every declared membership in a live README needs a field link in a managed section.
Historical READMEs are exempt from membership checks. A field
link to a registered record inside a managed section must have a corresponding
declaration. Reverse checks apply wherever scanned Markdown contains the
explicit markers. Links in examples and other prose outside
the markers still get normal field-value checks (E013). They do not count toward
membership. `ubiq check` reports discrepancies without editing the README.
When a declared README has no managed section, the report says the section is missing instead of a link.
A README line is a field link, so `ubiq sync` carries an edited line back to its field
and rewrites the record's other README lines ([editing a field link](#editing-a-field-link)).

`ubiq maps` generates the managed section of each live README that records declare. Without
`--write` it prints the diff, and with `--write` it changes only the lines between the markers.
A line that links to a declaring record keeps its place and its text around the link, and the
label becomes the field's value. A declaring record with no line gets
`- **name**: [value](path#field)` after the others, in order of name, showing its `summary` or
else its `description`. A line that links to no declaring record stays, so `ubiq check` still
reports it. A README with declarations needs exactly one managed section, and a record that
sets neither field is an error that writes nothing. A second run reports no change.

A link to a goal record whose fragment names one of its criteria (`goals/a.md#AC6`) names that
criterion and is not a field link. A fragment that names neither a heading, a field, nor a
criterion is still E013.

What `ubiq check` reports about membership, and where, is also stated as a
[spec with runnable scenarios](specs/readme-membership.md).

## Diagnostics

Every code is defined once, in [codes.py](../src/ubiq/codes.py), and `ubiq check --help` lists them.
The severity is the default: a `references:` or `edges:` setting can move a code off it. The table is
generated (`ubiq maps --write`), and `ubiq check` reports W021 when it is stale. The entries below it
give the detail of each code.

<!-- ubiq:reference view=diagnostics -->
| Code | Name | Severity | Meaning |
| --- | --- | --- | --- |
| `E001` | duplicate-definition | error | same name claimed by >1 record in one namespace |
| `E002` | unresolved-reference | error | a `[[term]]` with no defining record |
| `E003` | ambiguous-reference | error | an unqualified `[[term]]` defined in more than one namespace |
| `E004` | unresolved-id | error | id-pattern match with no record carrying that id |
| `E005` | invalid-record | error | a record file exists but its frontmatter cannot be parsed |
| `E006` | unresolved-field-ref | error | a frontmatter ref_fields value or catalog entry with no defining record (external_id_patterns whitelists ids defined outside records) |
| `E007` | catalog-cover-gap | error | a record matching a catalog's `cover` globs is not listed |
| `E008` | invalid-configuration | error | invalid settings or conflicting glossary selection rules |
| `E009` | schema-conformance | error | selected frontmatter or structured data violates its JSON Schema, or a target is missing |
| `E010` | graph-integrity | error | declared record coverage, relationships, source evidence, or Python symbol bindings are invalid |
| `E011` | include-cycle | error | a shared part includes itself through other parts |
| `E012` | part-input | error | an include names no value, or an undeclared one, for a part input |
| `E013` | field-value | error | a link to #field whose field is absent, null, not text, or not its label (in any file with frontmatter, a fragment that names no heading or anchor names a field) |
| `E014` | edge-cycle | error | records loop through an `acyclic` x-ubiq-ref edge, or goal criteria through `assessed_in` |
| `E015` | readme-membership | error | invalid README target or membership declaration/link mismatch |
| `E016` | criterion-scenario | error | a `scenario: true` criterion, feature or plan step has no tagged scenario, or a tag names no such record |
| `E017` | support-drift | error | a view disagrees with the support records |
| `E018` | adoption-scorecard | error | a configured scorecard is stale or its policy fails |
| `E019` | plan-unproved-step | error | a `done` plan has a step with no executable proof (`checks:`, `scenario: true`) and not `status: done` with a `review` |
| `E020` | missing-check | error | a criterion, feature or plan step cites a test in `checks:` that names no test function in the repository, or a formal check that names no definition in its file, cites the same check twice, names one test file in more than one entry, writes a test as a node id string instead of in a group, or has a malformed group of tests |
| `E021` | field-reader | error | a field of a schema that declares readers names none, or names a reader that is neither `people` nor a symbol record |
| `E022` | trial-record | error | a trial or persona record names a fixture, answer key, or file that is missing, a trial needs more passing runs than it makes, or a criterion names a trial that proves another criterion |
| `E023` | trial-result | error | a goal criterion's trial has no result file, a result cannot be read or has a run with no transcript, a result's commit is not in the history of the checked commit, or a fresh result records a verdict that grading its output again does not give, or does not record each task as many times as the trial runs it |
| `E024` | unprovided-precondition | error | a precondition (a target of an `x-ubiq-ref` edge with `provided_by`) that no record or several records provide, or an invoke or include edge to a record that needs it from a caller that does not provide it, need it, or reach its provider |
| `W001` | orphan-term | warning | defined but never referenced or mentioned outside its own record |
| `W002` | unlinked-mention | warning | a section mentions a term but never links it (once per term per section; `unlinked_mentions: warn` enables it) |
| `W003` | blocked-invoke | warning | an invoke edge the model cannot follow |
| `W004` | install-layout | warning | a link that resolves in only one of source tree and install |
| `W005` | drift | warning | a reference without an edge, or an edge the text never names |
| `W006` | coverage-scope | warning | a coverage pattern or exclusion matches nothing |
| `W007` | broken-link | warning | a relative link to a missing file that is not a record |
| `W008` | restated-value | warning | a record's prose repeats a `restated_values` field's value |
| `W009` | graph-block | warning | a `<!-- ubiq:graph -->` block that differs from `ubiq graph` output, or cannot be read |
| `W010` | support-end-of-life | warning | a support record is `supported` after its end-of-life date |
| `W011` | unproved-record | warning | a feature set to `shipped` or a plan step set to `done` with no proof: no `checks:`, no `scenario: true`, and no `review` |
| `W012` | unrouted-criterion | warning | a goal criterion with an issue and no scenario, assessment, or gap that routes it to proof |
| `W013` | related-view | warning | a `<!-- ubiq:related -->` table that differs from `ubiq graph --edge` output, or cannot be read |
| `W014` | judged-record | warning | a criterion, feature or plan step proved by a review alone whose review does not say why no test can prove it |
| `W015` | authored-diagram | warning | an opted-in Mermaid diagram makes an unsupported assertion or fails to match its records |
| `W016` | record-map | warning | a `<!-- ubiq:map -->` block that differs from `ubiq maps` output, selects nothing, names no view, or is missing |
| `W017` | unrouted-step | warning | a plan step with an issue (its own, or one the sync opens) and no `checks:`, `scenario: true`, or `status: done`, so its issue cannot close |
| `W018` | constant-field | warning | a frontmatter schema field with one value in every record that sets it, when `constant_fields.min_records` or more records set it (3 by default), or a stale `x-ubiq-constant` reason on a field with two or more values |
| `W019` | unrecorded-pr | warning | a plan step that landed (its proof passed, or its issue is closed) and names no `pr`; only `ubiq check --results FILE` or `--github` |
| `W020` | unreferenced-symbol | warning | a public symbol of a covered module that no other module, test, or record references, is no entry point, and whose record gives no `unreferenced` reason |
| `W021` | reference-block | warning | a `<!-- ubiq:reference -->` list of subcommands or feature records that differs from the parser or the records, or a `<!-- ubiq:schema-table -->` field table that differs from its schema |
| `W022` | proposed-decision | warning | a `proposed` decision that a document other than a decision, plan, or goal record links as the rule |
| `W023` | checked-table | warning | a `<!-- ubiq:check -->` table with a row that the records do not support, or that cannot be read |
| `W024` | proposed-goal | warning | a `proposed` goal that a step of an `active` plan advances |
| `W025` | checked-list | warning | a `<!-- ubiq:check as=ordered -->` list with an item that the records do not support, or that cannot be read |
| `W026` | checked-task-list | warning | a `<!-- ubiq:check as=tasks -->` list with a box that disagrees with its record, or that cannot be read |
| `W027` | checked-outline | warning | a document that lacks or misorders a section that a `<!-- ubiq:check as=outline -->` marker requires, or a marker that cannot be read |
| `W028` | duplicate-key | warning | a row of a generated or `<!-- ubiq:check -->` table whose key (the first column, or the columns `key=` names) an earlier row already has, or a `key=` column the table lacks |
| `W029` | stale-trial-result | warning | a trial result that recorded a digest for an input of the trial that has changed since |
| `W030` | use-instead-conflict | warning | a glossary `use_instead` word that is also a term or alias of a record, or that two records list |
| `W031` | unneeded-precondition | warning | a record provides a precondition that no record needs |
| `W032` | repeated-steps | warning | every scenario of a feature or rule starts with the same context steps, which belong in a `Background` |
| `W035` | field-name | warning | a property name of a frontmatter schema that breaks a field-name rule (a plural that is not a list of its singular, a value that is also allowed as a list of itself, or a name with two shapes) |
<!-- /ubiq:reference -->

- `E001` duplicate definition — one name (canonical or alias) claimed by two records in the
  same [namespace](../glossary/namespace.md), or one id claimed twice. The report is the consolidation work order.
- `E002` unresolved reference — an explicit [reference](../glossary/reference.md) with no defining [record](../glossary/glossary-record.md).
  Similar known names produce a suggestion for unresolved wiki-links or delimiters.
- `E003` ambiguous reference — a reference resolves to records with different qualified
  names. Records that share one qualified name are E001 instead, since qualifying cannot help.
  Qualify names in wiki-links, frontmatter fields, and catalog entries with a namespace.
- `E004` unresolved id — an id-pattern match with no record carrying that id.
- `E005` invalid record — a [record](../glossary/glossary-record.md) file exists but its frontmatter cannot be parsed
  (strict mode; `frontmatter: lenient` opts into line-based parsing for non-YAML dialects).
  Unreadable records/catalogs, malformed overlays, duplicate overlay sources, and
  term, alias, `id`, or `ns` values that are not nonempty strings also use E005.
  A null value reads as absent. Malformed declarations never disappear silently:
  a `ref_fields` value that is not a string or list of strings, unparsable
  frontmatter in a document scanned for `ref_fields` (strict mode), and a catalog
  entry that is not a string or number are E005 too.
- `E006` unresolved field ref — a value in a configured `ref_fields` frontmatter field,
  a value of a schema property annotated [x-ubiq-ref](../glossary/x-ubiq-ref.md) (the message names its namespace),
  or a [catalog](../glossary/catalog.md) entry with no defining [record](../glossary/glossary-record.md) by id or name (with `term: path`, no file);
  `external_id_patterns` whitelists ids defined outside records.
- `E007` catalog cover gap — a [record](../glossary/glossary-record.md) matching a [catalog](../glossary/catalog.md)'s `cover` globs is
  not listed in the inventory (with `term: path`, a file).
- `E008` invalid configuration — invalid YAML, unknown settings, field shapes, regular
  expressions, delimiter or `references:` settings, a delimiter `ns` that names no namespace
  in the glossary, conflicting glossary rules, or a setting that contradicts a guarantee. The message names the field or rules.
- `E009` schema conformance failure — selected frontmatter or structured data violates its declared JSON Schema, or a target is missing. A `symmetric` [x-ubiq-ref](../glossary/x-ubiq-ref.md) field that its target does not declare back is E009 too.
- `E010` graph integrity failure — declared record coverage, relationships, source evidence, or Python symbol bindings are invalid.
- `E013` field value — a link into a file with frontmatter whose fragment names no
  anchor of that file, and whose field is absent, null, or not text, or differs
  from the label. The fragment may be a dotted path into nested maps, such as
  `symbols.MAX_READ_WORKERS.value`: a top-level field named by the whole fragment wins, then
  a heading or HTML anchor, then the path is walked, taking at each level the longest key
  that is a prefix of the rest (a key may contain a dot). A path does not index a list, and
  a path that names no value is E013. The message names the value to use. Also reported when a configured
  fence pattern names a missing frontmatter field.
- `E015` README membership — a declaration is invalid or names an unavailable README,
  a record is missing its field link in a declared README, or a managed field
  link points to a record that does not declare that README. The report points
  to the declaration field or the unexpected link.
- `E016` criterion scenario — a goal criterion with `scenario: true` has no scenario
  tagged with its label (`@AC1`) in the feature file beside the goal (`<goal>.feature`),
  or a scenario there is tagged with a label that names no such criterion. A feature record
  or plan step with `scenario: true` is checked the same way, tagged with its name. See
  [criterion scenarios](github-sync.md#criterion-scenarios).
- `E020` missing check — a goal criterion, plan step, or feature record cites a test in
  `checks:` that names no test function or method in the repository: the file is missing,
  the name is not defined there, or the value is not a `path.py::test` node id. A formal
  citation (`CHECKER:PATH#NAME`) is reported the same way when its checker is unknown, its
  file is missing or outside the repository, or the file defines nothing of that name. Also
  reported for a check cited twice, a malformed group of tests, a test file named by more
  than one entry of one `checks:` list, whose tests belong in one group, and a test written as
  a node id string: a test is cited only in the group of its file, and the message names it. Also
  reported for an `edits:` entry whose `test` the same criterion, step, or feature does not cite in
  `checks:`, including one on a record part with no `checks:`; the message names the test and the
  record part, and says to cite the test or remove the entry. Reported at the line that cites it, or
  at the line of the `edits:` entry. See [cited tests](github-sync.md#cited-tests) and
  [formal citations](github-sync.md#formal-citations).
- `E022` trial record — a [trial](trials/README.md) names a fixture directory or an answer key that
  the repository lacks, or needs more passing runs than it makes; a persona reads a path pattern that
  matches no file; or a goal criterion names a trial that proves another criterion. A trial that names
  a missing goal, criterion, persona, or skill, and a criterion that names a missing trial, are E006.
- `E023` trial result — a goal criterion names a [trial](trials/README.md#results) that has no
  result file, a result file cannot be read or has a run with no transcript, a result's commit is not
  in the history of the checked commit, or a fresh result records a verdict that grading its output
  again does not give, or does not record each task as many times as the trial runs it.
- `W029` stale trial result — a trial result records a digest for an input of the trial that has
  since changed. The report names the inputs.
- `W001` orphan term — a [term](../glossary/term.md) defined but never used outside its own record. Warning,
  not error: new terms are born orphaned.
- `W002` unlinked mention — a section mentions a [term](../glossary/term.md) but no wiki-link, delimiter,
  Markdown vocabulary link, or id reference in that section resolves to it. Reported
  once per term per section, at the first mention. A section starts at an ATX heading
  or the top of the file. Mentions on heading lines, in historical docs, in the term's
  own record, and in overlay sidecars are not reported. Plain-mention suggestions
  apply only to documents whose resolved paths are inside the checked repository.
  Dependency prose reached through symlinks or external paths belongs to its source
  repository. Explicit references in those documents are still checked. By default, link and image destinations,
  URLs, emails, path tokens (`skills/x/SKILL.md`, `x.sh`), HTML tags, HTML `<code>`
  elements, and HTML comments are not mentions; a mention in another
  link's label counts as linked. Off unless `unlinked_mentions: warn`;
  `unlinked_except` lists terms by name or qualified name.
- `W006` coverage scope — a `coverage.files` pattern matches no file, or a
  `coverage.exclude` glob matches no selected file. Only `ubiq coverage` reports it.
- `W007` broken link — a relative Markdown link to a missing file or directory that
  is not a [record](../glossary/glossary-record.md) (see the `link` kind). `references.link.severity` tunes it.
- `W008` restated value — a [record](../glossary/glossary-record.md)'s prose repeats the value of one of its own
  frontmatter fields listed in `restated_values` (`pct: 10` and "10% off"). Each
  value lives in frontmatter only. Fenced and inline code, links, wiki-links, URLs,
  HTML, and comments are not prose. Lists, booleans, one-character values, and
  values that spell the record's own term are not checked. A number inside a longer
  number (`10` in `100`, `10.5`, `10,000`, `2026-10-01`, or `10:30`) is not a match.
  Text matches ignore case, and a multi-word value may wrap across lines. Reported
  once per field, at the first restatement. Off unless `restated_values` lists fields.
  `ubiq sync` rewrites the restatements into field links (see Editing a field link).
- `W009` graph block — a `<!-- ubiq:graph -->` block (see Mermaid blocks) differs from
  the `ubiq graph --format mermaid` output for its selection, or cannot be read: an
  unknown attribute or kind, a target that names no single record, a missing closing
  marker, or no single fenced `mermaid` block between the markers. Reported at the
  block's opening fence, or at the marker when the block cannot be read.
  A `view=states` block also reports, at its line in the record, each transition that
  names an undeclared state, each empty state name, and each transition without `from`
  or `to`; the state-machine schema reports the last two as E009 where it is bound
  (see Record state diagrams).
- `W013` related view — a `<!-- ubiq:related -->` table (see Related views) differs from
  the `ubiq graph --edge` output for its selection, or cannot be read: an unknown or repeated
  attribute, a missing `target` or `edge`, a target that names no single record, or a
  missing closing marker. Reported at the opening marker. The message names the view and
  the declarations (record and file:line) that differ.
- `W015` authored diagram — an opted-in Mermaid diagram contains an unresolved node,
  an unsupported statement, or an arrow that disagrees with the records.
  See [Checking authored diagrams](#checking-authored-diagrams).
- `W023` checked table — a row of a `<!-- ubiq:check -->` table names no single record, or holds
  a field value or a relationship that the records do not support, or the table cannot be
  read. See [Checked tables](#checked-tables).
- `W024` proposed goal — a `proposed` goal that a step of an `active` plan advances: the goal says
  no work on it is scheduled, and the plan schedules some. Set the goal to `active`.
- `W025` checked list — an item of a `<!-- ubiq:check as=ordered -->` list names no single record,
  comes before a record that it requires, or the list omits a record that `complete=true` asks for,
  or the list cannot be read. See [Checked lists](#checked-lists).
- `W026` checked task list — a box of a `<!-- ubiq:check as=tasks -->` list is checked on a record
  whose field is not done, is empty on one whose field is done, or sits on an item that names no
  single record, or the list cannot be read. See [Checked task lists](#checked-task-lists).
- `W027` checked outline — a document that a `<!-- ubiq:check as=outline -->` marker selects lacks
  one of its required sections or has two in the wrong order, or the marker cannot be read or
  selects no document. See [Checked outlines](#checked-outlines).
- `W028` duplicate key — a row of a generated table or a `<!-- ubiq:check -->` table repeats the
  key of an earlier row, or `key=` names a column that the table lacks. See
  [Table keys](#table-keys).
- `W030` use-instead conflict — a glossary `use_instead` word that is also a term or alias of a
  record, or that two records list. The words compare as `normalize` writes them. See
  [Vale export](#vale-export).
- `W032` repeated steps — every scenario of a feature or rule starts with the same context steps.
  Reported at the first shared step of the first scenario. See [Repeated steps](#repeated-steps).
- `W016` record map — a `<!-- ubiq:map -->` block (see Record maps) differs from the
  `ubiq maps` output for its view, selects nothing, or names no view: an unknown preset,
  a file that defines no single owner record, or a missing or unknown `key`. Reported
  at the opening marker. A view that a `required: true` preset selects and whose owner
  has no block is also W016, reported at line 1 of the owner's file.
- `E011` include cycle — a [shared part](../glossary/shared-part.md) includes itself through Markdown links
  to other parts. The agent would read the same files forever.
- `E012` part input — an include names no value, or an undeclared value, for an
  input its part declares; or a part's `edges.include.inputs` field is not a
  mapping of input names to lists of values.
- `E014` edge cycle — records form a loop through an `x-ubiq-ref` edge whose
  annotation sets `acyclic: true`, for example features that `requires` each other.
  The message names the loop (`requires cycle: a -> b -> a`) at the first record's
  field. Only a top-level annotated field of a frontmatter-bound record is a node,
  because a nested field (a goal criterion's `requires`) has a source that is not a
  record of the namespace. A `within` annotation (plan step `requires`) is checked per
  file and the message gives each step's line. Goal criteria that point at one another
  through `assessed_in` loop the same way (`assessed_in cycle: a/AC1 (a.md:6) -> b/AC1
  (b.md:6) -> a/AC1`), and the message sits at the first criterion.
- `E019` unproved plan step — a plan with `status: done` has a step with no executable
  proof (`checks:` or `scenario: true`) and not `status: done` with a `review`. The sync closes the plan's issue with a comment that
  lists each step and its proof, so each step needs one.
- `E018` adoption scorecard — the configured view is stale or its optional policy fails.
- `E017` support drift — a view disagrees with the support records (see Support matrix).
- `W010` support end of life — a support record is `supported` after its end-of-life date.
- `W011` unproved record — a feature with `status: shipped`, or a plan step with `status: done`,
  has no proof: no `checks:`, no `scenario: true`, and no `review`.
- `W012` unrouted criterion — a goal criterion has an issue but no route to proof: no
  `checks:`, no `scenario: true`, not assessed `met` or `deferred`, not `partial` with a
  `gap`, and no `assessed_in`. The issue is the criterion's own `issue`, or the one the sync
  opens for a criterion with a `priority` (its own or the goal's) or under `create: always`.
  `unassessed` records no review, so it is not a route. The step form is W017.
- `W014` judged record — a goal criterion met, a plan step done, or a feature shipped by a
  `review` alone, whose review does not say why no test can prove it (`untestable`).
- `W017` unrouted step — a plan step has an issue but no route to proof: no `checks:`, no
  `scenario: true`, and not `status: done`. The issue is the step's own `issue`, or the one the
  sync opens for a step of an active plan that names no `issue` and no `pr`. Only a proved step
  closes its issue, so the issue would stay open after the work lands. A step that has not started
  (no `branch` and no `pr`), a partial step (one that sets `remaining`), a step of a proposed plan with no
  `issue`, and a step of an abandoned or done plan are not reported.
- `E021` field reader — a schema declares the readers of its fields, and one of its fields
  names none, or names a reader that is neither `people` nor the id of a symbol record
  (see Symbol records). A field names its readers with `"x-ubiq": {"readers": [...]}`.
  A nested field takes the readers of the nearest field that contains it unless it
  names its own. A schema that declares no readers is not checked. Reported in the
  schema file, on the first line that names the field. A declared reader does not prove
  that the code reads the field; a scenario of that symbol does.
- `E024` unprovided precondition — a precondition that no record or several records
  provide, or a caller that reaches a record needing it without its provider. See
  [Preconditions](#preconditions).
- `W031` unneeded precondition — a record provides a precondition that no record needs.
  See [Preconditions](#preconditions).
- `W018` constant field — a field of a frontmatter schema binding has the same value in
  every record that sets it, so it holds no information. A field at any depth counts
  (`steps.*.priority`), and each bound file is one record. A field that fewer than
  `constant_fields.min_records` records set is exempt; the setting in `ubiq.yaml` is a whole
  number of 2 or more, 3 by default, and any other value is E008. Two records of a young
  collection agree by chance. A field whose schema allows a single value (`const` or
  a one-item `enum`) is exempt, and so is a boolean that holds its schema `default`, and so is a value that
  departs from the schema `default` while a record omits the field, since that record takes the default.
  Reported once per binding and field, at the first record that sets it.
  A field constant by policy says why on its schema object, `x-ubiq-constant: "<why>"`, and
  is exempt. The reason is a non-empty string on the schema of an object property; anything
  else is E008. When the field has two or more values across the records that set it, the
  reason is stale: W018 reports it in the schema file, at the annotation, and asks to remove it.
- `W035` field name — a property name of a frontmatter schema that breaks a field-name rule. See [Field names](#field-names).
- `W019` unrecorded pull request — a step of an active or done plan names no `pr` while it landed:
  its proof passed in `ubiq check --results FILE`, or its `issue` is closed on GitHub with
  `ubiq check --github`. The step looks free to start though its work merged. Plain `ubiq check`
  reads neither, so it does not report W019. `ubiq sync github --record-prs` writes the missing `pr`.
- `W020` unreferenced symbol — a public symbol of a module under `symbols.coverage` has no
  reference from another Python file, tests included, or from a record (see Python symbol
  records). Reported at the definition. Entry points are not reported: a script in
  `pyproject.toml`'s `[project.scripts]`, a function its module puts in the CLI command table
  (`set_defaults(fn=name)`), and a plugin hook (`pytest_*`). Any other symbol is not reported
  when its record's `unreferenced` field says why. The check runs alongside vulture, which
  finds code that nothing uses at all.
- `W021` reference block — a `<!-- ubiq:reference view=NAME -->` block lists the subcommands
  (`view=commands`) or the feature records (`view=features`) and differs from the parser or the
  records, names another view, or has no closing marker. `ubiq maps --write` rewrites it.
  A `<!-- ubiq:schema-table schema=LOCATION -->` block (see Schema class diagrams) is reported
  the same way when its lines differ from the field table of that schema.
- `W022` proposed decision — a `proposed` decision that a document other than a decision, plan, or
  goal record links as the rule. The link treats the decision as settled, so accept it or remove the link.
- `W003` blocked invoke — an invoke edge targets a record whose
  `edges.invoke.blocked_by` field is true, so the model cannot invoke it.
- `W004` install layout — a link that leaves an `edges.install` directory resolves
  in the source tree or in the installed layout, but not both; a link into another
  repository's installed directory resolves in neither; a `#fragment` names no
  heading in the installed target; or an `edges.external` repository cannot be read.
- `W005` drift — a record in an `edges.drift.ns` namespace explicitly references
  another such record without an edge between them, or declares an invoke, route, or
  reference edge to one its text never names.

`references:` sets the severity of the codes a reference kind reports, and
`edges.<kind>.severity` that of an edge kind's constraints: E011, E012, W003, and
W005 for a declared edge (see Composition edges).

## Composition edges

A [composition edge](../glossary/composition-edge.md) connects the record that owns a document to a record it reuses.
A document's owner is the record defined in it, the record its overlay sources,
or the single record defined directly in an enclosing directory (a skill's sibling files).
The repository root never owns by directory. When `edges.install` is set, only
installed directories do.
Documents with no owner contribute no edges.

| Kind | Comes from | Constraint |
| --- | --- | --- |
| `invoke` | a value in an `edges.invoke.fields` field (default: `ref_fields` minus route and reference fields) | W003 when the target sets `blocked_by`; W005 when the source's text never names the target |
| `route` | a value in an `edges.route.fields` field (default: none) | W005 when the source's text never names the target |
| `reference` | a value in an `edges.reference.fields` field (default: none) | W005 when the source's text never names the target |
| `include` | a Markdown link to a record in an `edges.include.ns` namespace (default: `part`), or one that lands on another repository's record once installed | E011 on a cycle; E012 on a part input |
| *edge name* | a value of a schema property annotated [x-ubiq-ref](../glossary/x-ubiq-ref.md); the kind is the annotation's `edge` | E006 when the target is not in its namespace; E024 and W031 when the annotation sets `provided_by` ([preconditions](#preconditions)) |

Invoke and include edges are dependencies: the source needs the target to run.
A route edge points elsewhere without depending on the target, as in "not for X;
use Y". A reference edge identifies an informational example, comparison, or caller
without declaring a dependency or directing the reader to another workflow.
Route and reference edges are shown in graph walks but are not followed. So are
the edges that [x-ubiq-ref](../glossary/x-ubiq-ref.md) declares: they record order or containment, not a call.
Each configured edge field must also be in `ref_fields`, so every target resolves
(E006). A field may have only one edge kind; either
mistake is E008. Unresolved and ambiguous references make no edge. Invoke cycles
are allowed: two workflows can hand off to each other.

`edges.invoke.severity`, `edges.route.severity`, `edges.reference.severity`, and `edges.include.severity`
(`error`, `warn`, or `off`) set the severity of the codes in that kind's
Constraint column, the way `references:` does for a reference kind. Unset, each
code keeps its letter: E codes fail the build and W codes warn. A code moved off
its letter shows its severity next to it, as in `W003 (error)`. W004, and W005
for a missing edge, check links rather than edges, so no edge kind sets them.

A Markdown link from a live document is an include link when its destination is
a record in an `edges.include.ns` namespace or a path that a glossary rule with
such an `ns` matches. An include link that resolves nowhere fails the build
under any configuration. It is E002 at the `markdown` kind's severity, so while a
glossary rule sets an include namespace, `references.markdown.severity` other
than `error` is E008. No edge kind sets E002.

A part lists enumerated inputs in its `edges.include.inputs` field (default
`inputs`), such as `inputs: {mode: [new, existing]}`. Each include of that part
names one value per input as a code span followed by the input name, after the
link and before the next link or the end of the line: ``Follow
[checkout](../_shared/checkout.md) in `existing` mode.`` A missing or undeclared
value is E012.

`edges.drift.ns` turns on W005 for records in those namespaces. Only wiki-links,
delimiters, and Markdown links count as references for a missing edge; plain
mentions satisfy a declared edge but never require one. An edge in either
direction counts, so a skill may name its callers. Overlay prose describes edges,
so it counts for neither direction.

`edges.install` globs select files whose directory installs as a sibling under
one root, keeping its name. A link leaving such a directory is resolved twice:
in the source tree, and textually from the installed path, the way an agent
normalizes `..`. Links inside the directory are the same in both layouts. W004
covers every Markdown link to a Markdown document, part or not; links to scripts
and other files, and paths written in code spans, are not checked. Two installed
directories with the same name would install at one path, which is also W004.
When such a link resolves once installed and has a `#fragment`, the fragment must
match a heading slug (GitHub style) of the installed target.

`edges.external` lists other repositories (paths relative to the root, absolute,
or starting with `~`) whose own `edges.install` directories join the same install
root. A local directory wins a name over an external one, the way installers let
a personal skill override a clone. Between external repositories the first
listed wins a name, independent of checkout paths, and every other directory
with that name is one W004 naming both repositories. A relative link can reach another repository
only once installed, so W004 checks links that land in an external directory
instead of E002, and reports them only when they resolve in neither layout. An
external repository that is missing, has invalid configuration, or installs
nothing is one W004; while it is unreadable, links to directory names that nothing
here installs are not checked, so CI without the other checkout does not fail.
Include links are the exception: one that does not resolve in the source tree
stays E002 unless it resolves once installed.

A link that lands, once installed, on a file that another repository's record
owns (by that repository's own owner rules) is an include edge to that record,
with or without a `#fragment`. No field here can name that record, so the link
is the only declaration, and it resolves only once installed, where the agent
reads the text in place. Because it is an include, the target's `blocked_by`
setting does not apply. Inside one repository, a link to a record outside
`edges.include.ns` stays a reference even with a `#fragment`: files often link
each other's sections without a loop, and a record-level edge cannot tell which
section the agent reads, so E011 and overlap's `restates_include` would report
relations that do not hold. Another repository's records are named
`<repository>/<ns>:<term>`, where `<repository>` is its directory name, or its
full path when two `edges.external` entries share one, so they never collide with
a record here. Ubiq reads only that repository's glossary rules and overlays, one
frontmatter per record: not its other documents, and not its edges, so a walk
ends at its record. E011 therefore finds no cycle through it, and E012 checks the
inputs of parts here only. W005 counts the edge as declared, but references here
resolve only to records here, so it never asks for an edge to another
repository's record; a glossary stub that stands for an upstream skill is a
separate record. While a repository is unreadable, links into it make no edge.
The checks that another repository's `sync` adds (E016, E019, E020, W011, W012, W014,
W017) run in its own `ubiq check`, not in a check here.

`graph --json` returns `target`, `view` (`dependencies` or `callers`), `count`,
and `edges`, each with `kind`, `source`, `target`, `file`, and `line`. Without a
target it lists every edge. `--callers` follows incoming edges; `--depth` limits
hops; `--kind` filters by kind. A kind is one of the four above, or the edge name that
an [x-ubiq-ref](../glossary/x-ubiq-ref.md) annotation declares (`--kind requires`). A `ref_fields` field name
selects the edges that field declares too, so `--kind requires` finds a record's
`requires:` list whether the schema annotates it or `ref_fields` names it. An unknown
kind exits 2. A walk shows route edges where it reaches them
but does not follow them. A target that names no single record exits 1. A name
defined here wins, the way a local directory wins once installed; a name nothing
here defines resolves in `edges.external` repositories, and `<repository>/<name>`
names a record there directly. `--callers` from such a record lists the records
here that include it, then their callers.

### Schema class diagrams

Run `ubiq diagram schema` to see which fields and relationships the bound
schemas declare. It prints a Mermaid `classDiagram` with one class per distinct
schema location in `schemas:`, even if no records exist yet. Classes list
top-level properties, including those supplied by references and applicators.
The class name comes from the schema file stem or the final component of a
bound fragment. When names repeat, the labels include their full locations.
Special characters in names are percent-encoded for Mermaid.

Each distinct [x-ubiq-ref](../glossary/x-ubiq-ref.md) edge from a schema to a namespace produces a
labeled association. A namespace maps to the schema bindings that share a file
pattern with its glossary rule. Where none match, the renderer looks for a
schema of that name without an explicit namespace. When a namespace has no unique binding, it gets its own
labeled endpoint. A `within` reference points to the named collection inside
its own record. Types, fields, and associations are sorted.

`ubiq diagram schema --format table` prints the same schemas as Markdown, one
section per distinct schema location with a table of its top-level fields,
sorted by name. The columns are field, type, required, expected values,
description, and links to. Type lists each declared `type`, and an array with
typed items reads `array of string`. Required is `yes` when the schema always
requires the field, `conditional` when only an `anyOf`, `oneOf`, `then`, or
`else` branch does, and `no` otherwise. Expected values lists each `enum`,
`const`, and `pattern` of the field and, prefixed `items:`, of its array items.
Description is the field's first `description`. Links to lists each
[x-ubiq-ref](../glossary/x-ubiq-ref.md) at or under the field as its edge and namespace, with `within`
when set. A schema with no top-level fields prints `No top-level fields.`
instead of a table. An invalid schema fails the command the same way it fails
the diagram, and no partial output prints.

To check a published copy, put the generated Mermaid fence between
`<!-- ubiq:graph view=schema -->` and `<!-- /ubiq:graph -->` on separate lines.
`ubiq check` reports W009 when the copy differs from the schema diagram.

To publish the field table of one schema, put `<!-- ubiq:schema-table schema=LOCATION -->` and
`<!-- /ubiq:schema-table -->` on separate lines, where `LOCATION` is a `schema:` location from
`ubiq.yaml`, written as it is there. The lines between them are that schema's table as
`ubiq diagram schema --format table` prints it, without the heading and the `Schema:` line.
A schema with no top-level fields gives the line `No top-level fields.` `ubiq check` reports
W021 at the opening marker when the lines differ, when `LOCATION` is bound to no files, when the
schema cannot be read, or when the closing marker is missing, and `ubiq maps --write`
rewrites the lines. A marker inside a fenced code block is an example. The table shows
only plain text, so write a link that a field's meaning needs in the prose beside the block.

To draw the path catalog (`term: path`), run `ubiq diagram workflows`. It prints a Mermaid `flowchart LR` with an
arrow from each feature in a catalog entry's `implements` to its file, and from the file to each record in its
`reads`; a file with neither is counted in `accDescr` and not drawn. To check a published copy, put the fence
between `<!-- ubiq:graph view=workflows -->` and `<!-- /ubiq:graph -->`; `ubiq check` reports W009 when it differs
from the catalog, and the command exits 1 when the repository has no path catalog or more than one.

### Record state diagrams

Run `ubiq diagram state <record>` to draw the state machine that one record
declares. Its frontmatter lists `states` (names) and `transitions` (mappings
with `from`, `to`, and an optional `on` event label):

```yaml
states: [draft, review, done]
transitions:
  - {from: draft, to: review, on: submit}
  - {from: review, to: done}
```

The command prints a Mermaid `stateDiagram-v2` with an `accTitle` and an
`accDescr`. States and transitions keep their declared order, and a repeated
transition prints once. [`.ubiq/schemas/state-machine.yaml`](../.ubiq/schemas/state-machine.yaml)
declares the shape: a nonempty list of distinct state names, and transitions with
nonblank `from` and `to` and an optional `on`. Bind it, or a copy, to the state
records under `schemas:` (or `$ref` its properties from their own schema) and E009
reports a malformed shape. Ubiq checks what JSON Schema cannot: each transition names
a declared state. It also refuses to draw an empty state name or a transition without
`from` or `to`, so a record that no schema checks cannot draw a broken diagram. For
any of these the command prints the record's file and the line, and exits 1.

To check a published copy, put the generated Mermaid fence between
`<!-- ubiq:graph view=states target=<record> -->` and `<!-- /ubiq:graph -->` on
separate lines. `ubiq check` reports W009 when the copy differs from the record.
When the record cannot be drawn, `ubiq check` reports W009 at the marker and at each
problem in the record.

### Mermaid blocks

`graph --format mermaid` prints the selected edges as a Mermaid `flowchart LR`
instead of text, and cannot be combined with `--json`. The selection and walk are
the ones above. Output is stable: nodes and edges are sorted by qualified name and
repeated edges print once. A node's id is its record name; when that name is `end`,
has characters Mermaid ids do not allow, or another selected record already took it,
the id is the sanitized qualified name and a `id["ns:name"]` line declares it. An
arrow carries its edge kind (`-->|include|`) only when the selection mixes kinds.
After `flowchart LR`, an `accTitle` line names the selection (`Dependencies of
<record>`, `Callers of <record>`, or `Composition graph` without a target) and an
`accDescr` line counts its records, edges and edge kinds, so screen readers can
describe the diagram. An empty selection prints `flowchart LR` and the two lines,
with `accDescr: No edges selected.`

A selected record with a frontmatter `priority` of `P1`, `P2`, or `P3` gets the
Mermaid class `priorityP1`, `priorityP2`, or `priorityP3`, respectively. The
classes set border widths of 4, 2, and 1 pixels. The accessible description
lists each styled record and its priority in qualified-name order. Other values leave the node
unstyled. Each node represents the whole record and uses its effective frontmatter,
including overlays. Nested criteria and plan steps are not separate graph nodes.

A Markdown document keeps a generated diagram between markers, each on its own
line:

~~~markdown
<!-- ubiq:graph target=apply-ubiq kind=include -->
```mermaid
flowchart LR
  accTitle: Dependencies of skill:apply ubiq
  accDescr: 2 records joined by 1 include edge.
  apply-ubiq --> schema-workflow
```
<!-- /ubiq:graph -->
~~~

The opening marker takes the `graph` selections as `name=value` attributes, all
optional: `target` (a record, resolved as for `graph`), `kind` (one or more of the
edge kinds or declaring field names, comma-separated), `depth` (a positive integer), and `callers=true`.
`ubiq check` reads the marked block in every live document of the repository,
regenerates it, and reports W009 when the fenced lines differ (trailing whitespace
aside). Ubiq never rewrites the block: paste the output of the `ubiq graph` command
the warning names. Markers inside fenced code blocks are examples and are not
checked, and the code's severity is not configurable.

### Checking authored diagrams

Put the Mermaid comment `%% ubiq:check` inside a fenced `mermaid` diagram to check
its assertions as written. For example, this flowchart asserts a dependency:

````markdown
```mermaid
flowchart LR
  %% ubiq:check
  accTitle: Graph block dependencies
  accDescr: Graph blocks require composition edges.
  blocks["feature:graph blocks"] -->|requires| edges["feature:composition edges"]
```
````

Use one statement per line. A node ID starts with a letter or underscore and may
contain letters, digits, underscores and hyphens. Ubiq resolves its label, or its
ID when unlabeled, using the same names, qualified names and aliases as `ubiq graph`.
Declare a node before or after its arrows.

| Diagram | Node declarations | Directed arrows |
| --- | --- | --- |
| `flowchart` (LR, RL, TD, TB or BT) | `a` or `a["label"]`, including on an arrow | `a --> b` or `a -->\|kind\| b` |
| `classDiagram` | `class a` or `class a["label"]` | `a --> b` or `a --> b : kind` |
| `stateDiagram`, `stateDiagram-v2` | `state "label" as a` | `a --> b` or `a --> b : kind` |

An arrow label names an edge kind, including one declared by a schema.
An unlabeled arrow requires exactly one matching kind in that direction.
State start and end markers (`[*]`) are drawing conventions; only the record
at the other end is checked. Blank lines, Mermaid comments, and single-line
`accTitle:` and `accDescr:` statements are allowed.

Use `%% ubiq:check complete` to also require every recorded edge between the
records visible in the diagram. Edges to records outside the diagram stay out of
scope. W015 points to the offending statement, or to the marker for missing
arrows. Unsupported statements in a checked diagram also receive W015.
Unmarked Mermaid diagrams keep their existing behavior.

### Checked tables

`<!-- ubiq:check -->` is the one marker for an author-written structure that ubiq checks
against the records. An `as` attribute names the structure, and a marker without it holds a
table. [Checked lists](#checked-lists) takes `as=ordered`, and
[checked task lists](#checked-task-lists) takes `as=tasks`, and
[checked outlines](#checked-outlines) takes `as=outline`. Each structure has its own
attributes and its own diagnostic code, and none is ever rewritten.

Put a hand-written table between `<!-- ubiq:check -->` markers, each on its own line, to
check every row against the records:

~~~markdown
<!-- ubiq:check record=Feature fields="Status=status" edges="Requires=requires" -->
| Feature | Status | Requires | Notes |
| --- | --- | --- | --- |
| [login](features/login.md) | shipped | [sessions](features/sessions.md), audit | Any text. |
<!-- /ubiq:check -->
~~~

Each row is a claim about one record. The attributes map columns, by their header text, to
what the row claims:

| Attribute | Value | A cell holds |
| --- | --- | --- |
| `record` | A column header | The row's record: one Markdown link to its file, or one name |
| `source` | `self` or a record name | The one record that every row is about (see below); use it instead of `record` |
| `fields` | `Column=field` pairs, separated by commas | The record's value of that frontmatter field |
| `edges` | `Column=kind` pairs, separated by commas | The records that an edge of that kind leads to from the row's record |
| `complete` | `true` | See below |
| `key` | Column headers, separated by commas | The row's key, which no other row repeats; the first column when omitted (see [Table keys](#table-keys)) |

Ubiq resolves a name as `ubiq graph` does: by name, qualified name or alias. A link names the
record that its file defines. An edge cell holds any number of links and names, separated by
commas, and an empty edge cell claims nothing. A `kind` is an edge kind or the frontmatter
field that declares the edge, as for `ubiq graph --kind`.

A field cell equals the field's value as YAML writes it. Code and emphasis marks around the
text are ignored, and a link counts as its label. A cell for a list holds the items in any
order, separated by commas. An empty cell claims that the field is absent or empty. A field
whose value is a mapping cannot be checked.

With `complete=true`, an edge cell must also name every record that an edge of its kind leads
to from the row's record. A column that no attribute maps is free text.

A table whose rows are all edges of one record, such as a routing table in the record's own
file, names that record once with `source` in place of `record`. `source=self` is the record
that the table's file defines, and `source=NAME` resolves a name as above. Each row then holds
no record cell: an `edges` cell claims edges from the source. `fields` is not allowed, since
every row would repeat the same record. A cell that holds links is read by its links alone, and
the prose between them is free text; a cell without links is read as names. A link to a file
that defines no record, such as a rule file or a section of an unrecorded page, claims nothing,
because the link check already covers it. Such a row can say nothing, so `complete=true` asks
the table as a whole, not each row, to name every record that an edge of that kind leads to from
the source. This repository's [AGENTS.md](../AGENTS.md) marks its routing table this way, with
`source=self` and `edges="Read first=routes"`.

W023 points to the row that the records do not support. It points to the opening marker
when the table cannot be read: an unknown or repeated attribute, both `record` and `source` or
neither, a `source` with `fields`, a `source` that names no record or that `self` cannot find
(its file defines none or several), a column that the table lacks or that is mapped twice, a
missing closing marker, or anything other than one table between the markers. It also points
there for an edge that a `source` table omits under `complete=true`. Ubiq never rewrites the
table. Markers inside fenced code blocks are examples, and unmarked tables keep their existing
behavior.

This table is checked in this document:

<!-- ubiq:check record=Feature fields="Diagnostics=codes" edges="Requires=requires" complete=true -->
| Feature | Diagnostics | Requires |
| --- | --- | --- |
| [graph-blocks](../src/ubiq/features/graph-blocks.md) | W009, W015, W016, W021 | [composition-edges](../src/ubiq/features/composition-edges.md) |
| [checked-tables](../src/ubiq/features/checked-tables.md) | W023 | [composition-edges](../src/ubiq/features/composition-edges.md) |
| [checked-outlines](../src/ubiq/features/checked-outlines.md) | W027 | [composition-edges](../src/ubiq/features/composition-edges.md), [checked-tables](../src/ubiq/features/checked-tables.md) |
| [checked-task-lists](../src/ubiq/features/checked-task-lists.md) | W026 | [composition-edges](../src/ubiq/features/composition-edges.md), [checked-tables](../src/ubiq/features/checked-tables.md) |
| [checked-lists](../src/ubiq/features/checked-lists.md) | W025 | [composition-edges](../src/ubiq/features/composition-edges.md), [checked-tables](../src/ubiq/features/checked-tables.md) |
<!-- /ubiq:check -->

### Table keys

Every table that ubiq generates or checks has a key: the column, or the columns, that name what
a row is about. No two rows share it, and `ubiq check` reports W028 at a row whose key an earlier
row already has ([decision 0029](decisions/0029-table-keys.md)).

The key is the first column. A checked table names other key columns with `key=`, such as
`key="Runtime,Version"` for a table with one row per version of each runtime, and W028 points to
its marker when it names a column that the table lacks. A generated block's key is fixed by the
code that writes it: the support matrix's is Runtime and Version, and every other block's is its
first column. A key cell is compared as written, after its surrounding spaces.

Only the first table between a block's markers is read. A block that holds a list, a table
outside any marker, and a marker inside fenced code are not checked: grouped rows, edge lists
and comparisons repeat their first column by design, and only a marker says which columns are
the key.

### Checked lists

Put a numbered list between `<!-- ubiq:check as=ordered -->` markers to check the order that it
claims for records:

~~~markdown
<!-- ubiq:check as=ordered edge=requires of=login complete=true -->
1. [sessions](features/sessions.md): the store comes first.
2. [login](features/login.md)
<!-- /ubiq:check -->
~~~

| Attribute | Value | A list holds |
| --- | --- | --- |
| `edge` | An edge kind or the field that declares it | The order: an item must not come before a record that a path of these edges leads to from it |
| `of` | A record name, or with `within` an entry name | The set that the list is complete for: this record and every record that `edge` paths reach from it |
| `complete` | `true` | See below |
| `within` | A frontmatter field of the file that holds the list | Entries of that mapping, such as a plan's `steps`, in place of records |

`edge` is required. Each item names one record, by its first link, or else its first code or bold
text, or else its whole first line, and ubiq resolves it as a table cell is resolved. The rest of
the item is prose. An item starts at the left margin. It may continue on indented or lazy lines, and a nested list
belongs to its item. A record named twice is reported at its second item.

An item must come after every record that a path of `edge` edges leads to from it, so the path may
pass through records that the list omits. Records that no path joins may stand in any order.
With `complete=true`, `of` is required, and the list must name `of` and every record that `edge`
paths reach from it. Records outside that set may appear.

With `within=steps`, the items name keys of the `steps` mapping in the frontmatter of the same
file, and each key's own list under `edge` says what it requires. Then `of` is optional, and a
`complete` list without it names every key. A key's requirement on another plan's step, such as
`other-plan/step`, names no entry of this mapping and is not an ordering.

W025 points to the item that the records do not support. It points to the opening marker when the
list cannot be read: an unknown or repeated attribute, a missing `edge`, `complete` without `of` or
`within`, an attribute that another structure takes, a `within` that the file's frontmatter does
not hold as a mapping, a missing closing marker, or anything other than one ordered list between the
markers. It also points there for a record that `complete=true` finds missing. Ubiq never rewrites
the list. Markers inside fenced code blocks are examples, and unmarked lists keep their existing
behavior.

This repository's [fewer-commands plan](plans/done/fewer-commands.md#steps) marks its list of steps this
way, with `within=steps`, so that a step listed before one it requires, or left out, fails
`ubiq check`.

### Checked task lists

Put a task list between `<!-- ubiq:check as=tasks -->` markers to check each box against a
record:

~~~markdown
<!-- ubiq:check as=tasks field=status done="shipped,accepted" -->
- [x] [sessions](features/sessions.md)
- [ ] [login](features/login.md)
<!-- /ubiq:check -->
~~~

| Attribute | Value | A box claims |
| --- | --- | --- |
| `field` | A frontmatter field | That the field of the item's record is done: it holds one of the `done` values, or, without `done`, it is set |
| `done` | Values separated by commas, or `proved` | The values of `field` that count as done; a field that holds a list is done when any item is one of them. `proved` alone, without `field`, claims that every test the item's `checks:` cites passed (see below) |
| `within` | A frontmatter field of the file that holds the list | Entries of that mapping, such as a plan's `steps`, in place of records |

`field` is required unless `done=proved`. Each item starts at the left margin with `-`, `*`, `+` or a number, then a box
`[ ]`, `[x]` or `[X]`, and names one record as an item of a [checked list](#checked-lists) does.
Indented lines belong to their item, nested boxes included. A boolean field is written as YAML
writes it, `true` or `false`. With `within=steps`, the field is read from the step's own entry, so
`field=pr` makes a step done when it has a pull request.

Values in frontmatter decide a box, except under `done=proved`. There a box claims that the item's
record, or its step with `within=steps`, is proved: it cites tests in `checks:` and every one of them
passed. Pass state is not in the frontmatter, so only `ubiq check --results FILE` decides these
boxes, with `FILE` from `pytest -p ubiq.pytest_plugin --ubiq-results FILE`. A test that the run did
not report, skipped or errored withholds a pass, and a record that cites no tests is never proved,
even when a review or tagged scenarios prove it elsewhere. Without `--results`, a `done=proved`
list is checked only for items that name no record or entry.

~~~markdown
<!-- ubiq:check as=tasks within=steps done=proved -->
- [x] `check-ordered-lists`
- [ ] `check-callouts`
<!-- /ubiq:check -->
~~~

W026 points to the box that the records do not support, and to the opening marker when the list
cannot be read: an unknown or repeated attribute, a missing `field`, a `field` or another `done`
value beside `done=proved`, an attribute that another
structure takes, a `within` that the file's frontmatter does not hold as a mapping, a missing
closing marker, or anything other than one list between the markers. An item without a box is
reported at the item. Ubiq never rewrites the list. Markers inside fenced code blocks are examples,
and unmarked task lists keep their existing behavior.

This repository's [no-code-spec-views plan](plans/no-code-spec-views.md#structure-types) marks the
list of its five structure steps this way, with `within=steps` and `field=pr`.

### Checked outlines

Put the rule that a kind of document has certain sections between `<!-- ubiq:check as=outline -->`
markers, in the document that states the rule:

~~~markdown
<!-- ubiq:check as=outline files="docs/goals/*-goal.md" sections="Objective,Acceptance evidence" -->
A goal has an Objective section, then an Acceptance evidence section.
<!-- /ubiq:check -->
~~~

| Attribute | Value | The marker requires |
| --- | --- | --- |
| `sections` | Heading texts separated by commas | That each document has a heading for each of them, in this order |
| `files` | A path pattern, relative to the repository root | The documents to check; without it, the marked document itself |
| `level` | A heading level from 1 to 6, `2` when absent | The level of the headings that count |

`sections` is required. A heading is an ATX heading (`## Text`) outside frontmatter and fenced code.
Its text is compared as rendered, without code marks and without a leading number such as `1.`, and
ignoring case. Headings of other levels and other headings of this level may stand anywhere. The text
between the markers is free prose, and the marker is placed where a person reads the rule.

W027 points to line 1 of a document that lacks a section, and to the heading of a section that comes
after one that `sections` lists later. Both messages name the marker's file and line. It points to the opening
marker when the marker cannot be read: an unknown or repeated attribute, a missing `sections`, a
`level` that is not 1 to 6, an attribute that another structure takes, a `files` pattern that matches no
document, or a missing closing marker. Ubiq never rewrites a heading. Markers inside fenced code
blocks are examples, and a document that no marker selects keeps its existing behavior.

The marker is the opt-in, as for the other structures; the sections that it names belong to the kind of
document and not to each file, so one marker in the document that states the rule covers every file of
the kind, and each document that it selects is checked without carrying a marker. This repository's
[goals README](goals/README.md#assessment-and-evidence) marks the rule for its goals.

### Related views

A relationship has one declaration, in the source record's frontmatter. Both ends read
it: `introduced_in: v0.14.0` on a feature is a forward lookup from the feature, and the
inverse lookup from the release `v0.14.0` lists the feature. The inverse is a view over
the resolved edge, not a second edge, so `ubiq graph`, `acyclic` and E014 still see one
edge, and a real loop (`a` requires `b` requires `a`) is still E014.

`ubiq graph <record> --edge <edge>` lists the records whose `<edge>` field names the
record (the inverse), with the file and line of each declaration; `--forward` lists the
records it names instead; `--json` prints `target`, `relationship` (the schema's
`inverse` phrase, or the edge name with `--forward`), and `related` (`record`, `file`,
`line`). A record appears once however many names, ids or aliases reach it; the first
declaration by file and line is kept. An unresolved target is E006 at the source file and
the field's line, as for any `x-ubiq-ref` value.

A document keeps a generated table between markers, each on its own line:

~~~markdown
<!-- ubiq:related target=v0.14.0 edge=introduced_in -->
| Record | Declared in |
| --- | --- |
| feature:login | features/login.md:4 |
<!-- /ubiq:related -->
~~~

The attributes are `target` and `edge` (required) and `forward=true`. `ubiq check`
regenerates each table in the live documents and reports W013 when its lines differ.
Ubiq never rewrites the table: paste the output of the `ubiq graph --edge` command the
warning names (without its heading line). Markers inside fenced code blocks are examples.

### Record maps

`maps:` in `ubiq.yaml` names presets. Each preset sets `select` (`plan-steps` or
`criterion-support`), `owner` (the namespace of the records that own its views),
`question` (formatted with `{owner}` and `{key}`), `edges` (the edge kinds it draws),
`required` (`true` or `false`, the default), and, for `criterion-support`, `features`
(the namespace of the supporting records).
`plan-steps` selects a plan's steps, the steps of other plans that they require
directly, and the pull requests each step records in `pr` (edges `requires` and
`implemented_by`). `criterion-support` selects one goal criterion, its tracking issues, the
features that support it, and the check each support cites. A malformed preset (an
unknown setting or selector, a missing `owner`, a `required` that is not `true` or
`false`, or an edge kind its selector does not draw) is E008, so `ubiq check` and `ubiq maps` both fail on it.

`ubiq maps` lists each view the presets select, with its owner, question, destination,
and state: `current`, `stale`, or `prospective` when the owner has no managed block.
A preset that sets `required: true` turns `prospective` into `missing`: `ubiq maps`
exits 1 and `ubiq check` reports W016, so each view it selects needs a block.
Following [decision 0020](decisions/0020-record-map-coverage.md), a single link or a
flat list stays a link or a table. A criterion needs a supporting feature that cites a
check. A plan needs a step that branches (it waits on two steps, or two steps wait on
it) or a chain of three steps (a step that waits on a step with its own prerequisite).
The edges a preset draws do not change this. Any other view is empty: it is reported
and never generated. A managed block sits in the owner's own file:

~~~markdown
<!-- ubiq:map preset=criterion-evidence key=AC6 -->
<!-- /ubiq:map -->
~~~

`key` names the criterion and is required for `criterion-support`. `ubiq maps --write`
rewrites only the blocks that differ ([writing commands](#writing-commands)): a fenced `mermaid` flowchart with `accTitle` and
`accDescr`, then a list of ordinary Markdown links to the same targets as the
diagram's `click` lines. In a plan map's `accDescr`, the lines `No prerequisites`, `Nothing waits on`, and `Implemented by pull requests` write a list of more than 20 steps as its count, such as `No prerequisites: 112 steps.`, so a large plan's map passes the Markdown line limit. Each block it rewrites gets `base=<digest>` in its opening
marker: the digest of the arrows the block now shows, each as its edge kind and the keys
at its two ends ([decision 0021](decisions/0021-view-baseline.md)). A block without `base`
is left as it is while its lines are current. `ubiq check` reports W016 for a block that
differs, whose `base` differs from its records' arrows or is not 12 hexadecimal digits,
or that names no view. The `ubiq-maps` pre-commit hook runs `ubiq maps --write`, so a commit rewrites a
stale map and stops until the rewrite is staged. Without `--write`, `ubiq maps` exits 1
on a stale map, which is the check for CI. `ubiq maps --release <tag>` prints each plan step that sets `pr` and whether
the tag contains the pull request's merge commit (`included`, `not included`, or
`unknown` when the clone is shallow or no local commit is the pull request's merge).
Only subject lines of commits reachable from the tag count as included: a body line
that ends `(#<pr>)` does not. A tag that does not exist is an error (exit 1).
Release inclusion is not proof: it never changes a criterion or step.

#### Editing a record map

A record map is a view of its records, and an edit to it can carry back. `ubiq sync`
reads the arrows of each managed block as written, each as its edge kind and the keys at
its two ends, and compares them with the arrows its records generate and with the
block's `base` ([decision 0021](decisions/0021-view-baseline.md)):

- When the block shows what its records generate, or only the records changed since
  `base`, or the block has no `base`, the run regenerates the block, as `ubiq maps` does.
- When only the block changed since `base`, each added or removed unlabeled arrow of a
  `plan-steps` map becomes an added or removed value of the step's `requires`: the arrow
  `a --> b` says step `b` requires `a`. The run rewrites only that value, keeping the rest
  of the frontmatter as written, and regenerates every map from the result.
- When both changed and disagree, the run names the block and its record and writes
  nothing.

The layout of a block does not carry back: a reworded label, a moved line, or a comment
is regenerated. An arrow from a node that names no step of the owner, an arrow to a
step that no record has, and a changed arrow that no list field holds (`implemented by`,
`criterion`, `tracked by`, `supported by`, `cites`) are reported, not invented. A reported
problem, like a conflict, exits 2 and writes nothing, so a run never regenerates a block
over an edit it could not carry back. `ubiq sync` follows the
[writing commands](#writing-commands) rule: its dry run prints the diff of the
frontmatter and of every map it would rewrite.

`overlap --json` returns `unit`, `min_similarity`, `count`, and `clusters`. Live
documents with an owner split into paragraphs, or lines with `--unit line`,
skipping frontmatter, fences, and headings. Overlays and the records that
`sync.records` selects are not compared: overlays are linker metadata, and
tracked records repeat their templates. Blocks with fewer than 10 words (7 for
lines) are skipped. Two blocks from different owners join when their 4-word
shingle Jaccard similarity reaches `--min-similarity` (default 0.5) or one
contains 80% of the other's shingles. Clusters with the same set of owners merge.
Links to shared parts are blanked before comparison: an include is the call,
not repeated prose, so callers of one part do not cluster with each other.
Each cluster has `records`, `restates_include` (one owner includes another
owner's part), `restates_composite`, and `blocks` with `record`, `file`, `line`,
and `text`. `restates_composite` lists the composites in the cluster: owners with
invoke edges whose compared blocks are all in the cluster. Each suggested caller
must directly match every compared block of the composite. Each entry has `composite`, `records` (the other owners whose
invoke edges contain all of the composite's and that do not invoke it yet, so
they could invoke it instead), and `blocked`. `blocked` is true when the
composite sets its `edges.invoke.blocked_by` field, so an invoke edge to it
would report W003 and the fix is the author's call. The list is empty when no
composite applies. The command exits 0 unless configuration or assembly fails,
and never writes files.

## Configured fenced blocks

Use `fences:` to opt a language into field-name and vocabulary checks. The
language key matches the first token after the opening fence, case-sensitively.
Include the spec files in your `docs` globs if they are outside the existing
document scan. Fences inside HTML comments are ignored.

```yaml
docs: ["README.md", "specs/**/*.feature.md"]
fences:
  gherkin:
    value_refs: ["the record's (\\w+)", '<(\w+)>']
    terms: true
```

Each `value_refs` entry is a regular expression with exactly one capturing
group. A nonempty capture names a case-sensitive, top-level frontmatter field
of the file containing the block, including its effective overlay fields. A
missing field reports E013 on the line of the captured name at the
`references.value.severity` setting. The check only requires the field key.
With `terms: true`, known glossary names and aliases inside the block count
as uses for W001 and are indexed as mentions. Fence mentions do not produce
W002. Both options are disabled by default. Cucumber still runs Gherkin
scenarios.

## Repeated steps

A `Background` holds the context steps that run before every scenario of a feature or rule.
`ubiq check` reports W032 when every scenario of a scope starts with the same context steps,
so they can move there ([decision 0041](decisions/0041-repeated-steps.md)):

```text
docs/specs/example.md:24: W032 all 6 scenarios of "README membership" start with the same 1 step; move it to a Background
```

The check reads the `.feature` files and the `gherkin` fences of the Markdown files that `docs:`
selects. The fences of one Markdown file form one feature, in order, and each step keeps its line
in the file. A file that does not parse reports nothing, and neither does an install without the
`gherkin` extra. `sync:` does not need to be set. The decision record gives the rules: which
steps count as context steps and as the same step, what a scope is, and where a repetition is
reported.

## Invariants

Fenced code blocks are excluded from prose scanning, so documentation of syntax
and shell `[[` tests cannot trip the linker. By default, wiki-links, id patterns, and mentions
skip inline code as well. Markdown vocabulary links also skip code and images.
Fences may have up to three leading spaces and at least three backticks or tildes.
The closing marker must use the same character and be at least as long. An unclosed
fence hides the remaining document. Inline code spans use matching backtick runs.
By default, configured [delimiters](../glossary/delimiter.md) *do* match inside backticks —
that is how slash-commands are written. They skip Markdown link and image
destinations, bare URLs, and raw HTML tags, which hold paths such as `(/setup.md)` and
`href="/install"`, not commands. Id patterns skip the same addresses, so
a ticket URL is not an id reference. Frontmatter is never scanned as prose,
so field names are not mentions. Record, overlay, reference-field, and catalog
YAML keeps scalars as text: `No`, `007`, and `1.10` stay strings rather than
becoming a boolean or numbers. Null still reads as absent. Plain-prose mentions of a defined [term](../glossary/term.md) are
indexed for search and orphan detection but can never fail the build — the
error surface is exactly what the author explicitly marked (wiki-links, Markdown
vocabulary links, delimiters, id patterns, `ref_fields`, catalogs, configured fence field
patterns, and configured schemas).
A mention matches a name as written: a name with no spaces (`grill-me`) needs a
hyphen or underscore between its words, so the phrase "grill me" is prose; a
spaced name (`issue tracker`) matches with any of space, hyphen, or underscore.
A name with a `/` is a path: it keeps its underscores and hyphens, so
`scripts/run_tests.sh` matches only as written.
A name that starts or ends in punctuation, such as `C++` or `.NET`, matches where no
letter, digit, or underscore touches it, so `ASP.NET` is not a mention of `.NET`.
Wiki-links that look like
file paths (`[[GLOSSARY.md]]`, `[[dir/file]]`, `[[./x]]`) are not term
references unless that name is a defined [term](../glossary/term.md). If the target exists in-repo
as markdown, it is pulled into the scan (the `docs:` globs are roots; links are
followed to a fixpoint). Missing wiki-link file targets are not errors because
workspace templates name files outside this repo. Relative markdown links (`[x](./a.md)`)
are followed the same way. Links into configured glossary globs are checked even when
the target no longer exists. Every path setting uses one pattern language: a
pattern starts at the repository root unless it is absolute; `*`, `?`, and `[...]`
match within one path segment, dotfiles and dot-directories included; and `**`
matches zero or more directories. Ignore patterns follow the same rules, so
`**/node_modules/**` ignores every copy and `node_modules/**` only the one at the
root. A configured `ignore` list replaces the defaults (`**/.git/**`, `**/node_modules/**`,
and `**/.venv/**`). A repository that sets its own list must repeat each default it still needs. Unknown settings are E008 at any level, with a
suggestion for a likely typo. A link
to a registered record can follow a symlink outside the repo. Ordinary link
traversal stays inside the repo. URL-encoded paths, fragments, angle-bracket
destinations, and link titles are supported. Full `[label][id]`, collapsed `[id][]`,
and shortcut `[id]` links use document-local definitions of the form
`[id]: destination "optional title"`. Definitions must fit on one line, with at
most three leading spaces. Labels ignore case and collapse whitespace; the first
definition wins. A usage without a definition remains plain prose. Definition
lines are metadata: they produce no references, and unused definitions do not
cause traversal. Checked references report the usage line, not the definition
line. Nested link labels and multiline definitions are outside the supported
Markdown subset. Historical docs are the exception: they are
scanned, but unresolved explicit/Markdown/id/field refs do not fail.

Markdown link destinations decode complete HTML character references once,
after source delimiters are removed and before backslash escapes and URL parsing.
Decoded brackets, whitespace, and controls remain percent-encoded URL data until
the path or fragment is read. Unknown names and references without
a terminating semicolon stay literal. This also applies to destinations from
reference definitions. Path-shaped wiki-links retain their literal entity text.
The [navigation regression tests](../tests/test_markdown_navigation.py) compare
a bounded synthetic sample with captured GitHub Markdown API output. That sample
does not establish full renderer compatibility. Fragments are validated by
W004 in installed layouts and by E013 in links to files with frontmatter.

Checks, orphan detection, and `ubiq terms --refs` use the same resolution rules. A
qualified reference credits only the selected namespace. Markdown vocabulary
links count once, without also indexing their label or destination as mentions.
Plain mentions with multiple possible definitions remain searchable in each
namespace. Context output qualifies names when the glossary contains a collision.


## Command output

Text diagnostics from `check` fold repeats. When three or more diagnostics
share a file, a code, and a severity, `check` prints one header: the first
diagnostic as it would print, with its message replaced by `×N` and the words
that every message shares, and `…` where the words differ. One indented `- `
item for each diagnostic follows, with the differing words. The header shows
the line when all items share it; otherwise each item starts with its line.
When the messages and lines are all the same, the header prints alone. When
some messages differ and one is only the shared words, the group does not fold.
A folded group prints where its first diagnostic would, and every other
diagnostic prints in place. `check --no-group` prints one line for each
diagnostic. `--json` never groups.

`refs TERM --json` returns `query`, `definitions`, `references`, and `count`.
Definitions include the canonical term, namespace, qualified name, optional ID,
aliases, and file. References include kind, policy (the kind's row in the
reference-kind table), file, line, raw text, target, optional Markdown
destination, and historical status. Repeatable `--kind` selects the union of the
named kinds; it accepts reported kinds and policy names, so `explicit` selects
both `wiki` and `delimiter`. An unknown query exits 1 with empty arrays
and an `error` message. Without flags, text output retains its existing format.
Catalog locations retain their existing one-based inventory index; they are not
source-file line numbers.

`explain --json` returns `files`, `unmatched`, and assembly `diagnostics`.
Each file has its path, inclusion status, existence, scanned-document status,
historical classification, and discovery reasons. Reasons identify the matching
pattern or source link/overlay; ignored candidates name the ignore rule.
Unmatched patterns have no file matches, including before ignore filtering.
Discovery records all encountered reasons, including links back to already
visited files, without rescanning cycles. It does not enumerate unrelated files.
Reference errors belong to `check`; `explain` fails on configuration or assembly
errors.

`terms --candidates --json` returns `min_files`, `count`, and `candidates`. A candidate
is a name that the docs mark as vocabulary, that resolves to no term or alias,
and that is used in at least `min_files` scanned non-historical docs.
`candidate_shapes` selects the markup; the default is `[code]`:

- `code`: an inline code span, outside fences and frontmatter, whose whole
  content is a hyphenated lowercase identifier (`[a-z][a-z0-9]*(-[a-z0-9]+)+`).
- `bold`: a one-line `**…**` or `__…__` span in prose (outside fences,
  frontmatter, reference definitions, and inline code) whose content, minus a
  trailing `:` or `.`, is one to four words of letters and digits joined by
  spaces or hyphens. `__` with a word character on its outer side is literal.

Names that normalize alike are one candidate, named by the first spelling found
(by path, then shape). Each has `name`, `files`, `occurrences`, and `locations`
(each file and line once). Candidates sort by file count, descending, then
normalized name. `candidate_except` lists names the owner rejected; a candidate
that normalizes like one of them is not reported. An unknown shape or an empty
list is E008. The command exits 0 unless configuration or assembly fails, and
never writes files.

`terms --candidates --scope` reviews each candidate's scope. With `--json` it returns the
same `min_files` and `count`, and each candidate has `name`, `files`, `occurrences`, and
`locations`, where each location also names its `owner`: the record that owns that file, or
`null`. A candidate has `meaning`, which is `similar` with the defined terms whose names it
resembles (each with its `origin`, `local` or `imported`, and its first paragraph), or
`unavailable` with a `reason`. It has `overlap`, which is `found` with the `ubiq overlap`
clusters that hold a paragraph in a file that uses the name and mention it, or `unavailable`
with a `reason`. Evidence that the repository cannot give is marked, never left out. The
report reads the same docs as `terms --candidates`, never writes, and gives the same output
for the same files with no model or network. It is advice: `check` fails only on the
references, ownership, and views that the repository declares.

All JSON commands use root-relative paths inside the repository and
absolute paths outside it. Configuration failures use the check diagnostic
JSON envelope and exit 1.

## Vale export

`terms --format vale-vocab` prints a Vale vocabulary `accept.txt`: one line for each spelling of
each term and alias, as the record writes it, with the characters of a regular expression escaped,
in sorted order and with no repeats. `terms --format vale-swap` prints a Vale `substitution` style
with `level: error` and `ignorecase: true`, whose `swap` maps each `use_instead` word, escaped, to
the spelling of the term that replaces it. A word that two records list keeps the record that sorts
first by qualified name. The style is valid when no record lists a word, and its `swap` is then
empty. Both print to standard output, and `--ns` narrows the records exported. `--format vale-vocab`
and `--format vale-swap` need the glossary list, as `--format context` does.

A glossary record takes an optional `use_instead`, a unique list of nonblank words or phrases
that prose replaces with the term. An overlay adds words to the record's list, as it does for
`aliases`. A `use_instead` word is a spelling that Vale rejects, and an alias is a spelling that
resolves to the record, so `ubiq check` reports W030 for a word that is a term or alias of any
record, in any namespace, and for a word that two records list (decision 0032).

## Writing commands

A command that changes files or an external service follows one rule. It changes
nothing by default: a run without `--write` (files) or `--apply` (a service) is a dry run,
and neither flag is ever the default.

- **Dry run.** A dry run of a file write prints one unified diff to stdout, from each file
  as it is (`--- a/<path>`) to the file `--write` would leave (`+++ b/<path>`), with paths
  relative to the repository root, so `git apply -p1` reproduces the write. It exits 1 when
  the diff is not empty and 0 when it is. A command that also lists what it found prints
  the list first: `ubiq maps` lists each view, then the diff.
- **Write.** `--write` rewrites only the files that differ and prints `updated: <path>`
  for each one. It exits 0, and a second run changes nothing and prints nothing.
- **One direction.** A run carries each fact one way: from frontmatter to its generated
  views, or, where a command adopts an edit, from one view to frontmatter. It never does
  both for the same fact.
- **Inside the repository.** A destination that resolves outside the repository, through
  a symlink or `..`, is an error (exit 2), and nothing is written or diffed. A record map
  is generated only for an owner whose file is inside the repository.

The commands that follow the rule:

| Command | It writes | Without a destination |
| --- | --- | --- |
| `ubiq maps` | the managed `<!-- ubiq:map -->` blocks, the block in `support.table`, the generated lists in the decisions, plans and goals READMEs, and the `<!-- ubiq:reference -->` blocks | lists each view, and prints the support table |
| `ubiq sync` | frontmatter that adopts an edited view, and the views it regenerates | |
| `ubiq adoption` | the block in `adoption.readme` | prints the scorecard |
| `ubiq sync github` | GitHub issues, with `--apply` | |

`ubiq adoption --json`, `--since`, and `--results` print a report and no diff; with
`--write` they write the block as well. `ubiq sync github` changes a service, not files:
its dry run (`--dry-run`, the default) prints the plan as JSON, and `--check` exits 1 when
GitHub differs from the records ([GitHub sync](github-sync.md)).

`ubiq init` and `ubiq new` are the exception: they create files, take no `--write`, and
refuse to overwrite a file that exists.

### Editing a field link

A field link such as `[15](#pct)` is a view of its field, and `ubiq sync` carries an
edited label back ([decision 0021](decisions/0021-view-baseline.md)). A field link has no
marker, so its baseline is the text its label and field shared in the files committed at
`HEAD`. A link whose files are untracked or outside git, or whose label and field
disagree at `HEAD`, has no baseline. For each field that live documents link to, the run
compares each label (V), the field now (F), and the baseline (B), as plain text the way
E013 compares them:

- When only a label changed, the field takes it, and every other label of the field is
  rewritten to match. The new value is written plain or quoted, whichever the schemas
  bound to the record accept at that field. Without a schema it keeps the YAML type the
  value had. A list field takes the label's comma-separated items.
- When only the field changed, or a label has no baseline, each label that differs is
  rewritten. An enclosing emphasis or code span stays. The run escapes a bracket, a
  backslash, and a leading emphasis or code mark that would read as a wrapper, so the
  new label reads as the value. A code span holds no escape: a value with a bracket, a
  backslash, or a backtick loses the span.
- When a label and its field both changed and disagree, or two labels of one field
  changed to different text, the run names them and writes nothing (exit 2).

A restatement that W008 would report is a view with no link yet. `ubiq sync` rewrites each
one into a field link to the record's own field, so `Save 10% on orders` with `pct: 10`
becomes `Save [10](#pct)% on orders`. It rewrites every occurrence the W008 matcher finds
in the record's prose, not only the first, because W008 would report the next once the
first is linked. The label is the field's value, written as a rewritten label is (escaped
to read back as the value), so a restatement in other letter case takes the field's case.
Code, links, comments, and the rest that W008 does not read as prose are left alone.
When two fields of one record have the same value, the prose does not say which one it
shows: the run names the record and both fields and writes nothing (exit 2), and the
value is linked by hand. Without `restated_values` the run does nothing here.

A field link can also declare its field. When a link names a top-level field that the record's
frontmatter lacks, and a schema bound to the record defines that field (a property of the
selected schema or of an `allOf` member of it), `ubiq sync` appends the field as the last
top-level field, from the label, typed through the schema as an adopted label is: `[10](#pct)`
with an integer `pct` writes `pct: 10`. A link from another document declares it the same way.
Two links to the field with different labels, or a label that fits no form the schema accepts,
are reported (exit 2) and nothing is written. A fragment that no bound schema defines, a
nested path, and a record with no frontmatter are not declared: `ubiq sync` writes nothing for
them and `ubiq check` still reports E013, so a mistyped fragment fails. Once the field exists,
the three-way rule above decides.

Only a top-level field of the linked record carries back. The run rewrites that field's
line and keeps the rest of the frontmatter, though a comment on the rewritten line is
dropped. A field it cannot rewrite in place is reported, and the run writes nothing.
A link to a nested field (a dotted path) follows the same rules for a changed field: its
labels are rewritten. An edited label of a nested field is reported and nothing is
carried back; change the field in the record.

## Change review

`ubiq impact --since <rev>` and `ubiq compare --since <rev>` review a change
against a baseline. Neither changes the working tree, the index, or refs, and
neither replaces `ubiq check`: CI keeps
running the full checker on the head.

**Baseline.** The baseline is the committed tree at `git merge-base <rev> HEAD`,
the base a pull request diff uses, checked out with the same filters as a
working tree. Export attributes such as `export-ignore` do not apply. The head is the working tree, including
uncommitted and untracked files. Ubiq builds each side with that side's own
`ubiq.yaml`. Files git ignores exist only at the head and are never changes.
Paths outside the repository are read in their current state for both sides:
`edges.external` repositories, and the targets of committed symlinks that leave it.
A `<rev>` that names no commit, a root outside a git work tree, or a side whose
configuration cannot load is an invalid review: the command prints an
`error` and exits 2. It never reports an empty change or zero findings instead.

**Changed files.** Git's name-status diff from the baseline to the working
tree, with rename detection, plus untracked files. Each has `status` (`added`,
`modified`, `deleted`, or `renamed`), `file`, and, for a rename, `from`. A file
moved into the root from outside it is `added`; one moved out is `deleted`.

**Changed records.** A record changes when a changed file is its record file,
its overlay, or a file it owns by directory (see Composition edges). Records
are identified by qualified name. A changed record has `record`, `change`, and
`files`, the changed files it owns:

- `added`: only the head defines it.
- `deleted`: only the baseline defines it.
- `edited`: both sides define it.
- `renamed`: the baseline record is gone, and the head record that replaces it
  is defined in the same file, or in the file git reports as its rename. It
  carries `from`, the baseline qualified name, and is not also added or deleted.
- `unknown`: a changed file defines the record on one side and reports E005
  on the other, so ubiq cannot tell what that side defines. It is never
  reported as added or deleted.

**Affected records.** An affected record is not changed itself but depends on
a changed record through invoke or include edges, at any depth (`--depth`
limits hops). Route and reference edges declare no dependency, so they never
make a record affected. Callers of an added or edited record come from the head
graph; callers of a deleted record come from the baseline graph, since no head
edge can reach it. A renamed record is walked in both: head callers of its new
name, and baseline callers of its old name, which a rename can break. An
`unknown` record is walked in both graphs under its name. Each affected record has `record` and `via`, the
shortest edge path from it to a changed record. Each edge has `kind`, `source`,
`target`, `file`, `line`, and `side` (`head` or `baseline`). Among equally
short paths, the head graph wins, then the path whose records nearest the
change sort first by qualified name.

**Completeness.** `complete` is false when dependency data is missing on either
side: an `edges.external` repository is unreadable, or a document or record
reports E005, so its edges are unknown. `incomplete` lists each reason with
`side`, `file`, and `reason`. Missing data is reported, never read as "no
callers".

`impact --json` returns `baseline` (`rev` and `commit`), `complete`,
`incomplete`, `changed_files`, `changed`, and `affected`. Changed files sort by
`file`; changed and affected records sort by qualified name. The readable output
lists the changed records, then each affected record with its path. It exits 0
unless the review is invalid.

**Feature impact.** `impact --features` reports the [feature interactions](#feature-interactions)
a change reaches instead of its records. A changed line maps to the symbol whose
definition, or whose entry in a symbol sidecar, holds it: added and edited lines in
the head registry, removed and edited lines in the baseline one, so a removed symbol
still names its feature. A removal with no head lines touches the head lines on both
sides of it. A changed feature record involves its own feature. These features are
`direct`, each with its `causes` (`kind` `symbol` or `record`, `item`, `file`, and
`side`; a symbol changed on both sides is named once, from the head). Every feature
that requires an involved feature, or interacts with one, is `indirect`, with
`path`, the shortest list of hops from a direct feature (`kind` `requires` or
`interacts`, `from`, `to`, and an interaction's `reason`). Among equally short paths,
the one whose features sort first by qualified name wins. `--depth` limits hops. Each
involved feature lists `tests`, its own `checks` and its symbols' `scenarios`, and
`scenarios`, the cases tagged with its name in the `.feature` file beside its record
when it sets `scenario: true` (`file`, `line`, `name`).

Two involved features that declare each other in `conflicts_with` are a conflict:
the feature records' `conflicts_with` declares a semantic clash that no shared symbol,
key or code shows, and `ubiq check` requires it on both features (E009, as a
`symmetric` [x-ubiq-ref](../glossary/x-ubiq-ref.md) field). Each conflict has `features`, the pair sorted by
qualified name, and the `file` and `line` of the first one's field.

**Feature breakage.** `impact --features` also maps breakage to features, whether or
not the change involves them. A symbol record's sidecar entry declares its contract:
`params`, `result`, and `errors` ([symbol records](decisions/0003-symbol-records.md)).
Each symbol that the baseline registers is compared with the head. These changes are
`breaking`: `removed-symbol`, `removed-parameter`, `added-required-parameter`,
`parameter-now-required`, `changed-parameter` (a parameter's type or kind),
`changed-result`, and `added-error`. A changed type or result is always reported, because
the sidecar names a type but cannot say whether it narrowed. A default or a note does not
change a contract. Each has `feature`, the symbol's owner, `symbol`, `change`, `detail`
(the parameter or error), and `dependents`: the features that require the owner, or
require another dependent, each with its `path`, nearest first. An interaction has no
direction, so a feature that only interacts with the owner is not its dependent, and no
walk for dependents follows an `interacts` edge.
They are read from the head's records.

With `--results FILE`, outcomes from `pytest -p ubiq.pytest_plugin --ubiq-results FILE`,
`failing` lists each scenario tag and each cited test that failed. A scenario tag is the
feature's name in the `.feature` file beside a record that sets `scenario: true`; the
cited tests are the feature's `checks` and its symbols' `scenarios`. Each has `feature`,
`kind` (`scenario` or `test`), `item`, `file`, and `dependents`. Without `--results`,
`failing` is empty. A results file that cannot be read fails the command (exit 2).

`impact --features --json` returns `baseline`, `features`, direct features first,
then indirect ones by path length, then by qualified name, `conflicts`, sorted, and
`breaking` and `failing`, sorted by feature, then symbol or kind, then item.
The readable output lists each conflict, each breaking change and each failure with its
dependents, then each feature with its causes or path,
then every test and scenario to run. `--markdown` prints the same as a pull-request
summary: the conflicts, a table of features, then the tests and scenarios, then the
breaking changes and failures. CI appends it to the step summary of every pull request and
never fails the job on it.

**Pull request collisions.** `ubiq impact --collisions` reports open pull requests that change
the same thing. It reads the open pull requests' head and base commits from GitHub (`--repo`,
`GITHUB_TOKEN`), and `--fetch` first fetches from `origin` the commits the checkout lacks. Each
pull request has a footprint against the merge base of its head and its base: the features it
involves directly (as `impact --features` with `--depth 0`), the symbols whose definition or
sidecar entry it changes, and the diagnostic codes it adds, either to a feature record's `codes`
or as a `Code('X000', ...)` entry in the diff. Two pull requests collide on each item their
footprints share, reported with the `kind` (`code`, `feature`, or `symbol`), the `item`, and both
numbers. A pull request whose head contains the other's is stacked on it and does not collide with
it. `--jobs N` compares the pull requests of N merge bases at once, and gives the same report. `--json` returns `compared`, `collisions` (each with `pulls`, `kind`, and `item`, sorted by
the pair, then kind, then item), and `skipped`, the pull requests it could not compare, with
the reason; `--markdown` prints the same as a step summary. It exits 0 without GitHub access,
and whatever it finds: CI and the scheduled drift job append it to the step summary and never
fail on it.

**Finding comparison.** `compare` runs the checker on both sides. A finding's
identity is its `code`, its `file`, and its `message`, not its line, so moved
text stays the same finding. A baseline file that git reports as renamed takes
its head path, a file outside the root is named by its resolved absolute path,
and absolute baseline paths in messages are rewritten to the head
root. Identical findings are counted: two at the baseline and three at the head
are two unchanged and one new. Occurrences pair in line order, so the extra ones are the latest lines. Each finding is `new` (head only), `resolved`
(baseline only), or `unchanged`. If either side fails before checking (an
invalid baseline, or configuration that cannot load), `status` is
`unavailable` with a `reason`, the command exits 2, and no finding lists are
printed. A failed check is never zero findings.

`compare --json` returns `baseline`, `status` (`ok` or `unavailable`), `counts`
(`new`, `resolved`, `unchanged`), and `new`, `resolved`, and `unchanged`, each a
list of findings with `code`, `severity`, `file`, `line` (the head line, or the
baseline line for a resolved finding), and `message`. Lists sort by file, line, code,
then message. `compare --markdown`
prints a PR-ready summary: one line of counts, then new and resolved findings.
Unchanged findings appear only as a count. `compare` exits 1 when a new finding
is an error, 2 when unavailable, and 0 otherwise.

## Explicit type schemas

The opt-in `schemas` list binds local Draft 2020-12 schemas to document or frontmatter globs.
Invalid schemas and bindings report E008. Instance failures report E009.
The optional `x-ubiq` extension checks graph integrity and registered source coverage with E010.
These explicit contracts add validation without changing lexical vocabulary parsing or reference policies.
See [native schema validation](schema-validation.md) for the contract and limits.

### Tracking fields and `x-ubiq-ref`

A [tracking field](../glossary/tracking-field.md) says what a record of work is, what it waits on, and what holds
it. The fields are one shared fragment, `.ubiq/schemas/tracking.yaml`; the goal
and feature schemas point each property at it with `$ref: tracking.yaml#/properties/...`.

| Field | Value |
| --- | --- |
| `issue` | the number of the GitHub issue that mirrors the record |
| `priority` | `P1`, `P2`, or `P3`; mirrored as the label `<sync.label_prefix>Pn` |
| `requires` | names of records that must finish first |
| `part_of` | the name of the record this one belongs to |
| `pr` | numbers of the pull requests that implement the record |

A goal also takes a required `summary`, one phrase for what it owns, which the goals README lists
([decision records](#decision-records) describe the list), and an optional top-level `priority`, and a plan step an optional
`priority`. An item without its own value inherits its container's (the goal's or the
plan's); an explicit item value wins.

On a goal, they are optional properties of a criterion (`criteria.AC1.issue`), next to the
existing `issues:` list, which keeps working; a criterion's `issue` is tracked like each
number in `issues`. A goal also takes `issue` at its top level: the issue of the goal
itself, which its criteria's issues become sub-issues of. On a feature they are optional properties of the record, and the
feature's own `requires` stays required.

A feature also has a `status`, `planned` or `shipped` (the default), which `ubiq adoption --plan` and
`ubiq sync github` read; see [planned features](features.md#planned-features).

A schema declares a relationship once, by annotating the property that holds the
names:

```yaml
requires:
  $ref: tracking.yaml#/properties/requires
  x-ubiq-ref: {ns: feature, edge: requires, acyclic: true}
```

| Member | Meaning |
| --- | --- |
| `ns` | required; the namespace of the records the values name |
| `edge` | required; the [edge name](../glossary/x-ubiq-ref.md): lowercase words joined by `-` or `_`, and not `invoke`, `include`, `route`, or `reference` |
| `acyclic` | optional boolean; the edge must have no cycle |
| `single` | optional boolean; at most one value |
| `symmetric` | optional boolean, on a top-level field; the record each value names must name the source back in the same field |
| `within` | optional; the name of a top-level property whose keys are the valid values, so the values resolve inside the file, not through the glossary (see [plan records](#plan-records)) |
| `inverse` | optional; the phrase the target uses for the relationship (`required by`, `introduces`), shown by `ubiq graph --edge`; without it the phrase is `inverse of <edge>` |
| `provided_by` | optional; the edge name of the field that provides each value, which makes the values preconditions ([preconditions](#preconditions)) |

`x-ubiq-ref` sits on a property whose value is a string or a list of strings, anywhere
a schema reaches (nested properties, `patternProperties`, `items`, `allOf`, `$ref`
within the document or to another schema file of the repository, which is inlined first). `ubiq check` reads each file a frontmatter or document binding selects, and
each value must name a record in `ns` by name or id: otherwise E006, at the line of the
field (in a JSON or YAML document, the line of the value). A bad annotation (an unknown member, a missing `ns`, a reserved `edge`) is E008. Each
value makes an edge from the record that owns the file to its target, and the edge's kind
is `edge`, so `ubiq graph --kind requires` selects it.

`ref_fields` and `edges.*.fields` keep working unchanged. A top-level field that is in
`ref_fields` is resolved once, as before (an `invoke` edge, any namespace); annotating
it only adds the rules. `acyclic` is enforced (E014, below).

`symmetric` is enforced. When record `a` names `b` in a symmetric field and `b`
does not name `a` there, `a`'s field is E009, at the field's line:
`conflicts_with: a names b, but b does not name a; declare conflicts_with on both records`.
A value that names no record is E006 instead, and a record that names itself needs no
answer.

`single` is enforced. A property that names more than one record is E009, at the
field's line: `criteria.AC1.part_of: ["a", "b"]` fails, and each property is counted on
its own, so two criteria may each name one parent. On a goal, a criterion's `part_of`
names a goal (`ns: goal`), and a goal's own `issue` is the GitHub issue that its
criteria's issues become sub-issues of (see [GitHub sync](github-sync.md#sub-issues)).

`requires` is a list of record names. An entry `"pr: <n>"` (quote it, or YAML reads a
mapping) names a pull request, not a record, so it is exempt from E006. `ubiq sync
github` mirrors `requires` as blocked-by links and the `pr:` entries as a generated line
(see [GitHub sync](github-sync.md)). A record's `pr` lists its pull requests: the sync
reports a pull request that is not based on the head ref of a required record's open pull
request, and derives the `status: in review` label (see [GitHub sync](github-sync.md)).

### Field names

A reader learns a field name once, so `ubiq check` compares the property names of the schemas
that `ubiq.yaml` binds with `format: frontmatter`, and of the schema files they reference with `$ref`
(a schema bound to a data file of another tool is not compared), at every depth
(`properties`, `patternProperties`, `items`, `additionalProperties`, `$defs`, `oneOf`, `anyOf`,
`allOf`). A property's shape is its schema with each `$ref` resolved and without annotation keywords
(`description`, `title`, `default`, `examples`, `$comment`, and every keyword that starts with
`x-ubiq`). A property that is only a `$ref` to another property is the same property, not a second one.

The plural rule: when one property name is another with `s` or `es` added, the plural must be an
array whose `items` have a shape that the singular has somewhere. Otherwise `ubiq check` reports W035
in the schema file, at the plural property, and names both properties and both files.

The one-or-many rule: a property whose `oneOf` or `anyOf` has exactly two branches, where one branch
is an array whose `items` have the shape of the other branch, takes one value or a list of them, so
each reader handles two forms. `ubiq check` reports W035 at that property.

The one-shape rule: a property name has one shape in all the compared schemas. The first property of
a name (by binding order, then by file, then by position in the file) is the one the others are
compared with, and `ubiq check` reports W035 at each later property of that name with another shape.
The message names the property, the other place, and both files. A property under `if`, `then`,
`else`, or `not` narrows a property that the schema declares elsewhere, so it is not compared.
A keyword beside a `$ref` is laid over the shape of the target, so one that only annotates a
property of the target changes no shape, and a property with no keyword but annotations is not compared.
A property with a reason is left out of the comparison, so the others are compared among themselves.

A property says why its name stands with `x-ubiq-name: "<why>"`, a non-empty string. No rule
reports that property. A value that is not a non-empty string is E008, at the annotation, and so is
`x-ubiq-name` on a schema that is not a property.

```yaml
scenarios:
  $ref: primitives.yaml#/$defs/uniqueTextList
  x-ubiq-name: Names the scenarios that prove a symbol; `scenario` on a criterion is the constant `true`.
```

#### Preconditions

An edge whose annotation sets `provided_by` names preconditions: states that must hold
before its source runs. The edge that `provided_by` names says which record makes each
one true. This repository's overlay schema declares both on a skill's overlay, `needs`
and `provides`, with targets in the `precondition` namespace.

Each precondition has exactly one provider. A precondition that no record provides is
E024 at each record that needs it, and one that two records provide is E024 at each
provider. A precondition that no record needs is W031 at its provider.

For each invoke or include edge from a caller to a record that needs a precondition, the
caller must provide it, need it itself (its own callers then answer for it), or reach its
provider through its other invoke and include edges. Otherwise the edge is E024:
`skill:push slices uses skill:push branch, which needs precondition:committed branch, and
no record on that route provides it (skill:commit slices does)`. Route and reference
edges neither carry nor satisfy a precondition. Edges are a set, so a caller that runs
the provider after the record that needs it passes. The check proves that the route
includes the provider, not that the provider ran.

### Plan records

A *plan record* sequences coordination work: `docs/plans/*.md`, bound to
`.ubiq/schemas/plan.yaml`, glossary namespace `plan` (`term_field: name`). Its
frontmatter is the source for the order, branches, and pull requests of each step.
This repository's plans are the files in `docs/plans`.

| Field | Value |
| --- | --- |
| `name` | the plan's name (lowercase words joined by `-`) |
| `status` | `proposed`, `active`, `done`, or `abandoned` (the shared lifecycle in `tracking.yaml`, which goals use too) |
| `issue` | optional; the issue the plan coordinates; each step's issue is a sub-issue of it. An active plan without one gets an issue that the sync opens ([plan behavior](github-sync.md#plan-behavior)) |
| `priority` | optional `P1`, `P2`, or `P3`; the default for steps without their own |
| `trunk` | optional; the branch the work lands on, `main` when absent |
| `steps` | a mapping from step name to `requires` (required), `issue`, `priority`, `branch`, `base`, `pr`, `status`, `review`, `scenario`, `advances`, `decides`, `moved_from` |

A step's `advances` is an optional list of `{goal, criterion}` entries naming the goal criteria
the step moves forward. The schema annotates `goal` with `{"ns": "goal", "edge": "advances"}`, so
a missing goal is E006 at the field's line, and a goal that lacks the criterion is E006 at the
entry's line. When a proved step advances a criterion that is neither met nor deferred, the sync
reports `needs-attention` (never drift); see [plan behavior](github-sync.md#plan-behavior).

A step's `decides` names the decision that the step tracks. The schema annotates it with
`{"ns": "decision", "edge": "decides", "single": true}`, so an unknown decision is E006. The
generated decision list reads it to find the steps that build a decision; see
[decision records](#decision-records).

A step's `moved_from` names the step it was before it moved from another plan or was
renamed: `{plan, step, reason, description}`, declared once, on the step that moved. `reason`
is `split` (the old plan was split and the step continues here), `merged` (the old plan was
folded into this one), `rescoped` (the step belongs to this plan's scope), or `renamed` (the
same step under a new name, in its own plan), and `description` says why in prose. The step
must list its `issue`, which it adopts. The schema annotates `plan` with
`{"ns": "plan", "edge": "moved_from", "inverse": "moved steps to"}`, so an unknown plan is
E006, and `ubiq graph plan:<old> --edge moved_from` lists the steps that left it. The old
plan's end is checked too (E009): the old plan no longer has the step, `renamed` names its
own plan and the other reasons another plan, a plan that was `merged` into another is `done`
or `abandoned`, and no two steps move from the same step. The sync rewrites the old step
marker on the adopted issue; see [orphans](github-sync.md#goal-behavior).

A step's `requires` lists other step names of the same plan, or `<plan>/<step>` for a
step of another plan, so a step shared by two plans is defined once. A step's `pr` is one
pull request number or a list. The schema annotates `requires` with
`x-ubiq-ref` and the `within` member:
`{"ns": "plan-step", "edge": "requires", "acyclic": true, "within": "steps"}`. Steps are
keys of a mapping, not records, so `within` makes each value resolve against the keys
of the file's top-level `steps` mapping instead of the glossary; a qualified name
resolves against the `steps` of the other file, bound to the same schema, whose `name`
is `<plan>`. A name that is no step is E006 at the line of the field. These links make no composition edge. `acyclic` is enforced per plan file: a loop
between steps is E014 (`requires cycle: a (line 9) -> b (line 12) -> a`) at the first
step. Qualified names to another plan's steps make no edge for this check, so steps of
different plans never join a loop.

`ubiq sync github` mirrors steps with `sync.records` entries of kind `plan`; see
[plan behavior](github-sync.md#plan-behavior).

## Python symbol records

`symbols.coverage` selects repository-relative Python module globs. Each covered
module has a Markdown sidecar with the same stem. Bind the sidecar frontmatter
to the [symbol schema](../.ubiq/schemas/symbol.yaml) to check its shape and resolve
each `feature` in the feature namespace. See the records for
[`sync.py`](../src/ubiq/tracking/sync.md), [`github.py`](../src/ubiq/tracking/github.md),
[`ready.py`](../src/ubiq/tracking/ready.md), [`plan.py`](../src/ubiq/plan.md), and
[`readmes.py`](../src/ubiq/readmes.md).

The `symbols` map uses the declaration name as its key, including `Class.method`
for methods. Each entry carries an ID of the form `symbol:package.module.name`,
one owning `feature`, a vocabulary `term`, a `form`, and a list of `scenarios`.
`params`, `result`, and `errors` are Draft 2020-12 JSON Schemas. Their references
must resolve within the same contract. `params` is an
object schema with `properties` in signature order and `required` for parameters
without defaults. Parameter schemas use `x-python-kind`, `x-python-default`,
and `x-python-type` to capture Python calling conventions, default expressions,
and type annotations. `result` uses `x-python-type` for a return annotation.

`ubiq check` compares each record with its Python declaration without loading the
module. It reports missing records for public functions, classes, and methods,
records whose definitions are gone, and signature differences with both source
locations. A record for a module-level constant may declare `value`, and `ubiq check`
compares it with the literal assigned in the module (E010, naming both places). The
literal is an int, float, string, bool, `None`, or a tuple or list of those, and the
record's YAML value must have the same JSON type and value: `3` matches `X = 3` but not
`X = 3.0`, `X = True`, or `X = "3"`, and a list matches a tuple or list item by item.
`value` on a function, a class, a computed expression, a name assigned more than once,
or an assignment without a value is E010, because it cannot be declared there. The check
never writes Python. A field link such as `[3](module.md#symbols.NAME.value)` shows the
value, and a stale label is E013; a list shows as its items joined by ", ", and other
values as the text the frontmatter gives. It also checks named imports and attribute references through static
imports from other Python files, including methods accessed through a class
name or import alias. A canonical ID registers a declaration even when its
signature has drifted. A record can make a module assignment or a private
declaration available to other files. The checker follows straight-line
bindings. Branch-dependent rebinding, dynamic lookups, instance dispatch, and
inherited constructor parameters are outside this static check.

`ubiq check` reports W020 for a public symbol with a record that nothing outside its
module references. A Python file references it through the imports and attribute
references above, a name it gets from `from module import *`, or, for a method, any
attribute access with the method's name, because a call through an instance cannot be
resolved statically. A record references it by its ID, such as `symbol:demo.api.command`,
in any checked document. The defining module and its own sidecar do not count. A record
can set `unreferenced` to the reason a symbol needs no reference, which exempts it.

### Feature interactions

Feature interactions are derived from records, never declared
([decision 0004](decisions/0004-feature-interactions.md)). The feature records are the
records in the `feature` namespace, the one a symbol record's `feature` names. Two
features interact when:

- a covered symbol that one feature owns reads a symbol that the other owns, through
  an import at the top of its module;
- they list the same `config` key, or one lists a key nested under the other's
  (`sync` and `sync.records` share `sync`);
- they list the same diagnostic code in `codes`.

`ubiq graph --kind interacts` derives the edges on request; other selections leave
them out. An interaction has no direction: each edge runs from the alphabetically
first feature and names what is shared, as `shares config sync` in text and `reason`
in JSON. The file and line are the use of the symbol, or the first feature's `codes`
or `config` field. A walk from a feature shows every interaction it has, turned to
start or end at that feature, and does not follow them further. A feature that owns no
symbol another feature reads, and shares no code or key, has no interactions.
`--format mermaid` draws an interaction as a line without an arrowhead, so a
`<!-- ubiq:graph kind=interacts -->` block can keep the map current (W009).

### Decision records

A *decision record* holds one decision: `docs/decisions/[0-9]*.md`, bound to
`.ubiq/schemas/decision.yaml`, glossary namespace `decision` (`term_field: name`). The
frontmatter holds the facts and the body the rationale. The fields are listed in
[docs/decisions/README.md](decisions/README.md).

| Field | Value |
| --- | --- |
| `name` | the decision's name (lowercase words joined by `-`) |
| `question` | the number of the issue the decision answers (required, at least 1) |
| `status` | `proposed`, `accepted`, `superseded`, or `rejected` |
| `decided`, `by` | the date (`YYYY-MM-DD`) and who decided |
| `options`, `outcome` | the options considered; what was decided |
| `closes` | optional boolean, default `true`; `false` keeps the question issue open (a tracking issue) while its comment is still posted |
| `built` | optional, and only `true`; it marks a built decision that no plan step builds, and the generated list shows `yes` for it. A decision that plan steps build does not set it, and the list derives its `Built` cell from those steps |
| `accept_on_merge` | optional boolean, default `false`; `true` says that merging the pull request that proposes the decision accepts it. ubiq only validates it; a repository's own workflow records the acceptance |
| `supersedes` | optional name of the decision this one replaces; `x-ubiq-ref` (`ns: decision`, edge `supersedes`), so an unknown name is E006 |
| `rejects` | optional name of the `rejected` decision this one turns down; `x-ubiq-ref` (`ns: decision`, edge `rejects`, `inverse: rejected by`), so an unknown name is E006 |

Beyond the schema, `ubiq check` reports E009 when a decision with `status: superseded` is
named by no other decision, when `supersedes` names a decision that is not `superseded`, or
when two decisions supersede the same one. It reports E009, at the line of the field, when
`rejects` names a decision whose status is not `rejected`, and when a `rejected` decision is
named by no `accepted` or `superseded` decision, or by more than one. A decision that
rejects another keeps rejecting it after a later decision supersedes it. It also reports
E009 when the generated list
between `<!-- ubiq-decisions:start -->` and `<!-- ubiq-decisions:end -->` in
`docs/decisions/README.md` differs from the records, on every branch; `ubiq maps --write` rewrites it,
and `ubiq maps` prints the diff it would make ([writing commands](#writing-commands)). `question` is a number, so offline `ubiq check` verifies
that it is present and valid; that the issue exists is checked by `ubiq sync github`
(a `warn` action, which is drift).

The generated list has a row for each `accepted`, `superseded`, or `rejected` decision, and
none for a `proposed` one, so a pull request that proposes a decision does not change it. It links
each decision to its file with a relative Markdown link, so that GitHub opens it.

The `Built` cell of an accepted decision is derived from the plan records. A step tracks the
decision that its `decides` names. A step builds that decision when its `requires` names the
tracking step, directly or through other building steps; a step that tracks another decision
builds none, and the steps behind it build that other decision. A tracking step that cites
`checks` or sets `scenario` builds the decision it tracks. A building step is built when it is
`status: done`, or when it names a `pr` and sets no `remaining`. The cell shows `yes` when
every building step is built, `no` when none is, and `K of N` otherwise. The list is generated
without test results, so the cell does not say that a step's cited tests pass. A decision that
no step builds shows `yes` when it sets `built: true`, and `no` when it does not. The cell is
`-` for a `superseded` or `rejected` decision. `ubiq check` reports E009, at the line of the
field, when a decision that plan steps build sets `built`: the steps decide its cell.

A plans README may hold a list too, a table of the plan records between
`<!-- ubiq-plans:start -->` and `<!-- ubiq-plans:end -->`, each plan a relative link.
`ubiq check` reports E009 when that list differs from the records, and a README without the
markers opts out; `ubiq maps --write` rewrites it and `ubiq maps` prints the diff it would
make ([writing commands](#writing-commands)).

A goals README may hold the same kind of list, a table of the goal records between
`<!-- ubiq-goals:start -->` and `<!-- ubiq-goals:end -->`. Each row links the goal by the title
of its first heading, without the `Goal:` prefix, and gives its `status` and its `summary`, in path
order. `ubiq check` reports E009 when the list differs from the records, and a README without the
markers opts out; `ubiq maps --write` rewrites it.

`ubiq sync github` mirrors decisions with `sync.records` entries of kind `decision`; see
[decision behavior](github-sync.md#decision-behavior).

## Coverage

`ubiq coverage` reports how much explicitly selected repository content has
typed metadata. It measures declared coverage and integrity, not semantic
correctness. `ubiq check` remains the validation gate.

```yaml
coverage:
  files: ["src/**/*.py", "services/*.yaml"]   # required, nonempty
  exclude:
    - glob: "src/vendor/**"
      reason: "Vendored upstream copy"         # required
  min_typed_percent: 100                       # optional, 0 through 100
  no_regression: true                          # optional, default false
```

Patterns are repository-relative. A missing `reason`, a repeated exclusion
glob, or any other malformed field is E008. Without a `coverage` section the
command reports `unavailable` with setup guidance and exits 2; every other
command behaves as before.

**Scope.** Selected files are the unique existing files that `files` matches,
minus `ignore` and files git ignores. Excluded files are selected files that
an `exclude` glob matches; each keeps every matching glob and reason. Eligible
files are selected files that are not excluded. They are the denominator. A
file is identified by its resolved repository-relative path, so overlapping
globs and in-repository links count it once. A link that resolves outside the
repository is listed under `scope.outside` and never counted. A pattern or
exclusion that matches nothing is W006. `suggestions` lists discovered assets
(`ubiq discover`) outside the selection and its exclusion globs; they never
join the denominator.

**Typed files.** An eligible file is typed when a `schemas` binding selects it
directly, or when a record in an `x-ubiq` collection names it as `source`. Each
typed file lists its supporting locations in `via`: the binding, or the data
file, JSON pointer, and record id. A glossary record is not typed by being
registered. `conformance` is `invalid` when any supporting file fails its
schema or the `x-ubiq` graph shape, so a typed but invalid file never reads as
healthy. E008, E009, and E010 diagnostics for the bindings appear under
`diagnostics`.

**Evidence and relationships.** Each typed file also has `evidence`,
`relationships`, and `findings`, taken from the categorized E010 results of
`x-ubiq` integrity checking, never from message text. A file typed by a record
gets the findings that name that record; a bound `x-ubiq` data file gets all of
its own. `evidence` is the worst of `invalid` (an unreadable or non-relative
snapshot path), `missing` (no snapshot of the primary source, or a missing
snapshot file), and `stale` (a changed digest of the paragraph that holds the
anchor, or a missing anchor), else `ok`.
`relationships` is `unresolved` when a declared endpoint or reference field
names no record, `invalid` when types are incompatible or the matching
relationship is not declared, else `ok`. Both are `not_assessed` when nothing
requires them: a binding without `x-ubiq`, or data that does not conform.
`assessments` counts typed files by each status. Each finding has `file` (the
data file), `category`, `kind`, `message`, and `records`.

**Completeness.** A measurement is incomplete when typing cannot be known: a
bound schema cannot load, an `x-ubiq` data file cannot load, or a collection or
record source cannot be read. `incomplete` lists each `file` and `reason`, the
status is `incomplete`, and the command exits 2. Missing data never counts as
untyped or as passing.

`coverage --json` returns `version` (1), `status` (`ok`, `incomplete`, or
`unavailable` with a `reason`), `complete`, `incomplete`, `scope` (`files`,
`exclude` with per-glob file counts, `outside`), `counts` (`selected`,
`excluded`, `eligible`, `typed`, `untyped`, `nonconforming`), `assessments`,
`ratio` (`typed`
and `eligible`), `typed_percent`, `files`, `suggestions`, and `diagnostics`.
`typed_percent` is null when no file is eligible, and is truncated, not
rounded, to two decimals. Each file has `file` and `classification` (`typed`,
`untyped`, or `excluded`); excluded files carry `exclusions`, and the others
`via` and `conformance`; typed files add `evidence`, `relationships`, and
`findings`. Files, locations, and diagnostics sort
deterministically.

**Baselines.** `coverage --since REV` also measures the merge base of `REV`
and `HEAD`, chosen and checked out as for `impact` and `compare`. Each side
uses its own configuration: the baseline's `coverage` section supplies its
historical scope. File identities follow git renames, so a renamed file is
neither added nor removed. `baseline` has `rev`, `commit`, and `status`; with
a configured baseline it adds `counts`, `ratio`, `typed_percent`, and
`incomplete`. A baseline without a `coverage` section has status
`unconfigured` and no delta. An unknown rev, a baseline whose configuration
cannot load, or one that cannot be measured is `unavailable` (exit 2); an
incomplete baseline makes the report `incomplete` (exit 2).

`delta` reports `eligible` and `typed` (`baseline`, `head`, `change`),
`typed_percent` on both sides, `added` and `removed` eligible files (each with
its head or baseline `classification`), `newly_typed`, `newly_untyped`,
`newly_excluded`, `no_longer_excluded`, `exclusions` (`added`, `removed`, and
`changed` reasons by glob), and `findings`: counts plus `new` and `resolved`
diagnostics, compared with the finding identity of `compare`. The readable and
Markdown outputs state the denominator change before percentages. When the
denominator shrinks they say so: removed or excluded files are not newly
documented knowledge. `--markdown` prints a PR-ready summary.

**Policies.** The head's configuration sets the policies, also when comparing:
the baseline supplies its historical scope, never its historical enforcement.
Ratios compare unrounded (`typed / eligible`), never the displayed percentage.

- `min_typed_percent`: passes when the current ratio reaches the floor.
- `no_regression`: passes when the current ratio is at least the baseline
  ratio. It needs `--since`; without it the policy is `unavailable` and the
  message says to run `ubiq coverage --since REV`. When the baseline has no
  `coverage` section, the policy is `skipped` with that reason: the change sets
  the first baseline.

A zero denominator on the side a policy reads fails it, since no percentage
can pass on it. An incomplete measurement makes every policy `unavailable`.
`policies` lists each enabled policy with `policy`, `result` (`pass`, `fail`,
`skipped`, or `unavailable`), and `reason`; the floor adds `threshold`.

Exit codes: 0 when the report is available and every enabled policy passes or
is skipped; 1 when an enabled policy fails; 2 when the configuration, the
baseline, or a required measurement is unavailable, or a policy is
`unavailable`. Diagnostics never change the exit code: `ubiq check` remains the
validation gate.

## Support matrix

A repository can make what it supports a set of records, so restrictions are data
instead of prose. `ubiq.yaml` binds them:

```yaml
support:
  records: ".ubiq/support/*.md"      # required: one frontmatter record per runtime version
  pyproject: pyproject.toml          # default
  workflow: .github/workflows/ci.yml # default
  job: test                          # the job whose matrix lists Python versions
  matrix: python-version             # the matrix key
  table: docs/guide.md               # optional: holds the generated table block
  features: ["src/ubiq/features/*.md"]  # optional: feature records to check
```

A record has `name` (`<runtime>-<version>`), `runtime` (`python`), `version`
(quoted, `"3.10"`), `status` (`supported`, `deprecated`, or `unsupported`), `eol`
(`YYYY-MM-DD`), and `reason`. Bind `.ubiq/schemas/support.yaml` to validate them.
`ubiq check` then reports `E017` when:

- `requires-python` has no `>=` bound equal to the lowest supported or deprecated
  version, or excludes one of them;
- an unsupported version sits between supported ones;
- a supported or deprecated version is missing from the CI matrix (including
  `include` entries), a matrix version has no record or is unsupported, or any job
  pins a `python-version` that is unsupported or has no record;
- the marked block between `<!-- ubiq:support-table -->` and
  `<!-- /ubiq:support-table -->` in `support.table` differs from the records;
- a feature record's `runtime.python` is not a specifier of `>=`, `>`, `<=`, `<`,
  `==`, `!=` clauses, or its `extra` is not in `[project.optional-dependencies]`.

`W010` reports a `supported` record whose `eol` has passed. `ubiq maps` prints the
diff that `ubiq maps --write` would make to the block, or the table when `support.table`
is not set ([writing commands](#writing-commands)). `ubiq.support.require`
raises `RuntimeUnmet` (an `ImportError`) with an actionable message when a feature's
declared `python` or `extra` is not met, and `unmet` returns the message instead.

## Adoption scorecard

`ubiq adoption` derives a shipped-feature view from repository observations. Configuration, measured scope and scenario proof are separate signals; missing observations are unknown, not evidence that a feature is unused. `--json` emits the data; `--results FILE` reads scenario results and reports them stale when their source fingerprint differs. `--since REV` compares the merge-base source to the working tree and lists only features whose status, scope word, configuration, or enabled warnings changed; a change in counts alone is not listed. Configure `adoption.readme` with a file that holds an existing marker pair and run `ubiq adoption --write` to refresh the stable view; without `--write` it prints the diff ([writing commands](#writing-commands)). Prefer a dedicated page that the README links to, so the hand-edited README does not change when the view does. The view opens with a count of features by status. Each row shows a scope as `all <total> <unit>`, `<measured>/<total> <unit>`, or `none of <total> <unit>`; a feature with no scope shows its observation count and unit, or `present` / `not present`; enabled warning totals follow.
`ubiq check` (E018) compares the view with every digit run masked, so a changed count alone does not make it stale; a changed status or scope word does. Counts in the committed view are therefore as of the last `--write`. The view prints no pinned revisions, and its feature links point at `main`. `--json` keeps the exact counts and warnings. `adoption.goal` optionally binds scenario criteria and reasoned exemptions; `adoption.finished` optionally gates states.
