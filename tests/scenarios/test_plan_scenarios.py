"""Step definitions for the plan scenarios in docs/plans/**/*.feature.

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
from ubiq.tracking.sync import cmd_sync

PLANS = Path(__file__).resolve().parents[2] / "docs" / "plans"
scenarios(*sorted(str(p) for p in PLANS.rglob("*.feature")))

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
    for name in ("plan.yaml", "tracking.yaml", "primitives.yaml"):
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


@given(parsers.parse('pull request {number:d} from "{head}" into "{base}" is open'))
def _(repo, number, head, base):
    repo["github"].open_pulls.append({
        "number": number, "body": "",
        "head": {"ref": head, "repo": {"full_name": REPO}},
        "base": {"ref": base, "repo": {"full_name": REPO, "default_branch": "main"}}})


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
    run(repo, lambda: main(["adoption", "--plan", "--features", str(repo["root"] / directory), "--json"]))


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

    plan = PLANS / "done" / "frontmatter-tracking.md"
    assert any(block.attrs.get("kind") == "requires" for block in GRAPH.parse(plan.read_text()))
    diagnostics = json.loads(repo["out"])["diagnostics"]
    assert not [d for d in diagnostics if d["code"] == "W009" and d["file"] == str(plan.relative_to(repo["root"]))]


# -- workflow records --------------------------------------------------------------

WORKFLOW_CONFIG = """\
glossary:
  - {glob: "features/*.md", term_field: name, ns: feature}
  - {glob: "plans/*.md", term_field: name, ns: plan}
docs: ["features/*.md", "docs/*.md"]
catalogs:
  - file: .ubiq/catalogs/workflows.json
    items: "workflows[*].file"
    term: path
    cover: [".github/workflows/*.yml"]
schemas:
  - schema: .ubiq/schemas/workflow-catalog.yaml
    files: [".ubiq/catalogs/workflows.json"]
  - schema: .ubiq/schemas/vendor/github-workflow.json
    files: [".github/workflows/*.yml"]
"""
WORKFLOW = "on: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo ci\n"
CATALOG = """\
{
  "workflows": [
    {
      "file": ".github/workflows/ci.yml",
      "purpose": "Run the checks.",
      "implements": ["sync"]
    }
  ]
}
"""


@given("a repository that catalogs its GitHub workflows")
def _(repo):
    write(repo, "ubiq.yaml", WORKFLOW_CONFIG)
    for path in ("workflow-catalog.yaml", "primitives.yaml", "vendor/github-workflow.json"):
        write(repo, f".ubiq/schemas/{path}", (SCHEMAS / path).read_text())
    for name in ("sync", "other"):
        write(repo, f"features/{name}.md", f"---\nname: {name}\n---\n\nThe {name} feature.\n")
    write(repo, "plans/roadmap.md", "---\nname: roadmap\n---\n\nThe roadmap plan.\n")
    write(repo, ".github/workflows/ci.yml", WORKFLOW)
    write(repo, ".ubiq/catalogs/workflows.json", CATALOG)


def diagnostics(repo):
    return json.loads(repo["out"])["diagnostics"]


@then(parsers.parse('a diagnostic names "{text}"'))
def _(repo, text):
    assert any(text in d["message"] for d in diagnostics(repo)), repo["out"]


@then(parsers.parse('"{code}" is reported at line {line:d} of "{path}"'))
def _(repo, code, line, path):
    assert any(d["code"] == code and d["file"] == path and d["line"] == line for d in diagnostics(repo)), repo["out"]


@then(parsers.parse('each GitHub workflow, "{action}", and "{hooks}" is typed and valid'))
def _(repo, action, hooks):
    files = {f["file"]: f for f in json.loads(repo["out"])["files"]}
    names = [p.relative_to(repo["root"]).as_posix() for p in sorted(repo["root"].glob(".github/workflows/*.yml"))]
    assert names
    for name in [*names, action, hooks]:
        assert files[name]["classification"] == "typed" and files[name]["conformance"] == "valid", name


@when(parsers.parse('I publish the workflow diagram in "{path}"'))
def _(repo, path):
    run(repo, lambda: main(["diagram", "workflows", "--root", str(repo["root"])]))
    assert repo["status"] == 0, repo["err"]
    write(repo, path, f"<!-- ubiq:graph view=workflows -->\n```mermaid\n{repo['out']}```\n<!-- /ubiq:graph -->\n")


@then("the checker accepts the published workflow diagram")
def _(repo):
    run(repo, lambda: main(["check", "--json", "--root", str(repo["root"])]))
    assert repo["status"] == 0, repo["out"]
    assert not [d for d in diagnostics(repo) if d["code"] == "W009"]


@when(parsers.parse('the catalog entry implements "{new}" instead of "{old}"'))
def _(repo, new, old):
    path = repo["root"] / ".ubiq/catalogs/workflows.json"
    path.write_text(path.read_text().replace(f'["{old}"]', f'["{new}"]'))


# -- record maps (scoped-record-maps) --------------------------------------------------

MAPS_CONFIG = """\
glossary:
  - {glob: "plans/*.md", term_field: name, ns: plan}
  - {glob: "goals/*-goal.md", term_field: name, ns: goal}
  - {glob: "features/*.md", term_field: name, ns: feature}
