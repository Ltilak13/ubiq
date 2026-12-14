"""Hand-written task lists behind `<!-- ubiq:check as=tasks -->`: each box agrees with a record (W026)."""

import io
import json
import shutil
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
from test_tracking import GOOD, errors, repo, run

from ubiq.checked_task_lists import TASKS
from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
MARKER = '<!-- ubiq:check as=tasks field=status done="shipped,accepted" -->'
HOST = "---\nname: demo\n---\n\n"


def tasks(items, marker=MARKER):
    return "\n".join([marker, *items, "<!-- /ubiq:check -->"]) + "\n"


def check_tasks(root, capsys, text, host=HOST):
    """The W026 of a repository whose `f/demo.md` holds `text` after `host`. `alpha` is shipped, `beta` is
    planned with owners, and `gamma` has neither field."""
    if not (root / "f").exists():
        repo(root, GOOD, features=("gamma",))
        (root / "f/alpha.md").write_text("---\nname: alpha\nstatus: shipped\n---\n")
        (root / "f/beta.md").write_text("---\nname: beta\nstatus: planned\nowners: [ann]\n---\n")
    (root / "f/demo.md").write_text(host + text)
    _, report = run(root, capsys, "check")
    return errors(report, "W026")


def test_a_box_that_agrees_with_its_record_passes_whatever_the_item_marker(tmp_path, capsys):
    items = ["- [x] alpha", "* [ ] `beta`: planned still", "+ [X] [first](alpha.md)", "1. [ ] `feature:gamma`",
             "   - [x] a nested box is the item's own prose"]
    assert check_tasks(tmp_path, capsys, tasks(items)) == []


def test_a_box_that_disagrees_with_its_record_is_reported_at_its_line(tmp_path, capsys):
    found = check_tasks(tmp_path, capsys, tasks(["- [ ] alpha", "- [x] beta", "- [x] gamma", "- [x] nobody",
                                                 "- alpha has no box"]))
    assert [(d["file"], d["line"]) for d in found] == [("f/demo.md", n) for n in (6, 7, 8, 9, 10)]
    assert found[0]["message"].startswith("checked task list: item 1: not checked, but status of feature:alpha is 'shipped'")
    assert "item 2: checked, but status of feature:beta is 'planned', not shipped or accepted" in found[1]["message"]
    assert "status of feature:gamma is not set" in found[2]["message"]
    assert "nobody" in found[3]["message"] and "item 5: no checkbox" in found[4]["message"]


def test_without_done_a_box_asks_only_that_the_field_is_set(tmp_path, capsys):
    marker = "<!-- ubiq:check as=tasks field=owners -->"
    assert check_tasks(tmp_path, capsys, tasks(["- [ ] alpha", "- [x] beta"], marker)) == []
    [found] = check_tasks(tmp_path, capsys, tasks(["- [x] alpha"], marker))
    assert "checked, but owners of feature:alpha is not set" in found["message"]


def test_items_may_name_the_entries_of_a_mapping_in_the_host_file(tmp_path, capsys):
    host = "---\nname: demo\nsteps:\n  decide:\n    pr: 3\n  build:\n    requires: []\n---\n\n"
    marker = "<!-- ubiq:check as=tasks within=steps field=pr -->"
    assert check_tasks(tmp_path, capsys, tasks(["- [x] `decide`", "- [ ] `build`"], marker), host) == []
    found = check_tasks(tmp_path, capsys, tasks(["- [ ] `decide`", "- [x] `build`", "- [ ] `typo`"], marker), host)
    assert [d["line"] for d in found] == [11, 12, 13]
    assert "pr of decide is '3'" in found[0]["message"] and "pr of build is not set" in found[1]["message"]
    assert "no entry 'typo'" in found[2]["message"]


def test_an_unreadable_task_list_is_reported_and_a_fenced_marker_is_an_example(tmp_path, capsys):
    good = tasks(["- [x] alpha"])
    bad = [good.replace(" field=status", ""),
           good.replace("as=tasks", "as=tasks edge=requires"),
           good.replace("as=tasks", "as=tasks complete=true"),
           good.replace("field=status", "field=status within=steps"),
           good.replace("- [x] alpha", "Some prose."),
           good.replace("- [x] alpha", "- [x] alpha\n\nNot part of the list."),
           MARKER + "\n- [x] alpha\n"]                                                    # never closed
    text = "\n".join([
        "````md\n" + tasks(["- [x] nobody"]) + "````",                                       # an example
        tasks(["- [x] nobody"]).replace("ubiq:check as=tasks", "ubiq:example as=tasks"),    # another marker
        "- [x] nobody\n- [ ] unmarked\n",
        *bad])
    found = check_tasks(tmp_path, capsys, text)
    assert [d["line"] for d in found] == [5 + text[:text.rindex(b)].count("\n") for b in bad]
    for d, words in zip(found, ["field=", "edge", "complete", "within=steps", "one task list",
                                "one task list", "no closing"]):
        assert d["message"].startswith("checked task list: ") and words in d["message"], d


def w026(root):
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        main(["check", "--root", str(root), "--json"])
    return errors(json.loads(out.getvalue()), "W026")


@pytest.mark.repo
def test_the_structure_types_steps_are_a_marked_task_list_that_is_current():
    [block] = TASKS.parse((ROOT / "docs/plans/no-code-spec-views.md").read_text())
    assert block.attrs == {"as": "tasks", "within": "steps", "field": "pr"}
    assert w026(ROOT) == []


@pytest.mark.repo
def test_a_box_that_the_step_contradicts_is_reported(tmp_path):
    shutil.copytree(ROOT, tmp_path / "r", ignore=shutil.ignore_patterns(
        ".git", ".venv", "__pycache__", "*.egg-info", ".*_cache", "tests", "node_modules"))
    plan = tmp_path / "r/docs/plans/no-code-spec-views.md"
    text = plan.read_text()
    plan.write_text(text.replace("- [x] `check-ordered-lists`", "- [ ] `check-ordered-lists`"))
    [found] = w026(tmp_path / "r")
    assert "not checked, but pr of check-ordered-lists is '719'" in found["message"]
    plan.write_text(text.replace("- [ ] `check-footnotes`", "- [x] `check-footnotes`"))
    [found] = w026(tmp_path / "r")
    assert "checked, but pr of check-footnotes is not set" in found["message"]
