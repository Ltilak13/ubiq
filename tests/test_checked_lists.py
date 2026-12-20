"""Hand-written ordered lists behind `<!-- ubiq:check as=ordered -->`, checked against the records (W025)."""

import io
import json
import re
import shutil
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
from test_tracking import GOOD, errors, repo, run

from ubiq.checked.lists import LIST
from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
MARKER = "<!-- ubiq:check as=ordered edge=requires -->"
HOST = "---\nname: demo\n---\n\n"


def lst(items, marker=MARKER):
    return "\n".join([marker, *items, "<!-- /ubiq:check -->"]) + "\n"


def check_list(root, capsys, text, host=HOST):
    """The W025 of a repository whose `f/demo.md` holds `text` after `host` (the text starts at
    line 5 of the default host). The goal `work` requires `alpha` and `beta`."""
    if not (root / "f").exists():
        repo(root, GOOD)
    (root / "f/demo.md").write_text(host + text)
    _, report = run(root, capsys, "check")
    return errors(report, "W025")


def test_items_resolve_by_link_code_emphasis_or_text_and_a_requirement_comes_first(tmp_path, capsys):
    items = ["1. [the second](beta.md): any prose, with `code` and a [link](alpha.md)",
             "2. `feature:alpha`",
             "   Continued on a second line.",
             "3. [the goal](../g/work.md)"]
    assert check_list(tmp_path, capsys, lst(items)) == []
    assert check_list(tmp_path, capsys, lst(["1. beta", "2. **alpha**: bold names it", "3) work"])) == []
    # The order of unrelated records is free, and a list may leave out records.
    assert check_list(tmp_path, capsys, lst(["1. beta", "2. alpha"])) == []


def test_an_item_that_comes_before_what_it_requires_is_reported_at_its_line(tmp_path, capsys):
    found = check_list(tmp_path, capsys, lst(["1. alpha", "2. work", "3. beta", "4. nobody"]))
    assert [(d["file"], d["line"]) for d in found] == [("f/demo.md", 7), ("f/demo.md", 9)]
    assert "goal:work has a requires path to feature:beta, which comes later" in found[0]["message"]
    assert found[0]["message"].startswith("checked list: item 2")
    assert "nobody" in found[1]["message"] and "item 4" in found[1]["message"]


def test_a_path_through_a_record_the_list_omits_still_counts(tmp_path, capsys):
    repo(tmp_path, GOOD.replace("[alpha, beta]", "[alpha]"))
    config = tmp_path / "ubiq.yaml"
    config.write_text(config.read_text().replace('files: ["g/*.md"]', 'files: ["g/*.md", "f/alpha.md"]'))
    (tmp_path / "f/alpha.md").write_text("---\nname: alpha\ncriteria:\n  AC1:\n    requires: [beta]\n---\n")
    assert check_list(tmp_path, capsys, lst(["1. beta", "2. work"])) == []
    [found] = check_list(tmp_path, capsys, lst(["1. work", "2. beta"]))
    assert found["line"] == 6 and "goal:work has a requires path to feature:beta" in found["message"]


def test_a_record_named_twice_is_reported_at_its_second_item(tmp_path, capsys):
    [found] = check_list(tmp_path, capsys, lst(["1. alpha", "2. beta", "3. [again](alpha.md)"]))
    assert found["line"] == 8 and "item 3: names feature:alpha again (item 1)" in found["message"]


def test_complete_reports_a_record_that_the_list_omits_at_the_marker(tmp_path, capsys):
    marker = "<!-- ubiq:check as=ordered edge=requires of=work complete=true -->"
    assert check_list(tmp_path, capsys, lst(["1. alpha", "2. beta", "3. work"], marker)) == []
    [found] = check_list(tmp_path, capsys, lst(["1. alpha", "2. work"], marker))
    assert found["line"] == 5 and "missing feature:beta" in found["message"]
    # Without `complete` the list may leave records out, and records outside the set may appear.
    assert check_list(tmp_path, capsys, lst(["1. alpha", "2. work"], marker.replace(" complete=true", ""))) == []
    assert check_list(tmp_path, capsys, lst(["1. beta", "2. alpha", "3. work", "4. demo"], marker)) == []


