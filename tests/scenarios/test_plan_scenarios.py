"""Step definitions for the plan scenarios in docs/plans/*.feature.

Each scenario writes records into a temporary repository, gives the sync a
GitHub that lives in memory, and runs the ubiq CLI against both. A preview
reads GitHub and never writes to it. Each phrase is one literal pattern on one
function (decision 0002).
"""

import io
import json
import re
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("pytest_bdd")  # the minimum-dependency and wheel jobs install pytest only

from pytest_bdd import given, parsers, scenarios, then, when

from ubiq.cli import main
from ubiq.sync import cmd_sync

PLANS = Path(__file__).resolve().parents[2] / "docs" / "plans"
scenarios(*sorted(str(p) for p in PLANS.glob("*.feature")))

SCHEMAS = Path(__file__).resolve().parents[2] / ".ubiq" / "schemas"
REPO = "o/r"
BOT = "github-actions[bot]"  # the login whose markers the sync trusts
API = f"https://api.github.com/repos/{REPO}"


class MemoryGitHub:
    """The GitHub REST reads the sync makes, answered from scenario state.

    A write fails the scenario: a preview must never change GitHub.
    """

    def __init__(self):
        self.issues = {}
        self.sub_issues = {}
        self.blocked_by = {}
        self.branches = []
        self.open_pulls = []
        self.merged = {}

    def __call__(self, method, url, token, payload=None):
        if method != "GET":
            raise AssertionError(f"a preview wrote to GitHub: {method} {url}")
        path, _, query = url.removeprefix(API).partition("?")
        page = re.search(r"(?:^|&)page=(\d+)", query)
        if page and page.group(1) != "1":
            return []
        if path == "/issues":
            return [self._issue(n) for n in sorted(self.issues)]
        if match := re.fullmatch(r"/issues/(\d+)/sub_issues", path):
            return [{"number": n} for n in self.sub_issues.get(int(match.group(1)), [])]
        if match := re.fullmatch(r"/issues/(\d+)/dependencies/blocked_by", path):
            return [{"number": n, "id": 1000 + n} for n in self.blocked_by.get(int(match.group(1)), [])]
        if re.fullmatch(r"/issues/\d+/comments", path):
            return []
        if path == "/branches":
            return [{"name": name} for name in self.branches]
        if path == "/pulls":
            return self.open_pulls
        if re.fullmatch(r"/pulls/\d+/commits", path):
            return []
        if match := re.fullmatch(r"/pulls/(\d+)", path):
            number = int(match.group(1))
            if number not in self.merged:
                raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
            return {"number": number, "merged": True, "base": {"ref": self.merged[number]}}
        raise AssertionError(f"unexpected GitHub read: {url}")

    def _issue(self, number):
        issue = self.issues[number]
        blockers = self.blocked_by.get(number, [])
        return {**issue, "id": 1000 + number,
                "issue_dependencies_summary": {"blocked_by": len(blockers), "total_blocked_by": len(blockers)}}


@pytest.fixture
def repo(tmp_path):
    return {"root": tmp_path, "github": MemoryGitHub(), "out": None, "err": "", "status": None, "actions": []}


def write(repo, path, text):
    target = repo["root"] / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)


def rows(datatable):
    header, *body = datatable
    return [dict(zip(header, row)) for row in body]


# -- the repository ----------------------------------------------------------------

@given("a repository that mirrors its records to GitHub with this ubiq.yaml:")
def _(repo, docstring):
    write(repo, "ubiq.yaml", docstring + "\n")


@given("the plan schemas of this repository")
def _(repo):
    for name in ("plan.json", "tracking.json", "primitives.json"):
        write(repo, f".ubiq/schemas/{name}", (SCHEMAS / name).read_text())


@given(parsers.parse('the file "{path}":'))
def _(repo, path, docstring):
    write(repo, path, docstring + "\n")


# -- GitHub ------------------------------------------------------------------------

@given("GitHub has these issues:")
def _(repo, datatable):
    for row in rows(datatable):
        number = int(row["issue"])
        author = row.get("author") or BOT
        marker = row.get("marker", "")
        body = f"Issue text.\n\n<!-- {marker} -->\n" if marker else "Issue text.\n"
        labels = [{"name": name.strip()} for name in row.get("labels", "").split(",") if name.strip()]
        repo["github"].issues[number] = {"number": number, "state": row.get("state") or "open",
                                         "title": f"Issue {number}", "body": body,
                                         "user": {"login": author}, "labels": labels}


@given(parsers.parse("issue {parent:d} has the sub-issues {children}"))
def _(repo, parent, children):
    repo["github"].sub_issues[parent] = [int(n) for n in re.findall(r"\d+", children)]


@given(parsers.parse("issue {number:d} is blocked by issue {blocker:d}"))
def _(repo, number, blocker):
    repo["github"].blocked_by.setdefault(number, []).append(blocker)


