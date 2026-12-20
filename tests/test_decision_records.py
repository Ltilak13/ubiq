"""Decision records: schema, supersession checks, generated index, and the comment mirror."""
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from test_sync import Fake, issue
from test_unrouted_steps import untracked_diagnostics

from ubiq.cli import main
from ubiq.config import load_config
from ubiq.decisions import (
    INDEX_END,
    INDEX_START,
    build_progress,
    index_rows,
    load_decisions,
    load_plan_steps,
)
from ubiq.index import Index
from ubiq.tracking.github import GitHub
from ubiq.tracking.sync import (
    Snapshot,
    cmd_sync,
    decision_desired,
    desired_from_config,
    drift,
    plan,
)

ROOT = Path(__file__).resolve().parents[1]
BOT = "github-actions[bot]"
DECISIONS = ROOT / "docs/decisions"


def index_block(decisions, progress=None):
    """The generated list with its markers, as `ubiq maps --write` puts it in the README."""
    return "\n".join([INDEX_START, *index_rows(decisions, DECISIONS, progress), INDEX_END])


def rec(name="alpha", question=5, status="accepted", supersedes="", rejects="", **extra):
    return {"name": name, "question": question, "status": status, "decided": "2026-11-27", "by": "Lucas",
            "options": ["a", "b"], "outcome": ["Use a."], "supersedes": supersedes, "rejects": rejects,
            "path": f"docs/decisions/0001-{name}.md", "file": DECISIONS / f"0001-{name}.md", **extra}


def comment(cid, body, login=BOT):
    return {"id": cid, "body": body, "user": {"login": login}}


def with_comments(n, comments, state="open"):
    return {**issue(n, state), "ubiq_comments": comments}


# -- the repository's own records ----------------------------------------------------

@pytest.mark.repo
def test_repository_decisions_validate_and_the_index_is_current(repo_check):
    status, report = repo_check
    assert status == 0
    assert untracked_diagnostics(report["diagnostics"]) == []
    cfg = load_config(ROOT)
    names = [d["name"] for d in load_decisions(Index(cfg))]
    assert "rule-language" in names and "feature-interactions" in names
    progress = build_progress(load_plan_steps(Index(cfg)))
    assert index_block(load_decisions(Index(cfg)), progress) in (ROOT / "docs/decisions/README.md").read_text()


@pytest.mark.repo
def test_repository_decisions_are_desired_items_with_comments():
    items = [d for d in desired_from_config(Index(load_config(ROOT))) if d.kind == "decision"]
    assert items and all(d.comment.startswith(d.comment_marker) and d.listed for d in items)


# -- ubiq check over decisions -------------------------------------------------------

SCHEMA = (ROOT / ".ubiq/schemas/decision.yaml").read_text()


def text(name, question="5", status="accepted", extra=""):
    return (f"---\nname: {name}\nquestion: {question}\nstatus: {status}\ndecided: 2026-11-27\nby: me\n"
            f"options: [a, b]\noutcome:\n  - Use a.\n{extra}---\n\nWhy.\n")


def repo(root, files, readme=True):
    (root / "schema.yaml").write_text(SCHEMA)
    (root / "primitives.yaml").write_bytes((ROOT / ".ubiq/schemas/primitives.yaml").read_bytes())
    (root / "d").mkdir()
    for name, body in files.items():
        (root / "d" / name).write_text(body)
    cfg = ('glossary:\n  - {glob: "d/[0-9]*.md", term_field: name, ns: decision}\ndocs: ["d/*.md"]\n'
           'schemas:\n  - schema: schema.yaml\n    files: ["d/[0-9]*.md"]\n    format: frontmatter\n'
           'sync:\n  repo: o/r\n  records:\n    - {glob: "d/[0-9]*.md", kind: decision}\n')
    (root / "ubiq.yaml").write_text(cfg)
    if readme:
        (root / "d/README.md").write_text("# D\n\n<!-- ubiq-decisions:start -->\n<!-- ubiq-decisions:end -->\n")
        with redirect_stdout(io.StringIO()):
            main(["maps", "--root", str(root), "--write"])


def check(root, capsys):
    """The status and diagnostics, without W018: these records share `decided`, `by`, and `options`."""
    capsys.readouterr()  # drop what an earlier `ubiq maps --write` printed
    status = main(["check", "--root", str(root), "--json"])
    return status, [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] != "W018"]


