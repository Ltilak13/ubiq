Feature: Mermaid accessibility
  Scenarios that prove Mermaid diagrams carry accTitle and accDescr.

  @mermaid-accessibility
  Scenario: Every Mermaid block in the repository is accessible
    When I scan every Markdown file for Mermaid blocks, including "ubiq:graph" blocks
    Then each has "accTitle" and "accDescr"

  @mermaid-accessibility
  Scenario: Graph output is accessible
    When I run "ubiq graph --format mermaid"
    Then the lines after "flowchart LR" are "accTitle" and "accDescr"

  @mermaid-accessibility
  Scenario: Generated diagrams stay deterministic
    When I regenerate the dogfood diagrams twice
    Then both outputs are identical