@given(parsers.parse('GitHub has the branch "{name}"'))
def _(repo, name):
    repo["github"].branches.append(name)


@given(parsers.parse('pull request {number:d} from "{head}" into "{base}" is open'))
def _(repo, number, head, base):
    repo["github"].open_pulls.append({
        "number": number, "body": "",
        "head": {"ref": head, "repo": {"full_name": REPO}},
        "base": {"ref": base, "repo": {"full_name": REPO, "default_branch": "main"}}})


@given(parsers.parse('pull request {number:d} merged into "{base}"'))
def _(repo, number, base):
    repo["github"].merged[number] = base


# -- running ubiq ------------------------------------------------------------------

def run(repo, call):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        repo["status"] = call()
    repo["out"], repo["err"] = out.getvalue(), err.getvalue()


@when("I preview the sync")
def _(repo, monkeypatch):
    preview(repo, monkeypatch)


def preview(repo, monkeypatch, results=None):
    monkeypatch.setenv("GITHUB_TOKEN", "scenario-token")
    args = SimpleNamespace(root=str(repo["root"]), repo=None, apply=False, check=False, dry_run=True, results=results)
    run(repo, lambda: cmd_sync(args, repo["github"], 0))
    assert repo["status"] == 0, repo["err"]
    repo["actions"] = json.loads(repo["out"])


@when(parsers.parse('I list the features in "{directory}" in adoption order'))
def _(repo, directory):
    run(repo, lambda: main(["plan", "--features", str(repo["root"] / directory), "--json"]))


@when(parsers.parse('I run "{command}"'))
def _(repo, command):
    argv = command.split()
    assert argv[0] == "ubiq"
    run(repo, lambda: main([*argv[1:], "--root", str(repo["root"])]))


# -- outcomes ----------------------------------------------------------------------

def matches(action, row):
    return all(str(action.get(key, "")) == value for key, value in row.items() if value)


@then("the preview plans:")
def _(repo, datatable):
    for row in rows(datatable):
        assert any(matches(a, row) for a in repo["actions"]), f"{row} not in {repo['actions']}"


@then(parsers.parse('the preview plans no "{kind}" action'))
def _(repo, kind):
    assert [a for a in repo["actions"] if a["action"] == kind] == []


@then(parsers.parse('the preview plans only "{kind}" actions'))
def _(repo, kind):
    assert repo["actions"] and {a["action"] for a in repo["actions"]} == {kind}, repo["actions"]


@then(parsers.parse('the preview plans no "{kind}" action for issue {number:d}'))
def _(repo, kind, number):
    assert [a for a in repo["actions"] if a["action"] == kind and a.get("issue") == number] == []


def labels(repo, number):
    found = [a for a in repo["actions"] if a["action"] == "label" and a["issue"] == number]
    return {x for a in found for x in a["add"]}, {x for a in found for x in a["remove"]}


@then(parsers.parse('the labels of issue {number:d} change by adding "{add}" and removing "{remove}"'))
def _(repo, number, add, remove):
    assert labels(repo, number) == ({add}, {remove}), repo["actions"]


@then(parsers.parse('the labels of issue {number:d} change by adding "{add}"'))
def _(repo, number, add):
    assert labels(repo, number) == ({add}, set()), repo["actions"]


def link(repo, kind, **fields):
    found = [a for a in repo["actions"] if a["action"] == kind
             and all(a.get(key) == value for key, value in fields.items())]
    assert len(found) == 1, repo["actions"]


@then(parsers.parse("issue {number:d} gets a blocked-by link to issue {blocker:d}"))
def _(repo, number, blocker):
    link(repo, "link", issue=number, blocked_by=blocker)


@then(parsers.parse("issue {number:d} loses its blocked-by link to issue {blocker:d}"))
def _(repo, number, blocker):
    link(repo, "unlink", issue=number, blocked_by=blocker)


@then(parsers.parse("issue {number:d} becomes a sub-issue of issue {parent:d}"))
def _(repo, number, parent):
    link(repo, "link", issue=number, parent=parent)


@then(parsers.parse("issue {number:d} stops being a sub-issue of issue {parent:d}"))
def _(repo, number, parent):
    link(repo, "unlink", issue=number, parent=parent)


@then("the adoption order is:")
def _(repo, datatable):
    assert repo["status"] == 0, repo["out"]
    assert [f["name"] for f in json.loads(repo["out"])["features"]] == [row[0] for row in datatable]


@then(parsers.parse('the order fails with "{message}"'))
def _(repo, message):
    assert repo["status"] == 1
    assert json.loads(repo["out"]) == {"error": message}


@then(parsers.parse('the new issue for step "{step}" says:'))
def _(repo, step, docstring):
    [create] = [a for a in repo["actions"] if a["action"] == "create" and a.get("step") == step]
    for line in docstring.splitlines():
        assert line in create["body"], create["body"]