def test_supersedes_needs_a_superseded_target(tmp_path, capsys):
    repo(tmp_path, {"0001-alpha.md": text("alpha"), "0002-beta.md": text("beta", extra="supersedes: alpha\n")
                    })
    # alpha is accepted, not superseded, so the pair is inconsistent until alpha is marked.
    _status, found = check(tmp_path, capsys)
    assert [d["code"] for d in found] == ["E009"] and "not 'superseded'" in found[0]["message"]


def test_supersession_pair_passes(tmp_path, capsys):
    repo(tmp_path, {"0001-alpha.md": text("alpha", status="superseded"),
                    "0002-beta.md": text("beta", extra="supersedes: alpha\n")})
    status, found = check(tmp_path, capsys)
    assert status == 0 and found == []


@pytest.mark.parametrize("old, new", [("question: 5\n", ""), ("question: 5", "question: 0"),
                                      ("question: 5", "question: '#5'"), ("status: accepted", "status: done"),
                                      ("decided: 2026-11-27", "decided: soon")])
def test_schema_rejects_bad_decisions(tmp_path, capsys, old, new):
    repo(tmp_path, {"0001-alpha.md": text("alpha").replace(old, new)})
    status, found = check(tmp_path, capsys)
    assert status == 1 and any(d["code"] == "E009" for d in found)


def test_supersedes_must_name_a_decision(tmp_path, capsys):
    repo(tmp_path, {"0001-alpha.md": text("alpha", extra="supersedes: ghost\n")})
    status, found = check(tmp_path, capsys)
    assert status == 1 and any(d["code"] == "E006" for d in found)


def test_superseded_status_needs_a_replacement(tmp_path, capsys):
    repo(tmp_path, {"0001-alpha.md": text("alpha", status="superseded")})
    status, found = check(tmp_path, capsys)
    assert status == 1 and "no decision supersedes it" in found[0]["message"]


def test_stale_or_missing_index_fails_and_write_fixes_it(tmp_path, capsys):
    repo(tmp_path, {"0001-alpha.md": text("alpha")})
    (tmp_path / "d/0002-beta.md").write_text(text("beta", question="6"))
    status, found = check(tmp_path, capsys)
    assert status == 1 and "out of date" in found[0]["message"]
    assert main(["maps", "--root", str(tmp_path), "--write"]) == 0
    status, found = check(tmp_path, capsys)
    assert status == 0 and "[beta](0002-beta.md)" in (tmp_path / "d/README.md").read_text()
    (tmp_path / "d/README.md").write_text("# no block\n")
    status, found = check(tmp_path, capsys)
    assert status == 1 and "needs one generated decision list" in found[0]["message"]


def test_index_names_the_replacement():
    block = index_block([rec("old", status="superseded"), rec("new", supersedes="old")])
    assert "superseded by [new](0001-new.md)" in block


# -- rejection: `rejects` and its inverse `rejected by` -------------------------------

def test_rejects_must_name_a_decision(tmp_path, capsys):
    repo(tmp_path, {"0001-beta.md": text("beta", extra="rejects: ghost\n")})
    status, found = check(tmp_path, capsys)
    [d] = [d for d in found if d["code"] == "E006"]
    assert status == 1 and d["line"] == 10 and d["file"].endswith("0001-beta.md")


def test_rejects_target_must_have_status_rejected(tmp_path, capsys):
    repo(tmp_path, {"0001-alpha.md": text("alpha"), "0002-beta.md": text("beta", extra="rejects: alpha\n")})
    status, found = check(tmp_path, capsys)
    [d] = found
    assert status == 1 and d["code"] == "E009" and "not 'rejected'" in d["message"]
    assert d["file"].endswith("0002-beta.md") and d["line"] == 10