def test_items_may_name_the_entries_of_a_mapping_in_the_host_file(tmp_path, capsys):
    host = ("---\nname: demo\nsteps:\n  decide:\n    requires: []\n  build:\n    requires: [decide]\n"
            "  ship:\n    requires: [build, decide]\n---\n\n")
    marker = "<!-- ubiq:check as=ordered edge=requires within=steps complete=true -->"
    ok = ["1. `decide`: first", "2. `build`", "3. `ship`"]
    assert check_list(tmp_path, capsys, lst(ok, marker), host) == []
    found = check_list(tmp_path, capsys, lst(["1. `ship`", "2. `decide`", "3. `typo`"], marker), host)
    assert [d["line"] for d in found] == [12, 13, 15]
    assert "missing build" in found[0]["message"]
    assert "ship has a requires path to decide, which comes later" in found[1]["message"]
    assert "no entry 'typo'" in found[2]["message"]
    of = marker.replace("complete=true", "of=build complete=true")
    assert check_list(tmp_path, capsys, lst(["1. decide", "2. build"], of), host) == []


def test_an_unreadable_list_is_reported_and_a_fenced_marker_is_an_example(tmp_path, capsys):
    good = lst(["1. alpha"])
    bad = [good.replace(" edge=requires", ""),
           good.replace("as=ordered", "as=ordered record=Name"),
           good.replace("as=ordered", "as=ordered complete=true"),
           good.replace("edge=requires", "edge=requires within=steps"),
           good.replace("1. alpha", "Some prose."),
           good.replace("1. alpha", "- alpha"),
           good.replace("1. alpha", "1. alpha\n\nNot part of the list."),
           MARKER + "\n1. alpha\n"]                                                    # never closed
    text = "\n".join([
        "````md\n" + lst(["1. nobody"]) + "````",                                        # an example
        lst(["1. nobody"]).replace("ubiq:check as=ordered", "ubiq:example as=ordered"),  # another marker
        "1. nobody\n2. unmarked\n",
        *bad])
    found = check_list(tmp_path, capsys, text)
    assert [d["line"] for d in found] == [5 + text[:text.rindex(b)].count("\n") for b in bad]
    for d, words in zip(found, ["edge=", "record", "complete needs of=", "within=steps",
                                "one ordered list", "one ordered list", "one ordered list", "no closing"]):
        assert d["message"].startswith("checked list: ") and words in d["message"], d


def test_a_marker_for_another_structure_is_not_a_list_and_an_unknown_one_is_reported(tmp_path, capsys):
    table = "<!-- ubiq:check record=Record -->\n| Record |\n| --- |\n| alpha |\n<!-- /ubiq:check -->\n"
    assert check_list(tmp_path, capsys, table) == []
    _, report = run(tmp_path, capsys, "check")
    assert errors(report, "W023") == []
    (tmp_path / "f/demo.md").write_text(HOST + lst(["1. alpha"], "<!-- ubiq:check as=nothing -->"))
    _, report = run(tmp_path, capsys, "check")
    [found] = errors(report, "W023")
    assert found["line"] == 5 and "unknown structure as=nothing (use as=table, as=ordered" in found["message"]


def w025(root):
    _, report = main_check(root)
    return errors(report, "W025")


def main_check(root):
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        status = main(["check", "--root", str(root), "--json"])
    return status, json.loads(out.getvalue())


@pytest.mark.repo
def test_the_fewer_commands_plan_lists_its_steps_in_dependency_order():
    [block] = LIST.parse((ROOT / "docs/plans/done/fewer-commands.md").read_text())
    assert block.attrs == {"as": "ordered", "edge": "requires", "within": "steps", "complete": "true"}
    assert w025(ROOT) == []


@pytest.mark.repo
def test_a_step_listed_before_what_it_requires_or_the_last_step_left_out_is_reported(tmp_path):
    shutil.copytree(ROOT, tmp_path / "r", ignore=shutil.ignore_patterns(
        ".git", ".venv", "__pycache__", "*.egg-info", ".*_cache", "tests", "node_modules"))
    plan = tmp_path / "r/docs/plans/done/fewer-commands.md"
    text = plan.read_text()
    items = [line for line in text.splitlines() if re.match(r"\d+\. `", line)]
    first, second = items[0], items[1]
    plan.write_text(text.replace(first, "@@").replace(second, first).replace("@@", second))
    [found] = w025(tmp_path / "r")
    assert "requires path to command-surface-decision" in found["message"]
    last = re.match(r"\d+\. `([^`]+)`", items[-1]).group(1)
    plan.write_text(text.replace(items[-1], ""))
    [found] = w025(tmp_path / "r")
    assert f"missing {last}" in found["message"]
