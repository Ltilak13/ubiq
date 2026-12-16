"""The sections that a marker requires of documents, in order (W027): `<!-- ubiq:check as=outline -->`."""

import io
import json
import shutil
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
from test_tracking import GOOD, errors, repo, run

from ubiq.checked_outlines import OUTLINE
from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
MARKER = '<!-- ubiq:check as=outline sections="Objective,Acceptance evidence" -->'
OUTLINE_FILE = "---\nname: {name}\n---\n\n# Title\n\n## Objective\n\nText.\n\n## Scope\n\n## Acceptance evidence\n"


def marked(marker=MARKER, rule="The rule, in prose."):
    return f"{marker}\n{rule}\n<!-- /ubiq:check -->\n"


def check_outline(root, capsys, text, others=None):
    """The W027 of a repository whose `f/demo.md` holds `text` after its frontmatter, and whose goals
    `g/a.md` and `g/b.md` hold `others` (by default a document with both sections)."""
    if not (root / "f").exists():
        repo(root, GOOD)
    (root / "f/demo.md").write_text("---\nname: demo\n---\n\n" + text)
    for name in ("a", "b"):
        (root / f"g/{name}.md").write_text((others or OUTLINE_FILE).format(name=name))
    _, report = run(root, capsys, "check")
    return errors(report, "W027")


def test_a_document_with_the_sections_in_order_passes_and_other_sections_may_stand_between(tmp_path, capsys):
    marker = MARKER.replace("sections=", 'files="g/[ab].md" sections=')
    assert check_outline(tmp_path, capsys, marked(marker)) == []
    # The sections of the host itself, when the marker names no files.
    own = marked(MARKER) + "\n## Objective\n\n### Nested\n\n## 2. **Acceptance** `evidence`\n"
    assert check_outline(tmp_path, capsys, own) == []


def test_a_missing_section_is_reported_at_the_document_and_a_misordered_one_at_its_heading(tmp_path, capsys):
    marker = MARKER.replace("sections=", 'files="g/[ab].md" sections=')
    others = "---\nname: {name}\n---\n\n## Acceptance evidence\n\n## Scope\n\n## Objective\n"
    found = check_outline(tmp_path, capsys, marked(marker), others)
    assert [(d["file"], d["line"]) for d in found] == [("g/a.md", 9), ("g/b.md", 9)]
    assert found[0]["message"].startswith("checked outline: ")
    assert "section 'Objective' comes after 'Acceptance evidence'" in found[0]["message"]
    assert "f/demo.md:5" in found[0]["message"]
    others = "---\nname: {name}\n---\n\n## Objective\n"
    found = check_outline(tmp_path, capsys, marked(marker), others)
    assert [(d["file"], d["line"]) for d in found] == [("g/a.md", 1), ("g/b.md", 1)]
    assert "missing section 'Acceptance evidence'" in found[0]["message"]


def test_level_selects_the_headings_and_fenced_or_other_headings_are_not_sections(tmp_path, capsys):
    others = "---\nname: {name}\n---\n\n## Objective\n\n```md\n## Acceptance evidence\n```\n\n### Acceptance evidence\n"
    marker = MARKER.replace("sections=", 'files="g/[ab].md" sections=')
    [first, _] = check_outline(tmp_path, capsys, marked(marker), others)
    assert "missing section 'Acceptance evidence'" in first["message"]
    assert check_outline(tmp_path, capsys, marked(marker.replace("sections=", "level=3 sections=")
                                                  .replace("Objective,", "")), others) == []


def test_an_unreadable_outline_marker_is_reported_at_the_marker_and_a_fenced_one_is_an_example(tmp_path, capsys):
    bad = [MARKER.replace(' sections="Objective,Acceptance evidence"', ""),
           MARKER.replace("sections=", "level=7 sections="),
           MARKER.replace("sections=", "level=two sections="),
           MARKER.replace('"Objective,Acceptance evidence"', '","'),
           MARKER.replace("as=outline", "as=outline record=Name"),
           MARKER.replace("sections=", 'files="g/none*.md" sections=')]
    text = "\n".join(["````md\n" + marked() + "````", marked().replace("ubiq:check", "ubiq:example"),
                      *map(marked, bad), MARKER + "\nnever closed\n"])
    found = check_outline(tmp_path, capsys, text)
    assert [d["line"] for d in found] == [5 + text[:text.rindex(b)].count("\n") for b in [*bad, MARKER]]
    for d, words in zip(found, ["sections=", "level", "level", "sections", "record", "matches no document",
                                "no closing"]):
        assert d["message"].startswith("checked outline: ") and words in d["message"], d
    assert found[0]["file"] == "f/demo.md"


def w027(root):
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        main(["check", "--root", str(root), "--json"])
    return errors(json.loads(out.getvalue()), "W027")


@pytest.mark.repo
def test_the_goals_readme_requires_the_sections_of_every_goal_and_they_are_current():
    [block] = OUTLINE.parse((ROOT / "docs/goals/README.md").read_text())
    assert block.attrs == {"as": "outline", "files": "docs/goals/*-goal.md",
                           "sections": "Objective,Acceptance evidence"}
    assert w027(ROOT) == []


@pytest.mark.repo
def test_a_goal_that_lacks_or_misorders_a_section_is_reported_at_the_goal(tmp_path):
    shutil.copytree(ROOT, tmp_path / "r", ignore=shutil.ignore_patterns(
        ".git", ".venv", "__pycache__", "*.egg-info", ".*_cache", "tests", "node_modules"))
    goal = tmp_path / "r/docs/goals/work-tracking-goal.md"
    text = goal.read_text()
    goal.write_text(text.replace("## Acceptance evidence", "## Evidence"))
    [found] = w027(tmp_path / "r")
    assert found["file"] == "docs/goals/work-tracking-goal.md" and found["line"] == 1
    assert "missing section 'Acceptance evidence'" in found["message"]
    swapped = text.replace("## Objective", "@@").replace("## Acceptance evidence", "## Objective").replace("@@", "## Acceptance evidence")
    goal.write_text(swapped)
    [found] = w027(tmp_path / "r")
    assert "section 'Objective' comes after 'Acceptance evidence'" in found["message"] and found["line"] > 1