def test_a_rejected_decision_needs_an_accepted_rejecting_decision(tmp_path, capsys):
    repo(tmp_path, {"0001-alpha.md": text("alpha", status="rejected")})
    status, found = check(tmp_path, capsys)
    [d] = found
    assert status == 1 and d["code"] == "E009" and "no accepted or superseded decision rejects it" in d["message"]
    assert d["file"].endswith("0001-alpha.md") and d["line"] == 4
    # A proposed decision does not stand in for an accepted one.
    repo_dir = tmp_path / "d"
    (repo_dir / "0002-beta.md").write_text(text("beta", status="proposed", extra="rejects: alpha\n"))
    main(["maps", "--root", str(tmp_path), "--write"])
    status, found = check(tmp_path, capsys)
    assert status == 1 and any("no accepted or superseded decision rejects it" in d["message"] for d in found)


def test_rejected_decision_named_by_two_decisions_fails(tmp_path, capsys):
    repo(tmp_path, {"0001-alpha.md": text("alpha", status="rejected"),
                    "0002-beta.md": text("beta", extra="rejects: alpha\n"),
                    "0003-gamma.md": text("gamma", extra="rejects: alpha\n")})
    status, found = check(tmp_path, capsys)
    [d] = found
    assert status == 1 and d["code"] == "E009" and "more than one" in d["message"]
    assert d["file"].endswith("0001-alpha.md") and d["line"] == 4


def test_rejection_pair_passes_and_graph_edge_shows_both_sides(tmp_path, capsys):
    repo(tmp_path, {"0001-alpha.md": text("alpha", status="rejected"),
                    "0002-beta.md": text("beta", extra="rejects: alpha\n")})
    status, found = check(tmp_path, capsys)
    assert status == 0 and found == []
    assert "rejected by [beta](0002-beta.md)" in (tmp_path / "d/README.md").read_text()
    assert main(["graph", "decision:alpha", "--edge", "rejects", "--root", str(tmp_path), "--json"]) == 0
    back = json.loads(capsys.readouterr().out)
    assert back["relationship"] == "rejected by" and [r["record"] for r in back["related"]] == ["decision:beta"]
    assert main(["graph", "decision:beta", "--edge", "rejects", "--forward", "--root", str(tmp_path),
                 "--json"]) == 0
    forward = json.loads(capsys.readouterr().out)
    assert forward["relationship"] == "rejects" and [r["record"] for r in forward["related"]] == ["decision:alpha"]


def test_a_superseded_rejecter_still_rejects(tmp_path, capsys):
    repo(tmp_path, {"0001-alpha.md": text("alpha", status="rejected"),
                    "0002-beta.md": text("beta", status="superseded", extra="rejects: alpha\n"),
                    "0003-gamma.md": text("gamma", question="6", extra="supersedes: beta\n")})
    status, found = check(tmp_path, capsys)
    assert status == 0 and found == []
    assert "rejected by [beta](0002-beta.md)" in (tmp_path / "d/README.md").read_text()
    old = decision_desired([rec("alpha", 5, "rejected"), rec("beta", 6, "superseded", rejects="alpha"),
                            rec("gamma", 7, supersedes="beta")])[0]
    assert "rejected by `beta` (answers #6, decided 2026-11-27)" in old.comment


def test_index_names_the_rejecting_decision():
    block = index_block([rec("old", status="rejected"), rec("new", rejects="old")])
    assert "rejected by [new](0001-new.md)" in block


def test_rejected_comment_names_the_rejecting_decision_and_the_question_closes():
    old, _new = decision_desired([rec("old", 5, "rejected"), rec("new", 6, rejects="old")])
    assert "rejected by `new` (answers #6, decided 2026-11-27)" in old.comment
    first, second = plan([old], Snapshot([with_comments(5, [])]))
    assert (first["action"], second["action"]) == ("close", "decision-comment")
    assert "rejected by `new`" in second["body"]
    [kept] = decision_desired([rec("old", 5, "rejected", closes=False), rec("new", 6, rejects="old")])[:1]
    assert [a["action"] for a in plan([kept], Snapshot([with_comments(5, [])]))] == ["decision-comment"]


# -- the comment mirror --------------------------------------------------------------

def test_accepted_decision_gets_one_comment_and_closes_the_question():
    [item] = decision_desired([rec()])
    first, second = plan([item], Snapshot([with_comments(5, [])]))
    assert (first["action"], second["action"]) == ("close", "decision-comment")
    assert first["comment"] == "" and second["issue"] == 5
    assert second["body"].startswith("<!-- ubiq-decision: alpha -->")
    assert second["body"].endswith("<!-- /ubiq-decision: alpha -->")
    assert "- Use a." in second["body"] and "Options considered: a, b." in second["body"]