@then(parsers.parse("it reports on stderr:"))
def _(repo, docstring):
    assert docstring in repo["err"], repo["err"]


@then("it prints these lines in order:")
def _(repo, datatable):
    lines = [row[0] for row in datatable]
    printed = [line for line in repo["out"].splitlines() if line.strip() in lines]
    assert [line.strip() for line in printed] == lines, repo["out"]


@then("it fails with:")
def _(repo, datatable):
    assert repo["status"] == 1, repo["out"] + repo["err"]
    found = {(d["code"], d["file"]) for d in json.loads(repo["out"])["diagnostics"]}
    for row in rows(datatable):
        assert (row["code"], row["file"]) in found, found


@then(parsers.parse('it warns with "{text}" in:'))
def _(repo, text, datatable):
    found = [d for d in json.loads(repo["out"])["diagnostics"] if d["severity"] == "warning"]
    for row in rows(datatable):
        assert any(d["code"] == row["code"] and d["file"] == row["file"] and text in d["message"]
                   for d in found), found


# -- scenario proof -----------------------------------------------------------------

PROOF_SHA = "a" * 40


@when("I preview the sync with these scenario results:")
def _(repo, monkeypatch, datatable):
    monkeypatch.setenv("GITHUB_SHA", PROOF_SHA)
    report = [{"feature": row["feature"], "line": int(row["line"]), "outcome": row["outcome"]}
              for row in rows(datatable)]
    write(repo, "results.json", json.dumps({"version": 1, "results": report}))
    preview(repo, monkeypatch, str(repo["root"] / "results.json"))


@then("the feature close comment names the commit and tagged scenarios")
def _(repo):
    [close] = [action for action in repo["actions"] if action["action"] == "close"]
    assert all(text in close["comment"] for text in (PROOF_SHA, "@demo", "features/demo.feature"))


@then("the regression issue refers to the feature and its tagged scenarios")
def _(repo):
    [create] = [action for action in repo["actions"] if action["action"] == "create"]
    assert create["feature"] == "demo" and create["title"].startswith("Regression: ")
    assert "@demo" in create["body"] and "features/demo.feature" in create["body"]


# -- typed Mermaid blocks ------------------------------------------------------------


@given("a tracking record with two requirements and a separate parent")
def _(repo):
    from test_tracking import GOOD
    from test_tracking import repo as tracking_repo

    root = repo["root"]
    tracking_repo(root, GOOD.replace("criteria:", "part_of: parent\ncriteria:"),
                  features=("alpha", "beta", "parent"))
    for name, priority in (("alpha", "P1"), ("beta", "P3")):
        write(repo, f"f/{name}.md", f"---\nname: {name}\npriority: {priority}\n---\n")


def requires_graph(repo):
    run(repo, lambda: main(["graph", "--kind", "requires", "--format", "mermaid",
                            "--root", str(repo["root"])]))
    assert repo["status"] == 0, repo["err"]
    return repo["out"]


@when("I publish the requires graph in a marked block")
def _(repo):
    generated = requires_graph(repo)
    repo["published"] = generated
    with (repo["root"] / "g/work.md").open("a") as record:
        record.write(f"\n<!-- ubiq:graph kind=requires -->\n```mermaid\n{generated}```\n<!-- /ubiq:graph -->\n")


@then("the block contains exactly the two dependency arrows")
def _(repo):
    arrows = [line.strip() for line in repo["published"].splitlines() if "-->" in line]
    assert arrows == ["work --> alpha", "work --> beta"]


@then("the checker accepts the published block")
def _(repo):
    run(repo, lambda: main(["check", "--json", "--root", str(repo["root"])]))
    assert repo["status"] == 0, repo["out"]
    assert not [d for d in json.loads(repo["out"])["diagnostics"] if d["code"] == "W009"]


@when("the record adds its parent as a third requirement")
def _(repo):
    path = repo["root"] / "g/work.md"
    path.write_text(path.read_text().replace("[alpha, beta]", "[alpha, beta, parent]"))


@then("a second generation gives identical output")
def _(repo):
    assert requires_graph(repo) == repo["published"]


@then("the dependency nodes have their declared priority classes")
def _(repo):
    classes = [line.strip() for line in repo["published"].splitlines() if line.strip().startswith("class ")]
    assert classes == ["class alpha priorityP1", "class beta priorityP3"]


@given("the frontmatter tracking pilot repository")
def _(repo):
    repo["root"] = PLANS.parents[1]


@then("the pilot plan contains a current requires block")
def _(repo):
    from ubiq.mermaid import GRAPH

    plan = PLANS / "frontmatter-tracking.md"
    assert any(block.attrs.get("kind") == "requires" for block in GRAPH.parse(plan.read_text()))
    diagnostics = json.loads(repo["out"])["diagnostics"]
    assert not [d for d in diagnostics if d["code"] == "W009" and d["file"] == str(plan.relative_to(repo["root"]))]
