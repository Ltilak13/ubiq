"""`ubiq claim PLAN STEP`: claim a ready plan step by creating the branch `claim/PLAN/STEP`."""
import io
import urllib.error
from types import SimpleNamespace

from test_plan_records import plan_text, sync_repo

from ubiq.cli import main
from ubiq.tracking.claim import cmd_claim

REVIEW = "    status: done\n    review: {by: me, note: ok, at: " + "a" * 40 + ", date: 2026-01-01}\n"
API = "https://api.github.com/repos/o/r"
OPEN = ("GET", f"{API}/pulls?state=open&per_page=100&page=1")
TRUNK = ("GET", f"{API}/git/ref/heads/main")
COMMIT = ("GET", f"{API}/git/commits/c0")
NEW_COMMIT = ("POST", f"{API}/git/commits")
NEW_REF = ("POST", f"{API}/git/refs")
COMPARE = ("GET", f"{API}/compare/main...claim/demo/e")

DEMO = plan_text("demo", 1, (
    "  a:\n    issue: 11\n    requires: []\n" + REVIEW
    + "  b:\n    issue: 12\n    requires: [a]\n    pr: 5\n"
    + "  e:\n    requires: [a]\n"
    + "  f:\n    requires: [e]\n"))


class Transport:
    """Answers GitHub calls from a dict keyed by (method, url); a value that is an exception is raised."""

    def __init__(self, answers=None):
        self.calls, self.answers = [], answers or {}

    def __call__(self, method, url, token, payload=None):
        self.calls.append((method, url, payload))
        answer = self.answers.get((method, url), {})
        if isinstance(answer, Exception):
            raise answer
        return answer

    def writes(self):
        return [(m, u, p) for m, u, p in self.calls if m != "GET"]


def refusal(code):
    return urllib.error.HTTPError(NEW_REF[1], code, "Reference already exists", {}, io.BytesIO(b"{}"))


def repo(tmp_path):
    return sync_repo(tmp_path, ("demo", DEMO)).root


def free(extra=None):
    return {TRUNK: {"object": {"sha": "c0"}}, COMMIT: {"tree": {"sha": "t0"}},
            NEW_COMMIT: {"sha": "c1"}, NEW_REF: {"ref": "refs/heads/claim/demo/e"}, **(extra or {})}


def args(root, step="e", **extra):
    return SimpleNamespace(**{"root": str(root), "repo": None, "plan": "demo", "step": step,
                              "session": "s-1", **extra})


def test_a_ready_step_is_claimed_by_a_branch_that_starts_with_one_empty_commit(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    transport = Transport(free())
    assert cmd_claim(args(repo(tmp_path)), transport) == 0
    commit, ref = transport.writes()
    assert commit[1:2] == (NEW_COMMIT[1],)
    assert commit[2]["tree"] == "t0" and commit[2]["parents"] == ["c0"]
    assert "demo/e" in commit[2]["message"] and "s-1" in commit[2]["message"]
    assert ref == ("POST", NEW_REF[1], {"ref": "refs/heads/claim/demo/e", "sha": "c1"})
    assert "claim/demo/e" in capsys.readouterr().out


def test_a_claim_that_exists_fails_and_names_the_holder(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    held = {"commits": [{"commit": {"message": "claim demo/e\n\nClaim-Session: s-9"}}]}
    transport = Transport(free({NEW_REF: refusal(422), COMPARE: held}))
    assert cmd_claim(args(repo(tmp_path)), transport) == 1
    err = capsys.readouterr().err
    assert "claim/demo/e" in err and "s-9" in err


def test_a_refusal_other_than_an_existing_branch_is_not_reported_as_a_holder(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    assert cmd_claim(args(repo(tmp_path)), Transport(free({NEW_REF: refusal(403)}))) == 2
    assert "held" not in capsys.readouterr().err


def test_a_422_that_is_not_from_creating_the_branch_is_not_a_holder(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    transport = Transport(free({NEW_COMMIT: refusal(422)}))
    assert cmd_claim(args(repo(tmp_path)), transport) == 2
    err = capsys.readouterr().err
    assert "held" not in err and "cannot create" in err
    assert NEW_REF not in [(m, u) for m, u, _ in transport.calls]


def test_a_step_that_is_not_ready_is_not_claimed_and_nothing_is_written(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    root = repo(tmp_path)
    for step, why in (("f", "not ready"), ("a", "not ready")):  # f waits on e; a is proved
        transport = Transport(free())
        assert cmd_claim(args(root, step), transport) == 1
        assert why in capsys.readouterr().err
        assert transport.writes() == []


def test_a_step_that_an_open_pull_request_covers_is_not_claimed(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    pull = {"base": {"ref": "main", "repo": {"default_branch": "main"}}, "body": "", "created_at": "",
            "number": 5, "head": {"ref": "b-work"}}
    transport = Transport(free({OPEN: [pull]}))
    assert cmd_claim(args(repo(tmp_path), "b"), transport) == 1
    assert "pull request #5" in capsys.readouterr().err
    assert transport.writes() == []


def test_a_step_that_already_landed_is_not_claimed(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    closed = ("GET", f"{API}/pulls?state=closed&sort=updated&direction=desc&per_page=100&page=1")
    pull = {"base": {"ref": "main", "repo": {"default_branch": "main"}}, "body": "", "created_at": "",
            "number": 8, "head": {"ref": "demo-e", "sha": "x"}, "merged_at": "2026-01-02T00:00:00Z"}
    transport = Transport(free({closed: [{**pull, "head": {"ref": "claim/demo/e", "sha": "x"}}]}))
    assert cmd_claim(args(repo(tmp_path)), transport) == 1
    assert "landed" in capsys.readouterr().err and transport.writes() == []


def test_without_a_token_nothing_is_claimed(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    transport = Transport(free())
    assert cmd_claim(args(repo(tmp_path)), transport) == 2
    assert "GITHUB_TOKEN" in capsys.readouterr().err and transport.calls == []


def test_an_unknown_plan_or_step_is_named(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    root = repo(tmp_path)
    assert cmd_claim(args(root, "nope"), Transport(free())) == 2
    assert "no step" in capsys.readouterr().err
    assert cmd_claim(args(root, plan="nope"), Transport(free())) == 2
    assert "no plan" in capsys.readouterr().err


def test_the_command_is_on_the_command_line(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert main(["claim", "--root", str(repo(tmp_path)), "demo", "e", "--session", "s-1"]) == 2
    assert "GITHUB_TOKEN" in capsys.readouterr().err