def test_a_current_comment_is_a_noop_and_a_closed_issue_is_never_reopened():
    [item] = decision_desired([rec()])
    snapshot = [with_comments(5, [comment(1, item.comment)], state="closed")]
    assert drift(plan([item], Snapshot(snapshot))) == []


def test_changed_record_updates_the_generated_comment_only():
    [item] = decision_desired([rec(outcome=["Use b."])])
    old = decision_desired([rec()])[0].comment
    person = comment(2, item.comment, login="someone")
    quoting_bot = comment(3, "see " + item.comment_marker)
    found = drift(plan([item], Snapshot([with_comments(5, [person, quoting_bot, comment(1, old)], "closed")])))
    assert [(a["action"], a["comment_id"]) for a in found] == [("decision-comment-update", 1)]


def test_a_person_comment_with_the_marker_is_not_ours_and_a_new_one_is_made():
    [item] = decision_desired([rec()])
    found = drift(plan([item], Snapshot([with_comments(5, [comment(2, item.comment, login="someone")], "closed")])))
    assert [a["action"] for a in found] == ["decision-comment"]


def test_duplicate_generated_comments_warn():
    [item] = decision_desired([rec()])
    snapshot = [with_comments(5, [comment(1, item.comment), comment(2, item.comment)], "closed")]
    assert [(a["action"], a["comment_id"]) for a in drift(plan([item], Snapshot(snapshot)))] == [("warn", 2)]


def test_superseded_comment_names_the_replacement_and_proposed_mirrors_nothing():
    old, new, draft = decision_desired([rec("old", 5, "superseded"), rec("new", 6, supersedes="old"),
                                        rec("draft", 7, "proposed")])
    assert "superseded by `new` (answers #6, decided 2026-11-27)" in old.comment
    assert "(accepted)" in new.comment
    snapshot = [with_comments(7, [])]
    assert draft.comment == "" and plan([draft], Snapshot(snapshot))[0]["action"] == "noop"


def test_question_that_is_not_an_issue_warns():
    [item] = decision_desired([rec(question=99)])
    assert [a["action"] for a in plan([item], Snapshot([with_comments(5, [])])) if a["action"] == "warn"] == ["warn"]


def test_apply_posts_then_patches_the_comment_endpoint():
    [item] = decision_desired([rec()])
    fake = Fake({("POST", "/5/comments"): {"id": 77}})
    create = plan([item], Snapshot([with_comments(5, [], "closed")]))[0]
    GitHub("o/r", "t", fake, 0).apply([create], [])
    assert create["comment_id"] == 77 and fake.calls[0][:2] == ("POST", "/5/comments")
    update = {"action": "decision-comment-update", "issue": 5, "comment_id": 77, "body": "x"}
    GitHub("o/r", "t", fake, 0).apply([update], [])
    assert fake.calls[1][:2] == ("PATCH", "/comments/77") and fake.calls[1][3] == {"body": "x"}


def test_closing_a_question_posts_no_extra_comment():
    fake = Fake()
    close = {"action": "close", "issue": 5, "comment": ""}
    GitHub("o/r", "t", fake, 0).apply([close], [])
    assert [c[:2] for c in fake.calls] == [("PATCH", "/5")]


def test_with_comments_reads_only_the_named_issues():
    fake = Fake({("GET", "/5/comments?per_page=100&page=1"): [comment(1, "x")]})
    out = GitHub("o/r", "t", fake, 0).with_comments([issue(5), issue(6)], [5])
    assert out[0]["ubiq_comments"][0]["id"] == 1 and "ubiq_comments" not in out[1]
    assert [c[1] for c in fake.calls] == ["/5/comments?per_page=100&page=1"]


def test_sync_check_fails_for_a_question_with_no_issue(tmp_path, capsys, monkeypatch):
    repo(tmp_path, {"0001-alpha.md": text("alpha", question="99")})
    monkeypatch.setenv("GITHUB_TOKEN", "t")

    def transport(method, url, token, payload=None):
        return [] if "page=1" in url else {}

    args = SimpleNamespace(root=str(tmp_path), ref=None, repo=None, apply=False, check=True, dry_run=False)
    assert cmd_sync(args, transport, 0) == 1
    assert "listed number is not an issue" in capsys.readouterr().out