docs: ["**/*.md"]
sync: {repo: o/r, records: [{glob: "plans/*.md", kind: plan}]}
maps:
  plan-prerequisites:
    select: plan-steps
    owner: plan
    question: "Which {owner} steps wait on which?"
    edges: [requires]
  criterion-evidence:
    select: criterion-support
    owner: goal
    features: feature
    question: "Does {owner} meet {key}, and what supports it?"
    edges: [part_of, tracked_by, supported_by, cites]
"""

MAPPED_FILES = {
    "plans/work.md": """---
name: work
steps:
  design: {issue: 1, requires: []}
  build: {issue: 2, requires: [design], pr: 40}
  ship: {requires: [build]}
  docs: {requires: [build]}
---
# Work

<!-- ubiq:map preset=plan-prerequisites -->
<!-- /ubiq:map -->
""",
    "plans/later.md": ("---\nname: later\nsteps:\n  a: {requires: []}\n  b: {requires: [a]}\n"
                       "  c: {requires: [a, b]}\n---\n# Later\n"),
    "plans/flat.md": "---\nname: flat\nsteps:\n  x: {requires: []}\n  y: {requires: []}\n---\n# Flat\n",
    "goals/demo-goal.md": """---
name: demo-goal
criteria:
  AC1:
    issue: 3
    support:
      - {feature: login, check: {path: tests/test_login.py, anchor: "def test_login("}}
  AC2: {issue: 4}
---
# Demo goal

