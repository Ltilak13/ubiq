"""`ubiq sync --from github`: adopt a hand edit on GitHub as a frontmatter patch (decision 0022)."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from conftest import git
from test_part_of import PART_OF
from test_plan_records import plan_text
from test_sync import READ, Fake, issue

from ubiq.base import FRONTMATTER_RE
from ubiq.github_adoption import cmd_adopt
from ubiq.tracking.sync import ADOPTED, FACTS

ROOT = Path(__file__).resolve().parents[1]
PLAN = "plans/demo.md"
STEPS = "  first:\n    issue: 11\n    requires: []\n  second:\n    issue: 12\n    requires: [first]\n"


def committed(root, files, config):
    """A repository whose `main` holds `files` and `config`, as the last `--apply` mirrored them."""
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    (root / "ubiq.yaml").write_text(config)
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-A")
    git(root, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "records")
    return root


SYNC = 'sync:\n  repo: o/r\n  records:\n    - {glob: "plans/*.md", kind: plan}\n'


def plan_repo(root, steps=STEPS):
    return committed(root, {PLAN: plan_text("demo", 10, steps).replace("trunk: main\n", "trunk: main\npriority: P2\n")},
                     SYNC)


def gh(number, labels=("priority: P2",), blocked_by=(), sub_issues=None):
    """An open issue as GitHub lists it, with its links read as the adapter reads them."""
    return {**issue(number), "id": 1000 + number, "labels": [{"name": x} for x in labels],
            "issue_dependencies_summary": {"total_blocked_by": len(blocked_by)},
            "_blocked_by": list(blocked_by), **({"_sub_issues": sub_issues} if sub_issues is not None else {})}


def github(*issues):
    """A fake transport that answers the issue list, and each issue's blockers and sub-issues."""
    answers = {READ: [{k: v for k, v in i.items() if not k.startswith("_")} for i in issues]}
    for i in issues:
        answers["GET", f"/{i['number']}/dependencies/blocked_by?per_page=100&page=1"] = [
            {"number": n, "id": 1000 + n} for n in i["_blocked_by"]]
        answers["GET", f"/{i['number']}/sub_issues?per_page=100&page=1"] = [
            {"number": n} for n in i.get("_sub_issues", [])]
    return Fake(answers)


def mirrored(*changed):
    """GitHub as the last `--apply` left it for `plan_repo`, with the issues in `changed` in their place."""
    issues = {10: gh(10, sub_issues=[11, 12]), 11: gh(11), 12: gh(12, blocked_by=[11])}
    return github(*{**issues, **{i["number"]: i for i in changed}}.values())


def adopt(root, fake, capsys, write=False):
    args = SimpleNamespace(root=str(root), repo=None, write=write, base="main", source="github")
    status = cmd_adopt(args, fake, 0)
    out = capsys.readouterr()
    return status, out.out, out.err


def step(root, name):
    front = yaml.safe_load(FRONTMATTER_RE.match((root / PLAN).read_text()).group(1))
    return front["steps"][name]


def test_a_priority_label_edited_on_github_is_a_patch_that_write_applies(tmp_path, capsys):
    root = plan_repo(tmp_path)
    fake = mirrored(gh(12, labels=["priority: P1"], blocked_by=[11]))
    before = (root / PLAN).read_text()
    status, out, err = adopt(root, fake, capsys)
    assert status == 1, err
    assert out.startswith(f"--- a/{PLAN}\n+++ b/{PLAN}\n") and "+    priority: P1\n" in out
    assert (root / PLAN).read_text() == before, "a dry run writes nothing"
    assert {method for method, *_ in fake.calls} == {"GET"}, "GitHub is only read"
    assert adopt(root, fake, capsys, write=True)[:2] == (0, f"updated: {PLAN}\n")
    assert step(root, "second")["priority"] == "P1" and "priority" not in step(root, "first")
    assert adopt(root, fake, capsys) == (0, "", ""), "the working tree now holds GitHub's value"
    assert git(root, "status", "--porcelain") == f"M {PLAN}", "nothing commits the patch"