def test_closes_false_posts_the_comment_but_leaves_the_question_open():
    [item] = decision_desired([rec(closes=False)])
    assert item.state == "open"
    found = plan([item], Snapshot([with_comments(5, [])]))
    assert [a["action"] for a in found] == ["decision-comment"]
    [default] = decision_desired([rec()])
    assert default.state == "closed"


def test_a_decision_that_does_not_close_has_no_say_over_the_state_of_its_question():
    # A proposed decision mirrors nothing and `closes: false` leaves the issue alone, so neither holds
    # the question open against a record that closes it, and neither reports a closed question as drift.
    for silent in (rec("draft", 5, "proposed"), rec("kept", 5, closes=False)):
        [item] = decision_desired([silent])
        closed = plan([item], Snapshot([with_comments(5, [comment(1, item.comment)], "closed")]))
        assert drift(closed) == []
        both = decision_desired([rec(), silent])
        found = plan(both, Snapshot([with_comments(5, [comment(2, c.comment) for c in both if c.comment])]))
        assert [a["action"] for a in drift(found)] == ["close"]


def test_closes_must_be_a_boolean(tmp_path, capsys):
    repo(tmp_path, {"0001-alpha.md": text("alpha", extra="closes: no way\n")})
    status, found = check(tmp_path, capsys)
    assert status == 1 and any(d["code"] == "E009" for d in found)


@pytest.mark.repo
def test_decision_0004_does_not_close_its_tracking_issue():
    by_name = {d.ident["decision"]: d for d in desired_from_config(Index(load_config(ROOT))) if d.kind == "decision"}
    assert by_name["feature-interactions"].state == "open" and by_name["rule-language"].state == "closed"


def test_index_shows_whether_an_accepted_decision_is_built():
    rows = index_rows([{"name": "a", "question": 1, "status": "accepted", "decided": "2026-01-01",
                        "supersedes": "", "built": False, "file": DECISIONS / "0001-a.md"},
                       {"name": "b", "question": 2, "status": "accepted", "decided": "2026-01-01",
                        "supersedes": "", "built": True, "file": DECISIONS / "0002-b.md"},
                       {"name": "c", "question": 3, "status": "proposed", "decided": "2026-01-01",
                        "supersedes": "", "built": False, "file": DECISIONS / "0003-c.md"},
                       {"name": "d", "question": 4, "status": "rejected", "decided": "2026-01-01",
                        "supersedes": "", "file": DECISIONS / "0004-d.md"}], DECISIONS)
    assert [r.rsplit("|", 2)[-2].strip() for r in rows[4:]] == ["no", "yes", "-"]
    assert not any("[c]" in r for r in rows), "a proposed decision has a row"
    assert "| Built |" in rows[2]


def test_a_decision_without_built_is_not_listed_as_built(tmp_path):
    repo(tmp_path, {"0001-alpha.md": text("alpha"), "0002-beta.md": text("beta", extra="built: true\n")})
    rows = (tmp_path / "d/README.md").read_text().splitlines()
    assert [r.rsplit("|", 2)[-2].strip() for r in rows if r.startswith("| [")] == ["no", "yes"]


def test_proposing_a_decision_leaves_the_decision_list_unchanged(tmp_path, capsys):
    repo(tmp_path, {"0001-alpha.md": text("alpha")})
    readme = tmp_path / "d/README.md"
    before = readme.read_text()
    (tmp_path / "d/0002-beta.md").write_text(text("beta", status="proposed"))
    status, found = check(tmp_path, capsys)
    assert status == 0 and not any(d["code"] == "E009" for d in found) and readme.read_text() == before
    (tmp_path / "d/0002-beta.md").write_text(text("beta"))
    status, found = check(tmp_path, capsys)
    assert status == 1 and "out of date" in " ".join(d["message"] for d in found), "accepting it adds its row"


# -- the decision-first stack rule -----------------------------------------------------

RULE = "decisions/README.md#propose-and-accept-a-decision"


