"""Every Mermaid diagram in the repository's own Markdown carries `accTitle` and `accDescr`.

`docs/policies/fact-homes.md` asks for both. This is a repo-level test rather than a `ubiq check`
diagnostic: the rule is this repository's documentation policy, and `ubiq check` has no setting to
apply it per project. Blocks between `ubiq:graph` markers are skipped because `ubiq graph`
generates them and W009 compares them with its own output.
"""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_FENCE = re.compile(r"^(?P<indent>\s{0,3})(?P<mark>`{3,}|~{3,})\s*(?P<info>[^`]*)$")
_GRAPH_OPEN = re.compile(r"^\s*<!--\s*ubiq:graph\b")
_GRAPH_CLOSE = re.compile(r"^\s*<!--\s*/ubiq:graph\s*-->")


def mermaid_blocks(text: str) -> list[tuple[int, list[str]]]:
    """(line, body) of each top-level mermaid fence outside generated `ubiq:graph` blocks."""
    blocks, fence, body, start, generated = [], None, [], 0, False
    for number, line in enumerate(text.splitlines(), 1):
        match = _FENCE.match(line)
        if fence is None:
            if _GRAPH_OPEN.match(line):
                generated = True
            elif _GRAPH_CLOSE.match(line):
                generated = False
            elif match:
                fence = (match["mark"], match["info"].strip() == "mermaid" and not generated)
                body, start = [], number
        elif match and match["mark"][0] == fence[0][0] and len(match["mark"]) >= len(fence[0]) and not match["info"].strip():
            if fence[1]:
                blocks.append((start, body))
            fence = None
        else:
            body.append(line)
    return blocks


def missing_lines(body: list[str]) -> list[str]:
    """`accTitle` and `accDescr` that are absent or empty; `accDescr` may use the `{ ... }` block form."""
    text = "\n".join(body)
    present = {
        "accTitle": re.search(r"^\s*accTitle[ \t]*:[ \t]*\S", text, re.MULTILINE),
        "accDescr": re.search(r"^\s*accDescr[ \t]*(?::[ \t]*\S|\{\s*[^}\s][^}]*\})", text, re.MULTILINE),
    }
    return [key for key, found in present.items() if not found]


def _markdown_files():
    names = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    return [ROOT / name for name in names if not name.startswith("tests/fixtures/")]


def test_repository_mermaid_blocks_have_accessible_title_and_description():
    problems = []
    for path in _markdown_files():
        for line, body in mermaid_blocks(path.read_text(encoding="utf-8")):
            problems += [f"{path.relative_to(ROOT)}:{line}: missing {key}" for key in missing_lines(body)]
    assert not problems, "\n".join(problems)


def test_scanner_finds_blocks_and_reports_missing_lines():
    text = """\
```mermaid
flowchart LR
  accTitle: t
  a --> b
```
~~~markdown
```mermaid
flowchart LR
```
~~~
<!-- ubiq:graph target=x -->
```mermaid
flowchart LR
```
<!-- /ubiq:graph -->
"""
    blocks = mermaid_blocks(text)
    assert [line for line, _ in blocks] == [1]
    assert missing_lines(blocks[0][1]) == ["accDescr"]


def test_description_block_counts_only_when_it_has_text():
    assert missing_lines(["accTitle: t", "accDescr {", "  The answer.", "}"]) == []
    assert missing_lines(["accTitle: t", "accDescr {", "}"]) == ["accDescr"]
    assert missing_lines(["accTitle:", "accDescr: d"]) == ["accTitle"]