def test_blocked_by_links_edited_on_github_become_requires_values(tmp_path, capsys):
    # `fourth` has a pull request and no issue, so no link stands for it and it stays.
    root = plan_repo(tmp_path, STEPS + "  third:\n    issue: 13\n    requires: [first, fourth]\n"
                                       "  fourth:\n    pr: 9\n    requires: []\n")
    fake = mirrored(gh(10, sub_issues=[11, 12, 13]), gh(12),  # #11 no longer blocks #12
                    gh(13, blocked_by=[11, 12]))              # #12 now blocks #13
    status, _, err = adopt(root, fake, capsys, write=True)
    assert status == 0, err
    assert step(root, "second")["requires"] == []
    assert step(root, "third")["requires"] == ["first", "fourth", "second"]
    assert adopt(root, fake, capsys)[0] == 0


def test_a_sub_issue_moved_on_github_becomes_the_part_of_of_its_record(tmp_path, capsys):
    root = committed(tmp_path, {
        "f/parent.md": "---\nname: parent-feature\nissue: 11\n---\n",
        "f/other.md": "---\nname: other-feature\nissue: 13\n---\n",
        "f/child.md": "---\nname: child\nissue: 12\npart_of: [parent-feature]\n---\n",
        "schema.json": json.dumps({"properties": {"part_of": PART_OF}})},
        SYNC + 'glossary:\n  - {glob: "f/*.md", term_field: name, ns: feature}\n'
        'schemas:\n  - schema: schema.json\n    files: ["f/*.md"]\n    format: frontmatter\n')
    fake = github(gh(11, sub_issues=[]), gh(12), gh(13, sub_issues=[12]))
    status, out, err = adopt(root, fake, capsys)
    assert status == 1, err
    assert "-part_of: [parent-feature]\n+part_of: [other-feature]\n" in out


def test_a_record_that_changed_since_main_conflicts_and_nothing_is_written(tmp_path, capsys):
    root = plan_repo(tmp_path)
    path = root / PLAN
    path.write_text(path.read_text().replace("    issue: 12\n", "    issue: 12\n    priority: P3\n"))
    edited = path.read_text()
    fake = mirrored(gh(12, labels=["priority: P1"], blocked_by=[11]))
    for write in (False, True):
        status, out, err = adopt(root, fake, capsys, write)
        assert (status, out) == (2, "")
        assert f"{PLAN}:" in err and "conflict: priority of demo/second changed" in err and "to P1" in err
        assert err.endswith("ubiq sync --from github: nothing written\n")
        assert path.read_text() == edited


def test_a_working_tree_that_already_holds_githubs_value_needs_no_patch(tmp_path, capsys):
    root = plan_repo(tmp_path)
    path = root / PLAN
    path.write_text(path.read_text().replace("    issue: 12\n", "    issue: 12\n    priority: P1\n"))
    fake = mirrored(gh(12, labels=["priority: P1"], blocked_by=[11]))
    assert adopt(root, fake, capsys) == (0, "", "")


def test_only_a_fact_that_a_facts_entry_mirrors_is_adopted(tmp_path, capsys):
    assert set(ADOPTED) <= set(FACTS)
    root = plan_repo(tmp_path)
    # A sub-issue added by hand that no record puts there, and two priority labels on one issue.
    fake = mirrored(gh(10, sub_issues=[11, 12, 99]), gh(99, labels=()),
                    gh(12, labels=["priority: P1", "priority: P3"], blocked_by=[11]))
    status, out, err = adopt(root, fake, capsys)
    assert (status, out) == (0, "")
    assert err == "not adopted: priority of demo/second on #12: GitHub has no single priority for #12\n"


@pytest.mark.repo
def test_the_drift_job_prints_the_patch_that_adopts_the_drift_in_its_summary():
    jobs = yaml.safe_load((ROOT / ".github/workflows/github-sync.yml").read_text())["jobs"]
    [step] = [s for s in jobs["drift"]["steps"] if s.get("name") == "Report drift between main and GitHub"]
    commands = [line.strip() for line in step["run"].splitlines() if line.strip().startswith("ubiq ")]
    assert 'ubiq sync --from github > "$RUNNER_TEMP/adopt.diff" || adopt=$?' in commands
    assert not any("--write" in c or "--apply" in c for c in commands) and "git " not in step["run"].replace(
        "git rev-parse", "")
    assert step["run"].count('"$GITHUB_STEP_SUMMARY"') == 2
    assert jobs["drift"]["permissions"]["contents"] == "read"