def test_the_decision_first_stack_rule_has_one_home_that_the_guides_link_to():
    home = (ROOT / "docs/decisions/README.md").read_text()
    section = home.split("## Propose and accept a decision", 1)[1].split("\n## ", 1)[0]
    for fact in ("accept_on_merge: true", "decision-gate", "accept-decisions", "never merges a pull request",
                 "0025-decision-first-stack.md"):
        assert fact in section, f"the rule's home does not say {fact!r}"
    for guide in ("AGENTS.md", "docs/agents/add-work.md", "docs/agents/stacks.md"):
        assert RULE in (ROOT / guide).read_text(), f"{guide} does not link to the rule"
    skill = (ROOT / "skills/track-work/SKILL.md").read_text()
    assert "propose the decision in its own\npull request and stack the work on it" in skill
    stale = ("Merging the proposal does not accept it", "accept it in separate pull requests")
    for path in (*map(ROOT.joinpath, ("AGENTS.md", "docs/agents/add-work.md", "docs/agents/stacks.md")),
                 ROOT / "docs/decisions/README.md", ROOT / "skills/track-work/SKILL.md"):
        assert not any(old in path.read_text() for old in stale), f"{path} still states the two-pull-request rule"


def test_the_decision_first_stack_record_holds_the_owners_answers():
    record = yaml.safe_load((ROOT / "docs/decisions/0025-decision-first-stack.md").read_text().split("---")[1])
    outcome = " ".join(record["outcome"])
    for answer in ("prototype of the decision", "the only act of acceptance", "in one action",
                   "Green stacks are a duty of the agents", "generated section that lists its prototype",
                   "Closing the decision's pull request rejects it", "Each decision has its own stack",
                   "never puts its own name in a review's `by`", "`ubiq next --owner`"):
        assert answer in outcome, f"decision 0025 does not record {answer!r}"
    assert record["status"] == "accepted" and record["accept_on_merge"] is True  # amended in place after 663 accepted it


def test_the_rule_makes_the_stack_a_prototype_that_agents_keep_green_and_build_top_down():
    home = (ROOT / "docs/decisions/README.md").read_text()
    section = home.split("## Propose and accept a decision", 1)[1].split("\n## ", 1)[0]
    for fact in ("prototype of the decision", "only act of", "prototype_section.py", "Green stacks are a duty",
                 "Nothing blocks the owner", "one action", "`edited`", "no longer fails",
                 "comments on its pull request", "rejects the\ndecision"):
        assert fact in section, f"the rule's home does not say {fact!r}"
    stacks = (ROOT / "docs/agents/stacks.md").read_text()
    policy = stacks.split("## Stack policy", 1)[1].split("\n## ", 1)[0]
    assert "keeps one linear stack" not in policy
    for fact in ("Each decision has its own linear stack", "Independent stacks may be open together",
                 "the stack order is the merge order", "### Build a stack", "one atomic push",
                 "from the top down"):
        assert fact in policy, f"the stack policy does not say {fact!r}"


def test_the_decision_queue_shows_the_queue_through_next_owner_and_adds_no_decide_command():
    plan = (ROOT / "docs/plans/decision-queue.md").read_text()
    body = plan.split("\n---\n", 1)[1]
    assert "ubiq decide NAME --pick" not in body and "runs `ubiq decide`" not in body
    assert "`ubiq decide` is not added" in body and "`ubiq next --owner`" in body
    steps = body.split("## How to read the steps", 1)[1]
    decide = steps.split("- `decide-command`", 1)[1].split("\n- `", 1)[0]
    assert "only acceptance" not in decide and "is the acceptance" in decide


def test_the_schema_default_for_closes_is_what_the_sync_does_without_it(tmp_path):
    schema = yaml.safe_load((ROOT / ".ubiq/schemas/decision.yaml").read_text(encoding="utf-8"))["properties"]["closes"]
    repo(tmp_path, {"0001-alpha.md": text("alpha")})
    [loaded] = load_decisions(Index(load_config(tmp_path)))
    assert "closes" not in (tmp_path / "d/0001-alpha.md").read_text(encoding="utf-8")
    [item] = decision_desired([loaded])
    assert schema["default"] is (item.state == "closed")
    assert "`true` when absent" in schema["description"]
    assert f"`{str(schema['default']).lower()}` when absent" in schema["description"]
    readme = (DECISIONS / "README.md").read_text(encoding="utf-8")
    assert [row for row in readme.splitlines() if row.startswith("| `closes` |")] == [
        f"| `closes` | boolean | no | | {schema['description']} | |"]


