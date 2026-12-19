"""Landed plan steps that name no pr: W019, `--record-prs`, `restarted-step`, and `ubiq next`."""
import json
import subprocess
from types import SimpleNamespace

import pytest
from test_plan_records import plan_text, sync_repo
from test_sync import Fake

from ubiq.tracking.landed import covers, set_plan_issue, set_step_pr, step_line
from ubiq.tracking.ready import cmd_next
from ubiq.tracking.sync import (
    Desired,
    Snapshot,
    cmd_sync,
    drift,
    plan,
    unrecorded_pr_diagnostics,
)

REVIEW = "    status: done\n    review: {by: me, note: ok, at: " + "a" * 40 + ", date: 2026-01-01}\n"
CLOSED = "https://api.github.com/repos/o/r/pulls?state=closed&sort=updated&direction=desc&per_page=100&page=1"
OPEN = "https://api.github.com/repos/o/r/pulls?state=open&per_page=100&page=1"
REPO = {"full_name": "o/r", "default_branch": "main"}

STEPS = ("  reviewed:\n    requires: []\n" + REVIEW
         + "  closed:\n    issue: 12\n    requires: []\n"
         + "  recorded:\n    issue: 13\n    requires: []\n    pr: 4\n"
         + "  open:\n    issue: 14\n    requires: []\n")


def merged(number, body="", head="work", base="main", merged_at="2026-01-02T00:00:00Z"):
    return {"number": number, "head": {"ref": head, "sha": "c" * 40, "repo": REPO},
            "base": {"ref": base, "repo": REPO}, "body": body, "merged_at": merged_at, "created_at": "2026-01-01"}


def committed(root):
    """Commit the repository at `root` and return the commit, for `git blame`."""
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run([*git, "add", "."], cwd=root, check=True)
    subprocess.run([*git, "commit", "-qm", "plan"], cwd=root, check=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True,
                          check=True).stdout.strip()


def test_set_step_pr_adds_the_field_as_the_last_one_of_the_step():
    text = plan_text("p", 1, "  a:\n    requires: []\n    checks:\n      - t.py::x\n\n  b:\n    requires: [a]\n")
    out = set_step_pr(text, "a", [7])
    assert "      - t.py::x\n    pr: 7\n\n  b:" in out
    assert "    requires: [a]\n    pr: [3, 9]\n---" in set_step_pr(text, "b", [3, 9])
    assert step_line(text, "b") == 12
    with pytest.raises(ValueError):
        set_step_pr(out, "a", [8])  # already has a pr
    with pytest.raises(ValueError):
        set_step_pr(text, "missing", [8])


def test_w019_reports_a_proved_step_and_one_whose_issue_closed_that_name_no_pr(tmp_path):
    root = sync_repo(tmp_path, ("p", plan_text("p", 1, STEPS)),
                     ("q", plan_text("q", 2, STEPS).replace("status: active", "status: proposed"))).root
    fake = Fake({("GET", "/12"): {"number": 12, "state": "closed"}, ("GET", "/14"): {"number": 14, "state": "open"}})
    found = unrecorded_pr_diagnostics(root, None, True, fake)
    assert [(d.code, d.file.name, d.line) for d in found] == [("W019", "p.md", 7), ("W019", "p.md", 11)]
    assert "step reviewed landed (its proof passed)" in found[0].message
    assert "step closed landed (its issue #12 is closed)" in found[1].message
    assert {c[1] for c in fake.calls} == {"/12", "/14"}  # a step with a pr is not read
    assert [d.line for d in unrecorded_pr_diagnostics(root, None, False)] == [7]