<!-- ubiq:map preset=criterion-evidence key=AC1 -->
<!-- /ubiq:map -->
""",
    "features/login.md": "---\nname: login\n---\n# Login\n",
    "tests/test_login.py": "def test_login():\n    pass\n",
}
MANAGED = re.compile(r"<!-- ubiq:map .*?<!-- /ubiq:map -->", re.DOTALL)


def snapshot(root):
    return {path.relative_to(root).as_posix(): path.read_text() for path in sorted(root.rglob("*"))
            if path.is_file() and ".git" not in path.parts}


def run_maps(repo, *args):
    run(repo, lambda: main(["maps", "--root", str(repo["root"]), *args]))


@given("the configured record-type presets")
def _(repo):
    write(repo, "ubiq.yaml", MAPS_CONFIG)
    for path, text in MAPPED_FILES.items():
        write(repo, path, text)


@given("current maps")
def _(repo):
    write(repo, "ubiq.yaml", MAPS_CONFIG)
    for path, text in MAPPED_FILES.items():
        write(repo, path, text)
    run_maps(repo, "--write")
    assert repo["status"] == 0, repo["out"] + repo["err"]


@when("I preview map generation")
def _(repo):
    run_maps(repo)


@then("it lists each eligible view with its owner, question, and destination")
def _(repo):
    for line in ("plan-prerequisites plan:work: Which work steps wait on which? -> plans/work.md",
                 "plan-prerequisites plan:later: Which later steps wait on which? -> plans/later.md",
                 ("criterion-evidence goal:demo goal/AC1: Does demo-goal meet AC1, and what supports it? "
                  "-> goals/demo-goal.md")):
        assert line in repo["out"], repo["out"]
    assert "prospective; add <!-- ubiq:map preset=plan-prerequisites -->" in repo["out"]


@then("a view with an empty selection is reported, not generated")
def _(repo):
    assert "plan-prerequisites plan:flat: nothing selected; not generated" in repo["out"], repo["out"]
    assert "criterion-evidence goal:demo goal: nothing selected for AC2; not generated" in repo["out"]
    run_maps(repo, "--write")
    assert "ubiq:map" not in (repo["root"] / "plans/flat.md").read_text()
    assert "AC2" not in "".join(MANAGED.findall((repo["root"] / "goals/demo-goal.md").read_text()))


@when('I run generation without "--write"')
def _(repo):
    repo["before"] = snapshot(repo["root"])
    run_maps(repo)


@then("nothing is written")
def _(repo):
    assert repo["status"] == 1 and "+++ b/goals/demo-goal.md" in repo["out"], repo["out"]
    assert snapshot(repo["root"]) == repo["before"]


@then('with "--write" only managed destinations change')
def _(repo):
    run_maps(repo, "--write")
    assert repo["status"] == 0, repo["out"] + repo["err"]
    after = snapshot(repo["root"])
    changed = sorted(path for path in after if after[path] != repo["before"][path])
    assert changed == ["goals/demo-goal.md", "plans/work.md"]
    assert all(MANAGED.sub("", after[path]) == MANAGED.sub("", repo["before"][path]) for path in changed)


@when("a source relationship changes")
def _(repo):
    path = repo["root"] / "plans/work.md"
    path.write_text(path.read_text().replace("ship: {requires: [build]}", "ship: {requires: [design]}"))


def map_warnings(repo):
    run(repo, lambda: main(["check", "--json", "--root", str(repo["root"])]))
    return [d for d in json.loads(repo["out"])["diagnostics"] if d["code"] == "W016"]


@then('"ubiq check" flags the map, and passes after regeneration')
def _(repo):
    [warning] = map_warnings(repo)
    assert warning["file"] == "plans/work.md" and "ubiq maps --write" in warning["message"]
    run_maps(repo, "--write")
    assert map_warnings(repo) == [] and repo["status"] == 0, repo["out"]


def clicks_and_links(text):
    """Per map block: the (label, target) of each click line, and of each list link."""
    found = []
    for block in MANAGED.findall(text):
        nodes = {m[1]: re.sub(r"#(\d+);", lambda n: chr(int(n[1])), m[2])
                 for m in re.finditer(r'^  (\w+)\["(.*)"\]$', block, re.MULTILINE)}
        clicks = sorted((nodes[m[1]], m[2]) for m in re.finditer(r'^  click (\w+) "(.*)"$', block, re.MULTILINE))
        listed = sorted((m[1].replace("\\[", "[").replace("\\]", "]"), m[2])
                        for m in re.finditer(r"^- \[(.*)\]\((.*)\)$", block, re.MULTILINE))
        found.append((clicks, listed))
    return found


@then("every node's click target in each map has the same link in the Markdown list")
def _(repo):
    blocks = [pair for path in ("plans/work.md", "goals/demo-goal.md")
              for pair in clicks_and_links((repo["root"] / path).read_text())]
    assert len(blocks) == 2
    for clicks, listed in blocks:
        assert clicks and clicks == listed


@given("a step with \"pr: 40\", a release tag that contains its merge, and one that doesn't")
def _(repo):
    import subprocess

    write(repo, "ubiq.yaml", MAPS_CONFIG)
    write(repo, "plans/work.md", MAPPED_FILES["plans/work.md"])

    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                        "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", *args],
                       cwd=repo["root"], check=True, capture_output=True)

    git("init", "-q")
    git("add", ".")
    git("commit", "-q", "-m", "chore: start")
    git("tag", "v0.1.0")
    git("checkout", "-q", "-b", "feature")
    write(repo, "build.txt", "built\n")
    git("add", ".")
    git("commit", "-q", "-m", "feat: build")
    git("checkout", "-q", "main")
    git("merge", "-q", "--no-ff", "feature", "-m", "Merge pull request #40 from o/feature")
    git("tag", "v0.2.0")


@then("the first release includes the step and the second doesn't")
def _(repo):
    run_maps(repo, "--release", "v0.2.0")
    assert repo["out"].splitlines() == ["work/build (pr #40): included in v0.2.0"], repo["out"] + repo["err"]
    run_maps(repo, "--release", "v0.1.0")
    assert repo["out"].splitlines() == ["work/build (pr #40): not included in v0.1.0"], repo["out"]


@then('a release tag that does not exist is an error, not "unknown"')
def _(repo):
    run_maps(repo, "--release", "v9.9.9")
    assert repo["status"] == 1 and repo["out"] == "", repo["out"]
    assert "no tag named 'v9.9.9'" in repo["err"], repo["err"]


@given("the two pilot views from #220")
def _(repo):
    from test_dogfood_diagrams import _copy_pilot

    _copy_pilot(PLANS.parents[1], repo["root"])
    run_maps(repo)
    out = repo["out"]
    assert repo["status"] == 0, out + repo["err"]
    assert "no-code-dogfood.md (" in out and "goal/AC6:" in out and "prospective" not in out, out
    assert out.count(", current)") >= 2, out


PILOT_GOAL = "docs/goals/no-code-spec-goal.md"
PILOT_PLAN = "docs/plans/no-code-dogfood.md"


@when("a node's canonical target changes and I regenerate")
def _(repo):
    root = repo["root"]
    moved = root / "src/ubiq/features/renamed/planning-feature.md"
    moved.parent.mkdir()
    (root / "src/ubiq/features/feature-planning.md").rename(moved)
    config = root / "ubiq.yaml"
    config.write_text(config.read_text().replace("src/ubiq/features/*.md", "src/ubiq/features/**/*.md"))
    run_maps(repo, "--write")
    assert repo["status"] == 0, repo["out"] + repo["err"]


@then("the Mermaid click target and the Markdown link both change")
def _(repo):
    text = (repo["root"] / PILOT_GOAL).read_text()
    target = "../../src/ubiq/features/renamed/planning-feature.md"
    assert f'click feature_1 "{target}"' in text and f"- [feature-planning]({target})" in text
    assert "features/feature-planning.md" not in text


@then("two paths to the same record produce one node")
def _(repo):
    goal = "".join(block for block in MANAGED.findall((repo["root"] / PILOT_GOAL).read_text())
                   if "meet AC6," in block)
    # AC6 cites feature-planning twice, once per check: one feature node, two check nodes.
    assert re.findall(r'^  (feature_\d+)\[', goal, re.MULTILINE) == ["feature_1"]
    assert len(re.findall(r'^  (check_\d+)\[', goal, re.MULTILINE)) == 2
    plan = "".join(MANAGED.findall((repo["root"] / PILOT_PLAN).read_text()))
    # Several steps require frontmatter-tracking/feature-records: one node for the step.
    externals = re.findall(r'^  ext_\d+\["(.*)"\]$', plan, re.MULTILINE)
    assert "frontmatter-tracking/feature-records" in externals and len(externals) == len(set(externals))


@then("a repeat generation is byte-for-byte identical")
def _(repo):
    before = {path: (repo["root"] / path).read_bytes() for path in (PILOT_GOAL, PILOT_PLAN)}
    run_maps(repo, "--write")
    assert repo["status"] == 0 and "updated:" not in repo["out"], repo["out"]
    assert {path: (repo["root"] / path).read_bytes() for path in before} == before


# -- candidate scope review ----------------------------------------------------------

SCOPE_CONFIG = """glossary:
  - {glob: "skills/*/SKILL.md", term_field: name, ns: skill}