# -- the derived Built column (decision 0049) -------------------------------------------

def accepted(name, **extra):
    return {"name": name, "question": 1, "status": "accepted", "decided": "2026-01-01", "supersedes": "",
            "file": DECISIONS / f"0001-{name}.md", **extra}


def cells(decisions, plans):
    rows = index_rows(decisions, DECISIONS, build_progress(plans))
    return [r.rsplit("|", 2)[-2].strip() for r in rows[4:]]


def test_built_counts_the_steps_that_require_the_step_that_tracks_the_decision():
    def plan(**steps):
        return [{"name": "p", "steps": {"decide": {"requires": [], "decides": "a", "status": "done"}, **steps}}]

    waits = {"requires": ["decide"]}
    assert cells([accepted("a")], plan(one=waits, two=waits)) == ["no"]
    assert cells([accepted("a")], plan(one={**waits, "pr": 7}, two=waits)) == ["1 of 2"]
    assert cells([accepted("a")], plan(one={**waits, "pr": 7}, two={**waits, "status": "done"})) == ["yes"]
    assert build_progress(plan(one={**waits, "pr": [7, 8]}, two=waits, other={"requires": []})) == {"a": (1, 2)}


def test_a_step_builds_the_decision_through_other_building_steps_and_from_another_plan():
    plans = [{"name": "p", "steps": {"decide": {"requires": [], "decides": "a"},
                                     "first": {"requires": ["decide"], "pr": 7},
                                     "second": {"requires": ["first"]}}},
             {"name": "q", "steps": {"third": {"requires": ["p/decide"], "pr": 8},
                                     "decide": {"requires": []}, "unrelated": {"requires": ["decide"]}}}]
    assert build_progress(plans) == {"a": (2, 3)}


def test_a_step_that_tracks_another_decision_builds_none_and_its_steps_build_its_own_decision():
    plans = [{"name": "p", "steps": {"decide-a": {"requires": [], "decides": "a"},
                                     "decide-b": {"requires": ["decide-a"], "decides": "b"},
                                     "build-b": {"requires": ["decide-b"], "pr": 7},
                                     "build-a": {"requires": ["decide-a"]}}}]
    assert build_progress(plans) == {"a": (0, 1), "b": (1, 1)}


def test_two_steps_can_track_one_decision_and_a_building_step_counts_once():
    plans = [{"name": "p", "steps": {"question": {"requires": [], "decides": "a"},
                                     "decide": {"requires": [], "decides": "a"},
                                     "build": {"requires": ["question", "decide"], "pr": 7}}}]
    assert build_progress(plans) == {"a": (1, 1)}


def test_a_partial_step_is_not_built_and_a_tracking_step_that_cites_tests_builds_its_decision():
    partial = [{"name": "p", "steps": {"decide": {"requires": [], "decides": "a"},
                                       "build": {"requires": ["decide"], "pr": 7, "remaining": "the docs"}}}]
    assert build_progress(partial) == {"a": (0, 1)}
    itself = [{"name": "p", "steps": {"decide": {"requires": [], "decides": "a", "pr": 7, "checks": ["t.py::t"]},
                                      "more": {"requires": ["decide"]}}}]
    assert build_progress(itself) == {"a": (1, 2)}


def test_built_true_says_yes_for_a_decision_that_no_step_builds_and_no_step_means_no():
    plans = [{"name": "p", "steps": {"decide": {"requires": [], "decides": "c"}, "build": {"requires": ["decide"]}}}]
    decisions = [accepted("a", built=True), accepted("b"), accepted("c", built=True),
                 {**accepted("d"), "status": "superseded"}]
    assert cells(decisions, plans) == ["yes", "no", "no", "-"]