def test_record_prs_writes_the_merged_pull_request_that_closed_the_steps_issue(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    root = sync_repo(tmp_path, ("p", plan_text("p", 1, STEPS))).root
    fake = Fake({("GET", "?state=all&per_page=100&page=1"): [
        {"number": 12, "state": "closed", "body": ""}, {"number": 14, "state": "open", "body": ""}],
        ("GET", CLOSED): [merged(31, "Closes #12"), merged(32, "Refs #14"), merged(33, "Closes #12", merged_at=None)]})
    args = SimpleNamespace(root=str(root), repo=None, apply=False, check=False, record_prs=True, results=None)
    assert cmd_sync(args, fake, 0) == 0
    out = json.loads(capsys.readouterr().out)
    assert [(e["step"], e["pr"]) for e in out["recorded"]] == [("closed", [31])]
    assert [e["step"] for e in out["unmatched"]] == ["reviewed"]  # proved, but no pull request covers it
    text = (root / "plans/p.md").read_text()
    assert "  closed:\n    issue: 12\n    requires: []\n    pr: 31\n" in text
    assert "  open:\n    issue: 14\n    requires: []\n---" in text  # not landed: its issue is open, no proof


def test_record_prs_falls_back_to_the_pull_request_that_cited_the_steps_tests(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    root = sync_repo(tmp_path, ("p", plan_text("p", 1, "  a:\n    requires: []\n" + REVIEW))).root
    sha = committed(root)
    pulls = f"https://api.github.com/repos/o/r/commits/{sha}/pulls"
    files = "https://api.github.com/repos/o/r/pulls/{}/files?per_page=100&page=1"
    # A stack merged upward: both layers hold the commit, but only #41's own diff adds the step's proof.
    fake = Fake({("GET", pulls): [{"number": 41, "merged_at": "2"}, {"number": 40, "merged_at": "3"},
                                  {"number": 39, "merged_at": None}],
                 ("GET", files.format(41)): [{"filename": "plans/p.md", "patch": "@@ -1 +1,2 @@\n+    status: done\n"}],
                 ("GET", files.format(40)): [{"filename": "plans/p.md", "patch": "@@ -1 +1,2 @@\n+  b:\n"}]})
    args = SimpleNamespace(root=str(root), repo=None, apply=False, check=False, record_prs=True, results=None)
    assert cmd_sync(args, fake, 0) == 0
    assert [e["pr"] for e in json.loads(capsys.readouterr().out)["recorded"]] == [[41]]
    assert "    pr: 41\n---" in (root / "plans/p.md").read_text()


def test_a_sync_reads_whether_a_stacked_pull_request_reached_the_trunk_only_when_that_decides_something(
        tmp_path, capsys, monkeypatch):
    """Each compare read answers whether one merged stacked pull request reached the trunk. A sync makes it for
    a pull request that closes an open issue, one whose base landed, and one that covers a landed step which an
    open pull request works on; `--record-prs` makes it for those that cover an unrecorded step."""
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    root = sync_repo(tmp_path, ("p", plan_text("p", 1, STEPS))).root
    compare = "https://api.github.com/repos/o/r/compare/main..."

    def stacked(number, body, base="stack"):
        pull = merged(number, body, head=f"h{number}", base=base)
        return {**pull, "head": {**pull["head"], "sha": f"sha{number}"}}

    def sync(opened=(), **given):
        fake = Fake({("GET", "?state=all&per_page=100&page=1"): [
            {"number": 1, "state": "open", "body": ""}, {"number": 12, "state": "closed", "body": ""},
            {"number": 13, "state": "closed", "body": ""}, {"number": 14, "state": "open", "body": ""}],
            ("GET", OPEN): list(opened),
            ("GET", CLOSED): [merged(30, head="landed"), stacked(31, "Closes #12"), stacked(32, "Closes #14"),
                              stacked(33, "", base="landed"), stacked(34, "Closes #13")],
            **{("GET", f"{compare}sha{n}"): {"status": "behind"} for n in (31, 32, 34)},
            ("GET", f"{compare}sha33"): {"status": "diverged"}})
        args = SimpleNamespace(root=str(root), repo=None, apply=False, check=False, record_prs=False, results=None)
        status = cmd_sync(SimpleNamespace(**{**vars(args), **given}), fake, 0)
        return status, json.loads(capsys.readouterr().out), [
            int(url.removeprefix(f"{compare}sha")) for _, url, *_ in fake.calls if url.startswith(compare)]

    def findings(found):
        return [(a["action"], a["pr"]) for a in found if a["action"] in ("pr-landed", "stranded")]

    # #31 and #34 closed issues that are closed, on a base that did not land: nothing reads their answer.
    for given in ({"check": True}, {}):
        _, found, compared = sync(**given)
        assert findings(found) == [("pr-landed", 32), ("stranded", 33)]
        assert compared == [32, 33]
    # An open pull request that works on the landed step `closed` makes #31, which covers it, decide a finding.
    again = {"number": 50, "head": {"ref": "issue-12-again", "sha": "s", "repo": REPO}, "base": {"ref": "main", "repo": REPO},
             "body": ""}
    _, found, compared = sync([again], check=True)
    assert [(a["prs"], a["landed"]) for a in found if a["action"] == "restarted-step"] == [([50], [31])]
    assert compared == [31, 32, 33]
    # `--record-prs` reads the answer for what covers a step it would fill (`closed`, issue 12), and no other.
    status, out, compared = sync(record_prs=True)
    assert status == 0 and [(e["step"], e["pr"]) for e in out["recorded"]] == [("closed", [31])]
    assert compared == [31]


def step(prs=(), branch=""):
    return Desired(kind="plan-step", ident={"plan": "p", "step": "s"}, marker="ubiq-plan: p s", title="t", body="b",
                   state="open", listed=(21,), prs=tuple(prs), branch=branch)


def landed_pull(number, **fields):
    return {"number": number, "head": f"h{number}", "base": "main", "merged": True, "trunk": True,
            "merged_at": "2026-01-02", "closes": (), **fields}


def restarted(pulls, closed, prs=(), state="closed"):
    issue = {"number": 21, "state": state, "body": "<!-- ubiq-plan: p s -->", "user": {"login": "github-actions[bot]"}}
    return [a for a in plan([step(prs)], Snapshot([issue], pulls, closed_pulls=closed)) if a["action"] == "restarted-step"]


def test_an_open_pull_request_on_a_landed_step_whose_merged_pull_request_is_unlisted_is_drift():
    [found] = restarted([{"number": 50, "head": "x", "base": "main", "closes": (), "refs": (21,)}],
                        [landed_pull(31, closes=(21,))])
    assert (found["prs"], found["landed"]) == ([50], [31])
    assert drift([found]) == [found]
    # The step's pr listing the open pull request is still a restart; listing the merged one answers it.
    assert restarted([{"number": 50, "head": "x", "base": "main", "closes": ()}], [landed_pull(31, closes=(21,))],
                     prs=[50])[0]["listed"] == [50]
    assert restarted([{"number": 50, "head": "x", "base": "main", "closes": ()}], [landed_pull(31, closes=(21,))],
                     prs=[31, 50]) == []
    # A step still in progress (its issue open, no proof) lands across pull requests: quiet.
    assert restarted([{"number": 50, "head": "x", "base": "main", "closes": (), "refs": (21,)}],
                     [landed_pull(31, refs=(21,))], state="open") == []
    # No open pull request works on it, or the merged one did not reach the trunk: quiet.
    assert restarted([], [landed_pull(31, closes=(21,))]) == []
    assert restarted([{"number": 50, "head": "x", "base": "main", "closes": (), "refs": (21,)}],
                     [landed_pull(31, closes=(21,), trunk=False)]) == []


def test_covers_counts_the_branch_the_issue_the_marker_and_frontmatter_edits():
    assert covers({"head": "b"}, "p", "s", "b")
    assert covers({"mentions": (21,)}, "p", "s", "", [21])
    assert covers({"markers": ("ubiq-plan: p s",)}, "p", "s")
    assert covers({"steps": (("p", "s"),)}, "p", "s")
    assert not covers({"head": "b", "refs": (22,)}, "p", "s", "", [21])


def test_next_lists_a_step_whose_work_merged_as_landed_not_ready(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    root = sync_repo(tmp_path, ("p", plan_text("p", 1, STEPS))).root
    fake = Fake({("GET", OPEN): [], ("GET", CLOSED): [merged(31, "Closes #12")]})
    args = SimpleNamespace(root=str(root), repo=None, results=None, json=True)
    assert cmd_next(args, fake) == 0
    [report] = json.loads(capsys.readouterr().out)
    assert [s["step"] for s in report["ready"]] == ["recorded", "open"]
    assert report["landed"] == [{"step": "closed", "issue": 12, "merged": [31]}]


def test_record_prs_names_the_stack_layer_that_wrote_the_steps_lines(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    root = sync_repo(tmp_path, ("p", plan_text("p", 1, "  a:\n    requires: []\n" + REVIEW))).root
    sha = committed(root)
    files = "https://api.github.com/repos/o/r/pulls/{}/files?per_page=100&page=1"
    # GitHub names only the bottom of the stack (#50) for the commit; #51 and #52 merged into it.
    fake = Fake({("GET", f"https://api.github.com/repos/o/r/commits/{sha}/pulls"): [{"number": 50, "merged_at": "3"}],
                 ("GET", CLOSED): [merged(50, head="s1"), merged(51, head="s2", base="s1"),
                                   merged(52, head="s3", base="s2")],
                 ("GET", files.format(51)): [{"filename": "plans/p.md", "patch": "+  other:\n"}],
                 ("GET", files.format(52)): [{"filename": "plans/p.md", "patch": "+    status: done\n"}]})
    args = SimpleNamespace(root=str(root), repo=None, apply=False, check=False, record_prs=True, results=None)
    assert cmd_sync(args, fake, 0) == 0
    assert [e["pr"] for e in json.loads(capsys.readouterr().out)["recorded"]] == [[52]]


def test_record_prs_also_writes_the_issue_the_sync_opened_for_the_step(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    root = sync_repo(tmp_path, ("p", plan_text("p", 1, "  a:\n    requires: []\n" + REVIEW))).root
    opened = {"number": 90, "state": "closed", "body": "Step a.\n\n<!-- ubiq-plan: p a -->",
              "user": {"login": "github-actions[bot]"}}
    fake = Fake({("GET", "?state=all&per_page=100&page=1"): [opened],
                 ("GET", CLOSED): [merged(31, "Closes #90")]})
    args = SimpleNamespace(root=str(root), repo=None, apply=False, check=False, record_prs=True, results=None)
    assert cmd_sync(args, fake, 0) == 0
    assert json.loads(capsys.readouterr().out)["recorded"][0]["issue"] == 90
    assert "    issue: 90\n    pr: 31\n---" in (root / "plans/p.md").read_text()


def test_set_plan_issue_adds_the_field_after_the_status():
    text = plan_text("p", 1, "  a:\n    issue: 14\n    requires: []\n").replace("issue: 1\n", "")
    assert set_plan_issue(text, 90).startswith("---\nname: p\nstatus: active\nissue: 90\ntrunk: main\n")
    with pytest.raises(ValueError):
        set_plan_issue(set_plan_issue(text, 90), 91)  # already has an issue


def test_record_prs_writes_the_issue_the_sync_opened_for_an_active_plan(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    steps = "  a:\n    issue: 14\n    requires: []\n"
    root = sync_repo(tmp_path, ("p", plan_text("p", 1, steps).replace("issue: 1\n", "")),
                     ("q", plan_text("q", 1, steps).replace("issue: 1\n", "").replace("active", "proposed"))).root
    bot = {"login": "github-actions[bot]"}
    fake = Fake({("GET", "?state=all&per_page=100&page=1"): [
        {"number": 90, "state": "open", "body": "Plan p.\n\n<!-- ubiq-plan: p -->", "user": bot},
        {"number": 91, "state": "open", "body": "Plan q.\n\n<!-- ubiq-plan: q -->", "user": bot},
        {"number": 14, "state": "open", "body": ""}]})
    args = SimpleNamespace(root=str(root), repo=None, apply=False, check=False, record_prs=True, results=None)
    assert cmd_sync(args, fake, 0) == 0
    assert json.loads(capsys.readouterr().out)["recorded"] == [
        {"plan": "p", "path": "plans/p.md", "issue": 90, "why": "the sync opened the plan's issue"}]
    assert (root / "plans/p.md").read_text().startswith("---\nname: p\nstatus: active\nissue: 90\n")
    assert "\nissue:" not in (root / "plans/q.md").read_text().split("steps:")[0]  # a proposed plan gets none


def test_record_prs_backfills_the_issue_for_a_step_that_already_names_its_pr(tmp_path, capsys, monkeypatch):
    # The pr was recorded before the sync opened the step's issue, so `unrecorded` no longer finds the step.
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    steps = "  a:\n    requires: []\n    pr: 31\n  b:\n    requires: []\n    pr: 32\n    issue: 7\n"
    root = sync_repo(tmp_path, ("p", plan_text("p", 1, steps))).root
    bot = {"login": "github-actions[bot]"}
    fake = Fake({("GET", "?state=all&per_page=100&page=1"): [
        {"number": 90, "state": "open", "body": "Step a.\n\n<!-- ubiq-plan: p a -->", "user": bot},
        {"number": 91, "state": "open", "body": "Step b.\n\n<!-- ubiq-plan: p b -->", "user": bot},
        {"number": 7, "state": "open", "body": ""}],
        ("GET", CLOSED): []})
    args = SimpleNamespace(root=str(root), repo=None, apply=False, check=False, record_prs=True, results=None)
    assert cmd_sync(args, fake, 0) == 0
    assert json.loads(capsys.readouterr().out)["recorded"] == [
        {"plan": "p", "step": "a", "path": "plans/p.md", "issue": 90, "why": "the sync opened the step's issue"}]
    text = (root / "plans/p.md").read_text()
    assert "  a:\n    requires: []\n    pr: 31\n    issue: 90\n" in text
    assert "issue: 91" not in text  # a step that names its issue keeps it


def test_set_step_issue_adds_the_field_last_and_refuses_a_second():
    from ubiq.tracking.landed import set_step_issue
    text = plan_text("p", 1, "  a:\n    requires: []\n    pr: 31\n")
    assert "    pr: 31\n    issue: 90\n---" in set_step_issue(text, "a", 90)
    with pytest.raises(ValueError):
        set_step_issue(set_step_issue(text, "a", 90), "a", 91)


# -- AC14: record-prs writes the status that the proof decides ------------------------

PASSING = "tests/test_x.py::test_passes"
FAILING = "tests/test_x.py::test_fails"


def results_with(root):
    """A results file in which PASSING passed and FAILING failed."""
    from ubiq.scenarios import RESULTS_VERSION
    path = root / "results.json"
    path.write_text(json.dumps({"version": RESULTS_VERSION, "execution_error": False, "results": [],
                                "checks": [{"test": PASSING, "outcome": "passed"},
                                           {"test": FAILING, "outcome": "failed"}]}))
    return str(path)


def test_set_status_replaces_the_top_level_status_only():
    from ubiq.tracking.landed import set_status
    text = plan_text("p", 1, "  a:\n    requires: []\n    status: done\n")
    assert set_status(text, "done") == text.replace("status: active", "status: done", 1)
    commented = text.replace("status: active", "status: active  # set by hand")
    assert set_status(commented, "done").startswith("---\nname: p\nstatus: done  # set by hand\n")
    assert "    status: done\n" in set_status(text, "done")  # the step's own status is left alone
    with pytest.raises(ValueError):
        set_status("---\nname: p\n---\n", "done")


def test_record_prs_marks_an_active_plan_done_when_every_step_is_proved(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    proved = ("  a:\n    requires: []\n" + REVIEW + "    pr: 4\n"
              + f"  b:\n    requires: []\n    checks: [{PASSING}]\n    pr: 5\n")
    unproved = proved + f"  c:\n    requires: []\n    checks: [{FAILING}]\n    pr: 6\n"
    root = sync_repo(tmp_path, ("p", plan_text("p", 1, proved)), ("q", plan_text("q", 2, unproved)),
                     ("r", plan_text("r", 3, proved).replace("status: active", "status: proposed")),
                     ("s", plan_text("s", 4, proved).replace("status: active", "status: done"))).root
    fake = Fake({("GET", "?state=all&per_page=100&page=1"): [], ("GET", CLOSED): []})
    args = SimpleNamespace(root=str(root), repo=None, apply=False, check=False, record_prs=True,
                           results=results_with(root))
    assert cmd_sync(args, fake, 0) == 0
    assert json.loads(capsys.readouterr().out)["finished"] == [
        {"plan": "p", "path": "plans/p.md", "status": "done", "why": "every step is proved"}]
    assert (root / "plans/p.md").read_text().startswith("---\nname: p\nstatus: done\n")
    assert "\nstatus: active\n" in (root / "plans/q.md").read_text()  # step c failed
    assert "\nstatus: proposed\n" in (root / "plans/r.md").read_text()  # a proposed plan is left to its note
    assert "\nstatus: done\n" in (root / "plans/s.md").read_text()  # already done: not written again


def test_record_prs_ships_a_planned_feature_whose_proof_passed(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    root = sync_repo(tmp_path, ("p", plan_text("p", 1, "  a:\n    requires: []\n    pr: 4\n"))).root
    (root / "ubiq.yaml").write_text('sync:\n  repo: o/r\n  records:\n    - {glob: "plans/*.md", kind: plan}\n'
                                    '    - {glob: "features/*.md", kind: feature}\n')
    (root / "features").mkdir()

    def feature(name, extra):
        (root / f"features/{name}.md").write_text(
            f"---\nname: {name}\nstatus: planned\nsummary: A {name}.\n{extra}---\n\nBody.\n")

    feature("passing", f"checks: [{PASSING}]\n")
    feature("failing", f"checks: [{PASSING}, {FAILING}]\n")
    feature("manual", "")  # no executable proof: a person ships it
    feature("shipped", f"checks: [{PASSING}]\n")
    (root / "features/shipped.md").write_text(
        (root / "features/shipped.md").read_text().replace("status: planned", "status: shipped"))
    fake = Fake({("GET", "?state=all&per_page=100&page=1"): [], ("GET", CLOSED): []})
    args = SimpleNamespace(root=str(root), repo=None, apply=False, check=False, record_prs=True,
                           results=results_with(root))
    assert cmd_sync(args, fake, 0) == 0
    assert json.loads(capsys.readouterr().out)["finished"] == [
        {"feature": "passing", "path": "features/passing.md", "status": "shipped", "why": "its proof passed"}]
    assert "\nstatus: shipped\n" in (root / "features/passing.md").read_text()
    assert "\nstatus: planned\n" in (root / "features/failing.md").read_text()
    assert "\nstatus: planned\n" in (root / "features/manual.md").read_text()
