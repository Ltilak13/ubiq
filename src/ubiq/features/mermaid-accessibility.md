---
name: mermaid-accessibility
requires: [frontmatter-schemas]
codes: []
config: []
docs: docs/spec.md
summary: Every Mermaid diagram, written or generated, carries accTitle and accDescr.
issue: 224
scenario: true
---

Closes #224. `ubiq graph --format mermaid` and the dogfood diagram generator emit both lines, and
`tests/test_mermaid_accessibility.py` fails when a Mermaid block in the repository's Markdown lacks either.