def test_a_decision_that_steps_build_does_not_set_built(tmp_path, capsys):
    """The steps decide the cell, so the flag beside them is reported and does not show `yes`."""
    repo(tmp_path, {"0001-alpha.md": text("alpha", extra="built: true\n"),
                    "0002-beta.md": text("beta", extra="built: true\n")}, readme=False)
    (tmp_path / "ubiq.yaml").write_text((tmp_path / "ubiq.yaml").read_text() + '    - {glob: "p/*.md", kind: plan}\n')
    (tmp_path / "p").mkdir()
    (tmp_path / "p/work.md").write_text(
        "---\nname: work\nstatus: active\nsteps:\n  decide:\n    requires: []\n    decides: alpha\n"
        "  build:\n    requires: [decide]\n  decide-beta:\n    requires: []\n    decides: beta\n---\n\n# Work\n")
    readme = tmp_path / "d/README.md"
    readme.write_text("# D\n\n<!-- ubiq-decisions:start -->\n<!-- ubiq-decisions:end -->\n")
    main(["maps", "--root", str(tmp_path), "--write"])
    alpha, beta = [row.rsplit("|", 2)[-2].strip() for row in readme.read_text().splitlines() if row.startswith("| [")]
    assert (alpha, beta) == ("no", "yes")
    status, found = check(tmp_path, capsys)
    assert status == 1
    [flag] = [d for d in found if "sets built" in d["message"]]
    assert flag["code"] == "E009" and flag["file"].endswith("0001-alpha.md")
    assert (tmp_path / "d/0001-alpha.md").read_text().splitlines()[flag["line"] - 1] == "built: true"
    assert "1 plan step build this decision and 0 of them are built" in flag["message"]


def test_built_is_only_true_and_no_record_of_this_repository_sets_it_beside_building_steps(tmp_path, capsys):
    schema = yaml.safe_load((ROOT / ".ubiq/schemas/decision.yaml").read_text(encoding="utf-8"))["properties"]["built"]
    assert schema["const"] is True and "default" not in schema
    repo(tmp_path, {"0001-alpha.md": text("alpha", extra="built: false\n")})
    status, found = check(tmp_path, capsys)
    assert status == 1 and [d["code"] for d in found if "built" in d["message"]] == ["E009"]
    index = Index(load_config(ROOT))
    progress = build_progress(load_plan_steps(index))
    assert not [d["name"] for d in load_decisions(index) if "built" in d["record"].data and d["name"] in progress]


def test_the_list_goes_stale_when_a_building_step_lands(tmp_path, capsys):
    """The generated list reads the plan records, so the pull request that lands a step changes the row."""
    repo(tmp_path, {"0001-alpha.md": text("alpha")}, readme=False)
    (tmp_path / "ubiq.yaml").write_text((tmp_path / "ubiq.yaml").read_text() + '    - {glob: "p/*.md", kind: plan}\n')
    (tmp_path / "p").mkdir()
    plan = ("---\nname: work\nstatus: active\nsteps:\n  decide:\n    requires: []\n    decides: alpha\n"
            "  build:\n    requires: [decide]\n{pr}  docs:\n    requires: [build]\n---\n\n# Work\n")
    (tmp_path / "p/work.md").write_text(plan.format(pr=""))
    readme = tmp_path / "d/README.md"
    readme.write_text("# D\n\n<!-- ubiq-decisions:start -->\n<!-- ubiq-decisions:end -->\n")
    main(["maps", "--root", str(tmp_path), "--write"])
    assert "| no |" in readme.read_text()
    (tmp_path / "p/work.md").write_text(plan.format(pr="    pr: 7\n"))
    status, found = check(tmp_path, capsys)
    assert status == 1 and "out of date" in " ".join(d["message"] for d in found)
    main(["maps", "--root", str(tmp_path), "--write"])
    assert "| 1 of 2 |" in readme.read_text()


def test_a_plan_step_names_the_decision_it_tracks_as_a_checked_reference():
    schema = yaml.safe_load((ROOT / ".ubiq/schemas/plan.yaml").read_text())
    [step] = schema["properties"]["steps"]["patternProperties"].values()
    assert step["properties"]["decides"]["x-ubiq-ref"] == {"ns": "decision", "edge": "decides", "single": True}
    plans = [yaml.safe_load(path.read_text().split("\n---", 1)[0][4:])
             for path in sorted((ROOT / "docs/plans").rglob("*.md")) if path.read_text().startswith("---\nname:")]
    progress = build_progress(plans)
    decisions = {d["name"]: d for d in load_decisions(Index(load_config(ROOT)))}
    assert set(progress) <= set(decisions)
    assert not [name for name, d in decisions.items() if d["status"] == "proposed" and d["built"]]
