"""The diagnostic codes, defined once.

Each entry is one diagnostic: its code, its name, and what it reports. `ubiq check --help` lists
them, and the `<!-- ubiq:reference view=diagnostics -->` table in docs/spec.md is generated from
them (`ubiq maps --write`). A test fails when a source file emits a code that is not here, when
an entry is never emitted, or when a feature record lists a code that is not here.

The severity is the default one: a code that starts with `E` is an error, and one that starts
with `W` is a warning. `references:` and `edges:` settings can move a code off it per repository.
"""
from __future__ import annotations

import textwrap
from typing import NamedTuple


class Code(NamedTuple):
    code: str
    name: str
    meaning: str

    @property
    def severity(self) -> str:
        """The default severity, as reports name it."""
        return "error" if self.code.startswith("E") else "warning"


CODES: tuple[Code, ...] = (
    Code('E001', 'duplicate-definition',
         'same name claimed by >1 record in one namespace'),
    Code('E002', 'unresolved-reference',
         'a `[[term]]` with no defining record'),
    Code('E003', 'ambiguous-reference',
         'an unqualified `[[term]]` defined in more than one namespace'),
    Code('E004', 'unresolved-id',
         'id-pattern match with no record carrying that id'),
    Code('E005', 'invalid-record',
         'a record file exists but its frontmatter cannot be parsed'),
    Code('E006', 'unresolved-field-ref',
         'a frontmatter ref_fields value or catalog entry with no defining record (external_id_patterns whitelists ids defined outside records)'),
    Code('E007', 'catalog-cover-gap',
         "a record matching a catalog's `cover` globs is not listed"),
    Code('E008', 'invalid-configuration',
         'invalid settings or conflicting glossary selection rules'),
    Code('E009', 'schema-conformance',
         'selected frontmatter or structured data violates its JSON Schema, or a target is missing'),
    Code('E010', 'graph-integrity',
         'declared record coverage, relationships, source evidence, or Python symbol bindings are invalid'),
    Code('E011', 'include-cycle',
         'a shared part includes itself through other parts'),
    Code('E012', 'part-input',
         'an include names no value, or an undeclared one, for a part input'),
    Code('E013', 'field-value',
         'a link to #field whose field is absent, null, not text, or not its label (in any file with frontmatter, a fragment that names no heading or anchor names a field)'),
    Code('E014', 'edge-cycle',
         'records loop through an `acyclic` x-ubiq-ref edge, or goal criteria through `assessed_in`'),
    Code('E015', 'readme-membership',
         'invalid README target or membership declaration/link mismatch'),
    Code('E016', 'criterion-scenario',
         'a `scenario: true` criterion, feature or plan step has no tagged scenario, or a tag names no such record'),
    Code('E017', 'support-drift',
         'a view disagrees with the support records'),
    Code('E018', 'adoption-scorecard',
         'a configured scorecard is stale or its policy fails'),
    Code('E019', 'plan-unproved-step',
         'a `done` plan has a step with no executable proof (`checks:`, `scenario: true`) and not `status: done` with a `review`'),
    Code('E020', 'missing-check',
         'a criterion, feature or plan step cites a test in `checks:` that names no test function in the repository, or a formal check that names no definition in its file, cites the same check twice, names one test file in more than one entry, writes a test as a node id string instead of in a group, or has a malformed group of tests'),
    Code('E021', 'field-reader',
         'a field of a schema that declares readers names none, or names a reader that is neither `people` nor a symbol record'),
    Code('E022', 'trial-record',
         'a trial or persona record names a fixture, answer key, or file that is missing, a trial needs more passing runs than it makes, or a criterion names a trial that proves another criterion'),
    Code('E023', 'trial-result',
         "a goal criterion's trial has no result file, a result cannot be read or has a run with no transcript, a result's commit is not in the history of the checked commit, or a fresh result records a verdict that grading its output again does not give, or does not record each task as many times as the trial runs it"),
    Code('E024', 'unprovided-precondition',
         'a precondition (a target of an `x-ubiq-ref` edge with `provided_by`) that no record or several records provide, or an invoke or include edge to a record that needs it from a caller that does not provide it, need it, or reach its provider'),
    Code('E025', 'identifier-mismatch',
         "a public symbol of a covered module whose name is not the identifier its record's `term` gives (the term with each space an underscore, a member after its parent's identifier and a dot), or whose term has a character other than a letter, a digit, or a space, or starts with a digit"),
    Code('W001', 'orphan-term',
         'defined but never referenced or mentioned outside its own record'),
    Code('W002', 'unlinked-mention',
         'a section mentions a term but never links it (once per term per section; `unlinked_mentions: warn` enables it)'),
    Code('W003', 'blocked-invoke',
         'an invoke edge the model cannot follow'),
    Code('W004', 'install-layout',
         'a link that resolves in only one of source tree and install'),
    Code('W005', 'drift',
         'a reference without an edge, or an edge the text never names'),
    Code('W006', 'coverage-scope',
         'a coverage pattern or exclusion matches nothing'),
    Code('W007', 'broken-link',
         'a relative link to a missing file that is not a record'),
    Code('W008', 'restated-value',
         "a record's prose repeats a `restated_values` field's value"),
    Code('W009', 'graph-block',
         'a `<!-- ubiq:graph -->` block that differs from `ubiq graph` output, or cannot be read'),
    Code('W010', 'support-end-of-life',
         'a support record is `supported` after its end-of-life date'),
    Code('W011', 'unproved-record',
         'a feature set to `shipped` or a plan step set to `done` with no proof: no `checks:`, no `scenario: true`, and no `review`'),
    Code('W012', 'unrouted-criterion',
         'a goal criterion with an issue and no scenario, assessment, or gap that routes it to proof'),
    Code('W013', 'related-view',
         'a `<!-- ubiq:related -->` table that differs from `ubiq graph --edge` output, or cannot be read'),
    Code('W014', 'judged-record',
         'a criterion, feature or plan step proved by a review alone whose review does not say why no test can prove it'),
    Code('W015', 'authored-diagram',
         'an opted-in Mermaid diagram makes an unsupported assertion or fails to match its records'),
    Code('W016', 'record-map',
         'a `<!-- ubiq:map -->` block that differs from `ubiq maps` output, selects nothing, names no view, or is missing'),
    Code('W017', 'unrouted-step',
         'a plan step with an issue (its own, or one the sync opens) and no `checks:`, `scenario: true`, or `status: done`, so its issue cannot close'),
    Code('W018', 'constant-field',
         'a frontmatter schema field with one value in every record that sets it, when `constant_fields.min_records` or more records set it (3 by default), or a stale `x-ubiq-constant` reason on a field with two or more values'),
    Code('W019', 'unrecorded-pr',
         'a plan step that landed (its proof passed, or its issue is closed) and names no `pr`; only `ubiq check --results FILE` or `--github`'),
    Code('W020', 'unreferenced-symbol',
         'a public symbol of a covered module that no other module, test, or record references, is no entry point, and whose record gives no `unreferenced` reason'),
    Code('W021', 'reference-block',
         'a `<!-- ubiq:reference -->` list of subcommands or feature records that differs from the parser or the records, or a `<!-- ubiq:schema-table -->` field table that differs from its schema'),
    Code('W022', 'proposed-decision',
         'a `proposed` decision that a document other than a decision, plan, or goal record links as the rule'),
    Code('W023', 'checked-table',
         'a `<!-- ubiq:check -->` table with a row that the records do not support, or that cannot be read'),
    Code('W024', 'proposed-goal',
         'a `proposed` goal that a step of an `active` plan advances'),
    Code('W025', 'checked-list',
         'a `<!-- ubiq:check as=ordered -->` list with an item that the records do not support, or that cannot be read'),
    Code('W026', 'checked-task-list',
         'a `<!-- ubiq:check as=tasks -->` list with a box that disagrees with its record, or that cannot be read'),
    Code('W027', 'checked-outline',
         'a document that lacks or misorders a section that a `<!-- ubiq:check as=outline -->` marker requires, or a marker that cannot be read'),
    Code('W028', 'duplicate-key',
         'a row of a generated or `<!-- ubiq:check -->` table whose key (the first column, or the columns `key=` names) an earlier row already has, or a `key=` column the table lacks'),
    Code('W029', 'stale-trial-result',
         'a trial result that recorded a digest for an input of the trial that has changed since'),
    Code('W030', 'use-instead-conflict',
         'a glossary `use_instead` word that is also a term or alias of a record, or that two records list'),
    Code('W031', 'unneeded-precondition',
         'a record provides a precondition that no record needs'),
    Code('W032', 'repeated-steps',
         'every scenario of a feature or rule starts with the same context steps, which belong in a `Background`'),
    Code('W033', 'unapproved-identifier-word',
         'one summary: the words of public identifiers that no glossary term contains, with their count'),
    Code('W034', 'alias-identifier',
         "a symbol record whose `term` is an alias of a glossary term, reported with the canonical term"),
)

def help_lines() -> list[str]:
    """The lines `ubiq check --help` prints under its options: each code, its name, and its meaning."""
    lines = []
    for severity in ("error", "warning"):
        lines.append(f"{'Errors (fail the build)' if severity == 'error' else 'Warnings (reported, exit 0)'}:")
        for c in CODES:
            if c.severity == severity:
                lines.extend(textwrap.wrap(f"{c.code} {c.name}: {c.meaning}", width=78, initial_indent="  ",
                                           subsequent_indent="      ", break_on_hyphens=False))
    return lines


def table_rows() -> list[str]:
    """The Markdown table of every code, for the generated block in docs/spec.md."""
    rows = ["| Code | Name | Severity | Meaning |", "| --- | --- | --- | --- |"]
    rows.extend(f"| `{c.code}` | {c.name} | {c.severity} | {c.meaning} |" for c in CODES)
    return rows
