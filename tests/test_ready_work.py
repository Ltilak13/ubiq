"""`ubiq next`: the open plan steps that can start, from the plan records and open pull requests."""
import json

from test_plan_records import plan_text, sync_repo
from test_sync import Fake

from ubiq.cli import main
from ubiq.tracking.ready import cmd_next

REVIEW = "    status: done\n    review: {by: me, note: ok, at: " + "a" * 40 + ", date: 2026-01-01}\n"
PULLS = ("GET", "https://api.github.com/repos/o/r/pulls?state=open&per_page=100&page=1")

DEMO = plan_text("demo", 1, (
    "  a:\n    issue: 11\n    requires: []\n" + REVIEW
    + "  b:\n    issue: 12\n    requires: [a]\n    pr: 5\n"
    + "  c:\n    issue: 13\n    requires: [b]\n"
    + "  d:\n    issue: 14\n    requires: [other/x]\n    pr: 4\n"
    + "  e:\n    requires: [a]\n    branch: feat-e\n"
    + "  f:\n    requires: [other/y]\n"))
OTHER = plan_text("other", 2, "  x:\n    issue: 21\n    requires: []\n" + REVIEW + "  y:\n    requires: [x]\n"
                  ).replace("status: active", "status: proposed")


def report(root, capsys, *extra):
    assert main(["next", "--root", str(root), "--json", *extra]) == 0
    return {p["plan"]: p for p in json.loads(capsys.readouterr().out)}


def args(root, **extra):
    from types import SimpleNamespace
    return SimpleNamespace(**{"root": str(root), "repo": None, "results": None, "json": True, **extra})


def test_ready_steps_are_open_steps_whose_requires_are_all_proved(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    plans = report(sync_repo(tmp_path, ("demo", DEMO), ("other", OTHER)).root, capsys)
    assert [s["step"] for s in plans["demo"]["ready"]] == ["b", "d", "e"]
    assert [s["step"] for s in plans["other"]["ready"]] == ["y"]
    assert plans["demo"]["ready"][0]["issue"] == 12


def test_an_open_pull_request_covers_a_step_through_its_pr_or_its_branch(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    root = sync_repo(tmp_path, ("demo", DEMO), ("other", OTHER)).root
    pull = {"base": {"ref": "main", "repo": {"default_branch": "main"}}, "body": "", "created_at": ""}
    fake = Fake({PULLS: [{**pull, "number": 5, "head": {"ref": "b-work"}},
                         {**pull, "number": 7, "head": {"ref": "feat-e"}}]})
    assert cmd_next(args(root), fake) == 0
    plans = {p["plan"]: p for p in json.loads(capsys.readouterr().out)}
    covered = {s["step"]: s["covered_by"] for s in plans["demo"]["ready"]}
    assert covered == {"b": [5], "d": [], "e": [7]}  # pull request #4 of step d is not open


def test_without_github_the_coverage_comes_from_each_steps_pr(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    root = sync_repo(tmp_path, ("demo", DEMO), ("other", OTHER)).root
    assert main(["next", "--root", str(root)]) == 0
    out, err = capsys.readouterr()
    assert "b #12: unverified, not known free; pr #5 listed" in out and "e: unverified" in out
    assert "GITHUB_TOKEN" in err
    covered = {s["step"]: s["covered_by"] for s in report(root, capsys)["demo"]["ready"]}
    assert covered == {"b": [5], "d": [4], "e": []}


def test_without_github_every_ready_step_is_unverified_in_text_and_json(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    root = sync_repo(tmp_path, ("demo", DEMO), ("other", OTHER)).root
    assert main(["next", "--root", str(root)]) == 0
    out, err = capsys.readouterr()
    assert "e: unverified, not known free; pull requests not read" in out
    assert "b #12: unverified, not known free; pr #5 listed" in out
    assert "ready" not in out and "unverified" in err
    plans = report(root, capsys)
    steps = [s for p in plans.values() for s in p["ready"]]
    assert steps and {s["status"] for s in steps} == {"unverified"}


def test_a_failed_pull_request_read_leaves_the_steps_unverified(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    root = sync_repo(tmp_path, ("demo", DEMO), ("other", OTHER)).root

    def refuse(*_):
        raise OSError("offline")
    assert cmd_next(args(root), refuse) == 0
    plans = json.loads(capsys.readouterr().out)
    assert {s["status"] for p in plans for s in p["ready"]} == {"unverified"}


def test_with_the_pull_requests_read_a_ready_step_is_ready(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    root = sync_repo(tmp_path, ("demo", DEMO), ("other", OTHER)).root
    assert cmd_next(args(root), Fake({PULLS: []})) == 0
    plans = json.loads(capsys.readouterr().out)
    assert {s["status"] for p in plans for s in p["ready"]} == {"ready"}
    assert cmd_next(args(root, json=False), Fake({PULLS: []})) == 0
    assert "unverified" not in capsys.readouterr().out


def test_a_proposed_plan_lists_its_steps_that_have_no_issue(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    plans = report(sync_repo(tmp_path, ("demo", DEMO), ("other", OTHER)).root, capsys)
    assert plans["other"]["no_issue"] == ["y"]
    assert plans["demo"]["no_issue"] == []


def test_a_step_with_executable_proof_is_undecided_until_results_decide_it(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    root = sync_repo(tmp_path, ("demo", plan_text("demo", 1, (
        "  a:\n    issue: 11\n    requires: []\n    checks: [tests/test_x.py::test_a]\n"
        "  b:\n    issue: 12\n    requires: [a]\n")))).root
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_x.py").write_text("def test_a():\n    pass\n")
    [demo] = report(root, capsys).values()
    assert (demo["ready"], demo["undecided"]) == ([], ["a"])
    results = tmp_path / "results.json"
    results.write_text(json.dumps({"version": 1, "results": [],
                                   "checks": [{"test": "tests/test_x.py::test_a", "outcome": "passed"}]}))
    [demo] = report(root, capsys, "--results", str(results)).values()
    assert ([s["step"] for s in demo["ready"]], demo["undecided"]) == (["b"], [])


def test_the_report_never_fails(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    (tmp_path / "ubiq.yaml").write_text("docs: []\n")
    assert main(["next", "--root", str(tmp_path)]) == 0
    assert "no plan records" in capsys.readouterr().err
    broken = tmp_path / "broken"
    broken.mkdir()
    sync_repo(broken, ("demo", "---\nname: demo\n---\n"))
    assert main(["next", "--root", str(broken)]) == 0
    assert "cannot read the plans" in capsys.readouterr().err
    root = tmp_path / "ok"
    root.mkdir()
    sync_repo(root, ("demo", DEMO), ("other", OTHER))

    def refuse(*_):
        raise OSError("offline")
    assert cmd_next(args(root), refuse) == 0
    out, err = capsys.readouterr()
    assert "offline" in err and json.loads(out)