docs: ["**/*.md"]
ref_fields: [uses]
edges:
  install: ["skills/*/SKILL.md"]
"""
SCOPE_STEP = ("When triage is finished, label the issue `ready-for-agent`, assign it to the next free "
              "agent, and post the summary comment on the issue.")


def scope_skill(name, body, uses=""):
    return f"---\nname: {name}\n{uses}---\n\n{body}\n"


def scope_fixture(repo, uses=""):
    write(repo, "ubiq.yaml", SCOPE_CONFIG)
    write(repo, "skills/a/SKILL.md", scope_skill("a", SCOPE_STEP, uses))
    write(repo, "skills/b/SKILL.md", scope_skill("b", SCOPE_STEP))
    write(repo, "notes.md", "Mention `ready-for-agent` and `label-queue` here.\n")
    write(repo, "more.md", "Again `label-queue`.\n")


def scope_review(repo):
    run(repo, lambda: main(["terms", "--candidates", "--scope", "--json", "--root", str(repo["root"])]))
    assert repo["status"] == 0, repo["err"]
    return json.loads(repo["out"])


@when("I run the scope review on the fixture repository")
def _(repo):
    scope_fixture(repo)
    repo["review"] = scope_review(repo)


@then("each candidate lists its occurrences, owners, resolved meaning, and overlapping text with file and line")
def _(repo):
    by_name = {c["name"]: c for c in repo["review"]["candidates"]}
    assert sorted(by_name) == ["label-queue", "ready-for-agent"]
    step = by_name["ready-for-agent"]
    assert [(loc["file"], loc["line"], loc["owner"]) for loc in step["locations"]] == [
        ("notes.md", 1, None), ("skills/a/SKILL.md", 5, "skill:a"), ("skills/b/SKILL.md", 5, "skill:b")]
    assert step["meaning"]["status"] == "unavailable"
    [cluster] = step["overlap"]["clusters"]
    assert [(b["file"], b["line"]) for b in cluster["blocks"]] == [("skills/a/SKILL.md", 5),
                                                                  ("skills/b/SKILL.md", 5)]


@then("evidence that isn't available is marked as unavailable")
def _(repo):
    queue = next(c for c in repo["review"]["candidates"] if c["name"] == "label-queue")
    assert queue["overlap"]["status"] == "unavailable" and queue["overlap"]["reason"]
    assert queue["meaning"]["status"] == "unavailable" and queue["meaning"]["reason"]


@given("model credentials are unset")
def _(monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GITHUB_TOKEN"):
        monkeypatch.delenv(name, raising=False)


@when("I run the scope review twice")
def _(repo):
    scope_fixture(repo)
    repo["reviews"] = [scope_review(repo), scope_review(repo)]


@then("both reports are identical")
def _(repo):
    first, second = repo["reviews"]
    assert first == second and first["count"] == 2


@given("the review finds new candidates and a declared reference is broken")
def _(repo):
    scope_fixture(repo, uses="uses: [missing]\n")
    assert scope_review(repo)["count"] == 2


@then("it fails only on the broken declared reference")
def _(repo):
    assert repo["status"] == 1
    errors = [d for d in json.loads(repo["out"])["diagnostics"] if d["severity"] == "error"]
    assert [(d["code"], d["file"]) for d in errors] == [("E006", "skills/a/SKILL.md")]


@when("I generate the adoption scorecard")
def _(repo):
    root = PLANS.parents[1]
    run(repo, lambda: main(["adoption", "--json", "--root", str(root)]))
    assert repo["status"] == 0, repo["err"]
    repo["scorecard"] = json.loads(repo["out"])
    repo["scorecard_root"] = root


@then("it links to the review or says whether it ran")
def _(repo):
    [row] = [r for r in repo["scorecard"]["features"] if r["feature"] == "scope-review"]
    assert row["observations"] >= 1 and row["status"] == "observed"
    readme = (repo["scorecard_root"] / "docs/adoption.md").read_text()
    assert "[scope-review](../src/ubiq/features/scope-review.md#name) | observed | " in readme


# -- README generation ---------------------------------------------------------------

README_CONFIG = ('docs: ["**/*.md"]\n'
                 'glossary: [{glob: "skills/*/SKILL.md", term_field: name, ns: skill},'
                 ' {glob: "docs/goals/*.md", term_field: name, ns: goal}]\n')
README_START = "<!-- ubiq:readme:start -->\n"
README_END = "<!-- ubiq:readme:end -->\n"


def readme_skill(name, summary):
    return f"---\nname: {name}\nreadme: root\nsummary: {summary}\n---\nBody.\n"


def readme_fixture(repo, body, details=False):
    write(repo, "ubiq.yaml", README_CONFIG)
    write(repo, "skills/a/SKILL.md", readme_skill("a", "Fresh words."))
    write(repo, "skills/b/SKILL.md", readme_skill("b", "The B thing."))
    section = README_START + body + README_END
    if details:
        section = "<details>\n<summary>Skills</summary>\n\n" + section + "\n</details>\n"
    write(repo, "README.md", "# Demo\n\nProse before.\n\n" + section + "\nProse after.\n")


def reported(repo):
    """The (code, file, line) of each diagnostic that `ubiq check` printed."""
    root = str(repo["root"]) + "/"
    return {(m["code"], m["file"], int(m["line"])) for m in re.finditer(
        r"^(?P<file>\S+?):(?P<line>\d+): (?P<code>[EW]\d+) ", repo["out"].replace(root, ""), re.MULTILINE)}


@given("a README with prose around a managed feature section")
def _(repo):
    readme_fixture(repo, "- **a**: [Stale words.](skills/a/SKILL.md#summary)\n")


@when("I run the generator")
def _(repo):
    repo["before"] = snapshot(repo["root"])
    run_maps(repo)


@then("it prints a diff and writes nothing")
def _(repo):
    assert "+- **b**: [The B thing.](skills/b/SKILL.md#summary)" in repo["out"]
    assert "+- **a**: [Fresh words.](skills/a/SKILL.md#summary)" in repo["out"]
    assert snapshot(repo["root"]) == repo["before"]


@then('with "--write" only the text between the markers changes')
def _(repo):
    run_maps(repo, "--write")
    before = repo["before"]["README.md"]
    after = (repo["root"] / "README.md").read_text()
    head, _, rest = before.partition(README_START)
    _, _, tail = rest.partition(README_END)
    assert after.startswith(head + README_START) and after.endswith(README_END + tail)
    assert after != before and "[Fresh words.]" in after and "- **b**" in after
    assert {k: v for k, v in snapshot(repo["root"]).items() if k != "README.md"} == {
        k: v for k, v in repo["before"].items() if k != "README.md"}


@given(parsers.parse('the managed section inside a "<details>" block with a missing member and a stale value'))
def _(repo):
    readme_fixture(repo, "- **a**: [Stale words.](skills/a/SKILL.md#summary)\n", details=True)


@then("it reports both with their source locations")
def _(repo):
    assert repo["status"] == 1, repo["out"]
    assert {("E013", "README.md", 9), ("E015", "skills/b/SKILL.md", 3)} <= reported(repo)


@given("a stale field link in README prose outside the markers")
def _(repo):
    readme_fixture(repo, "- **a**: [Fresh words.](skills/a/SKILL.md#summary)\n"
                         "- **b**: [The B thing.](skills/b/SKILL.md#summary)\n")
    text = (repo["root"] / "README.md").read_text()
    write(repo, "README.md", text + "\nSee [old words](skills/a/SKILL.md#summary).\n")


@then("it reports the link")
def _(repo):
    assert repo["status"] == 1, repo["out"]
    assert [item for item in reported(repo) if item[0] == "E013"] == [("E013", "README.md", 12)]


@given(parsers.parse('a README link to a goal record and its "{label}"'))
def _(repo, label):
    goal = "---\nname: {name}\ncriteria:\n  {label}:\n    text: One.\n    assessed_in: {{goal: {other}, criterion: {label}}}\n---\n# Goal\n"
    schema = {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "properties": {
        "name": {"type": "string"},
        "criteria": {"type": "object", "patternProperties": {"^AC[1-9][0-9]*$": {"type": "object", "properties": {
            "assessed_in": {"type": "object", "properties": {
                "goal": {"type": "string", "x-ubiq-ref": {"ns": "goal", "edge": "assessed_in"}},
                "criterion": {"type": "string"}}}}}}}}}
    write(repo, "ubiq.yaml", README_CONFIG + 'schemas:\n  - schema: goal.json\n    files: ["docs/goals/*.md"]\n'
                                              "    format: frontmatter\n")
    write(repo, "goal.json", json.dumps(schema))
    write(repo, "docs/goals/a.md", goal.format(name="a", other="b", label=label))
    write(repo, "docs/goals/b.md", goal.format(name="b", other="a", label=label))
    write(repo, "README.md", f"A claim: [it works](docs/goals/a.md#{label}).\n")


@then("the link resolves")
def _(repo):
    assert not [item for item in reported(repo) if item[0] == "E013"], repo["out"]


@then("a reference cycle between criteria is reported, not followed")
def _(repo):
    assert [item for item in reported(repo) if item[0] == "E014"] == [("E014", "docs/goals/a.md", 6)]
    assert "assessed_in cycle: a/AC6 (a.md:6) -> b/AC6 (b.md:6) -> a/AC6" in repo["out"]


@given(parsers.parse('the README after one "{flag}"'))
def _(repo, flag):
    readme_fixture(repo, "- **a**: [Stale words.](skills/a/SKILL.md#summary)\n")
    run_maps(repo, flag)
    assert repo["status"] == 0 and "updated: README.md" in repo["out"]


@when("I run the generator again")
def _(repo):
    run_maps(repo)


@then("it reports no changes")
def _(repo):
    assert repo["status"] == 0 and repo["out"] == ""
