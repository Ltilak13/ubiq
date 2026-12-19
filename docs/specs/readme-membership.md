# README membership

This spec is the first slice of the [no-code authoring](../goals/no-code-spec-goal.md)
proof for the command line. It owns the behavior of `ubiq check` for README membership,
and its scenarios run in CI through the binding in
[test_spec_scenarios.py](../../tests/scenarios/test_spec_scenarios.py). The
[composition rules](../spec.md#readme-composition) say what a declaration and a managed
section are. This page says what `ubiq check` reports about them, and where.

Each scenario builds a small repository in a temporary directory, runs `ubiq check`, and
asserts the exit status and the diagnostics. Lower-level Python tests keep the parser and
engine edge cases, such as overlay sources and configured field names.

## A complete section passes

A record that declares a README is listed there by a field link in a managed section.
When every declaration has its link, and every link has its declaration, the check passes.

```gherkin
Feature: README membership

  Scenario: A listed record passes
    Given the file "ubiq.yaml":
      """
      docs: ["README.md"]
      glossary: ["glossary/*.md"]
      """
    And the file "glossary/feature.md":
      """
      ---
      term: feature
      readme: root
      summary: A feature.
      ---
      """
    And the file "README.md":
      """
      <!-- ubiq:readme:start -->
      - [A feature.](glossary/feature.md#summary)
      <!-- ubiq:readme:end -->
      """
    When I run "ubiq check"
    Then it exits with status 0
    And it reports nothing
```

## A declared record needs a link

A record that declares a README and has no field link in its managed section is reported
at the declaration, because that is the line to change. The link may sit inside a
`<details>` block, and a collapsed section is checked as an open one is.

```gherkin
  Scenario: A declared record with no link is reported at its declaration
    Given the file "ubiq.yaml":
      """
      docs: ["README.md"]
      glossary: ["glossary/*.md"]
      """
    And the file "glossary/feature.md":
      """
      ---
      term: feature
      readme: root
      summary: A feature.
      ---
      """
    And the file "README.md":
      """
      <details>
      <summary>Features</summary>

      <!-- ubiq:readme:start -->
      <!-- ubiq:readme:end -->

      </details>
      """
    When I run "ubiq check"
    Then it exits with status 1
    And it reports E015 at "glossary/feature.md" line 3 saying "README.md has no field link"
```

## A README needs a managed section

A README with no managed section cannot hold a link, so the report names the missing
section instead of a missing link. The author then knows to add the markers first.

```gherkin
  Scenario: A README with no managed section is reported as missing the section
    Given the file "ubiq.yaml":
      """
      docs: ["README.md"]
      glossary: ["glossary/*.md"]
      """
    And the file "glossary/feature.md":
      """
      ---
      term: feature
      readme: root
      summary: A feature.
      ---
      """
    And the file "README.md":
      """
      # Features
      """
    When I run "ubiq check"
    Then it exits with status 1
    And it reports E015 at "glossary/feature.md" line 3 saying "README.md has no managed section"
```

## A link needs a declaration

A field link in a managed section to a record that does not declare that README is
reported at the link.

```gherkin
  Scenario: A link to a record that does not declare the README is reported at the link
    Given the file "ubiq.yaml":
      """
      docs: ["README.md"]
      glossary: ["glossary/*.md"]
      """
    And the file "glossary/feature.md":
      """
      ---
      term: feature
      summary: A feature.
      ---
      """
    And the file "README.md":
      """
      <!-- ubiq:readme:start -->
      - [A feature.](glossary/feature.md#summary)
      <!-- ubiq:readme:end -->
      """
    When I run "ubiq check"
    Then it exits with status 1
    And it reports E015 at "README.md" line 2 saying "does not declare this README"
```

## Only a managed section counts

A link outside the markers, or one that sits in a code example, is not a membership. The
declaration is still reported until the managed section links the record.

```gherkin
  Scenario: A link outside the managed section does not count
    Given the file "ubiq.yaml":
      """
      docs: ["README.md"]
      glossary: ["glossary/*.md"]
      """
    And the file "glossary/feature.md":
      """
      ---
      term: feature
      readme: root
      summary: A feature.
      ---
      """
    And the file "README.md":
      """
      [A feature.](glossary/feature.md#summary)

      <!-- ubiq:readme:start -->
      <!-- ubiq:readme:end -->
      """
    When I run "ubiq check"
    Then it exits with status 1
    And it reports E015 at "glossary/feature.md" line 3 saying "has no field link"
```

## A declaration names a README

A declaration that names a file that is not there is reported at the declaration.

```gherkin
  Scenario: A declaration that names no README is reported
    Given the file "ubiq.yaml":
      """
      docs: ["README.md"]
      glossary: ["glossary/*.md"]
      """
    And the file "glossary/feature.md":
      """
      ---
      term: feature
      readme: missing.md
      ---
      """
    And the file "README.md":
      """
      # Features
      """
    When I run "ubiq check"
    Then it exits with status 1
    And it reports E015 at "glossary/feature.md" line 3 saying "does not resolve to a repository README"
```

## A configured field name changes the rule

`ubiq.yaml` can set `readme_field` to name the frontmatter key that declares membership.
Changing it moves the rule from one key to another with no change to the engine: records
that use the new key declare membership.

```gherkin
  Scenario: A configured field name declares membership
    Given the file "ubiq.yaml":
      """
      docs: ["README.md"]
      glossary: ["glossary/*.md"]
      readme_field: lists
      """
    And the file "glossary/feature.md":
      """
      ---
      term: feature
      lists: root
      summary: A feature.
      ---
      """
    And the file "README.md":
      """
      <!-- ubiq:readme:start -->
      <!-- ubiq:readme:end -->
      """
    When I run "ubiq check"
    Then it exits with status 1
    And it reports E015 at "glossary/feature.md" line 3 saying "README.md has no field link"
```

## A historical README is exempt

A README that `ubiq.yaml` lists as `historical` keeps the list it had.

```gherkin
  Scenario: A historical README needs no links
    Given the file "ubiq.yaml":
      """
      docs: ["README.md"]
      glossary: ["glossary/*.md"]
      historical: ["README.md"]
      """
    And the file "glossary/feature.md":
      """
      ---
      term: feature
      readme: root
      ---
      """
    And the file "README.md":
      """
      # Archived list
      """
    When I run "ubiq check"
    Then it exits with status 0
    And it reports no E015
```
