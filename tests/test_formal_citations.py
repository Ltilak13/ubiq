"""Records that cite a formal check in `checks:` as `CHECKER:PATH#NAME` (decision 0030, ubiq.proof)."""

import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import test_plan_records as plans
import yaml
from test_landed_steps import committed
from test_plan_records import sync_repo
from test_proof_check import plan_text, runner_module, suite
from test_record_scenarios import codes, repo
from test_sync import Fake

from ubiq import proof
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.proof import CHECKS, Judgment, defined, describe, judge, outcome, strength
from ubiq.tracking.sync import cmd_sync, goal_desired, plan_desired

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import cited_checks_fail_on_base
import cited_test_edits
from conftest import git

TEST = "tests/test_demo.py::test_demo"
MODEL = "tla:specs/claim.tla#NoDoubleClaim"

TLA = r"""---- MODULE claim ----
\* Renamed == TRUE
(* a block comment:
Commented == TRUE
*)
NoDoubleClaim == \A s \in Steps : Cardinality(owners[s]) <= 1
NoDoubleClaimEver == []NoDoubleClaim
  Indented == TRUE
Spec == Init /\ [][Next]_vars
====
"""
RUST = """// fn only_in_a_comment() {}
/* #[kani::proof]
fn in_a_block_comment() {} */
#[kani::proof]
fn check_claim() {}

#[kani::proof_for_contract(claim)]
#[kani::unwind(4)]
pub fn check_claim_contract() {}

#[kani::proof]
fn check_claim_twice() {}

fn plain_function() {}
"""
LEAN = """-- theorem only_in_a_comment : True := trivial
/- lemma in_a_block_comment : True := trivial -/
theorem claim_once : True := trivial
lemma close_once : True := trivial
theorem claim_once' : True := trivial
def not_a_theorem : Nat := 1
"""
BEND = """# def only_in_a_comment : Bool = True
def claim_law : Bool = True
def claim_law_strict : Bool = True
type def_not_at_line_start
  = def inner
"""
FILES = {"specs/claim.tla": TLA, "proofs/claim.rs": RUST, "proofs/Claim.lean": LEAN, "proofs/claim.bend": BEND}


@pytest.fixture
def formal(tmp_path):
    """A repository with one file for each checker and one test."""
    suite(tmp_path)
    for path, text in FILES.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text)
    return tmp_path


def why(root, citation):
    return defined(citation, Index(load_config(root)))


def ran(*rows):
    return {(CHECKS, citation): result for citation, result in rows}


# -- ubiq check ------------------------------------------------------------------------

def test_a_cited_invariant_that_the_model_does_not_define_is_e020(formal, capsys):
    repo(formal, plan_text=plan_text(", checks: ['tla:specs/claim.tla#NoLostClaim']"))
    [(name, message)] = codes(formal, capsys, "E020")
    assert name == "p.md" and "step a cites tla:specs/claim.tla#NoLostClaim" in message
    assert "names no operator NoLostClaim in specs/claim.tla" in message


def test_a_cited_model_file_that_does_not_exist_is_e020(formal, capsys):
    repo(formal, plan_text=plan_text(", checks: ['tla:specs/gone.tla#NoDoubleClaim']"))
    [(_, message)] = codes(formal, capsys, "E020")
    assert "names specs/gone.tla, which does not exist" in message


def test_a_cited_model_outside_the_repository_is_e020(formal, capsys):
    (formal.parent / "outside.tla").write_text(TLA)
    repo(formal, plan_text=plan_text(", checks: ['tla:../outside.tla#NoDoubleClaim']"))
    [(_, message)] = codes(formal, capsys, "E020")
    assert "is outside the repository" in message


def test_a_cited_invariant_that_the_model_defines_passes(formal, capsys):
    repo(formal, plan_text=plan_text(f", checks: ['{MODEL}']"), feature_record=f"checks: ['{MODEL}']\n")
    assert codes(formal, capsys, "E020") == []


def test_an_unknown_checker_is_e020(formal, capsys):
    """As for a malformed pytest node id: `ubiq check` reports E020, and the schema of a
    repository that binds one rejects the entry too."""
    repo(formal, plan_text=plan_text(", checks: ['coq:specs/claim.tla#NoDoubleClaim']"))
    [(_, message)] = codes(formal, capsys, "E020")
    assert "names checker coq, which is not one of tla, kani, lean, bend" in message


@pytest.mark.parametrize("citation, reason", [
    ("tla:proofs/claim.rs#check_claim", "names proofs/claim.rs, which is not a .tla file"),
    ("kani:specs/claim.tla#NoDoubleClaim", "names specs/claim.tla, which is not a .rs file"),
    ("tla:specs/claim.tla", "is not a pytest node id"),
    ("tla:specs/claim.tla#", "is not a pytest node id"),
    ("tla:specs/claim.tla#No Double", "is not a pytest node id"),
    ("tla:specs#NoDoubleClaim", "names specs, which is not a .tla file"),
])
def test_a_formal_citation_of_the_wrong_shape_says_why(formal, citation, reason):
    assert reason in why(formal, citation)


def test_a_cited_directory_does_not_exist_as_a_file(formal):
    (formal / "specs/dir.tla").mkdir()
    assert "which does not exist" in why(formal, "tla:specs/dir.tla#NoDoubleClaim")


# -- the textual existence check of each checker --------------------------------------

@pytest.mark.parametrize("citation", [
    "tla:specs/claim.tla#NoDoubleClaim",
    "tla:specs/claim.tla#NoDoubleClaimEver",
    "tla:specs/claim.tla#Spec",
    "kani:proofs/claim.rs#check_claim",
    "kani:proofs/claim.rs#check_claim_contract",
    "lean:proofs/Claim.lean#claim_once",
    "lean:proofs/Claim.lean#close_once",
    "lean:proofs/Claim.lean#claim_once'",
    "bend:proofs/claim.bend#claim_law",
])
def test_each_checker_finds_a_definition_that_is_present(formal, citation):
    assert why(formal, citation) == ""


@pytest.mark.parametrize("citation, missing", [
    ("tla:specs/claim.tla#NoLostClaim", "operator NoLostClaim"),
    ("kani:proofs/claim.rs#check_release", "proof harness check_release"),
    ("lean:proofs/Claim.lean#release_once", "theorem or lemma release_once"),
    ("bend:proofs/claim.bend#release_law", "definition release_law"),
])
def test_each_checker_misses_a_definition_that_is_absent(formal, citation, missing):
    path = citation.split(":", 1)[1].split("#")[0]
    assert why(formal, citation) == f"names no {missing} in {path}"


@pytest.mark.parametrize("citation", [
    # only in a comment
    "tla:specs/claim.tla#Renamed",
    "tla:specs/claim.tla#Commented",
    "kani:proofs/claim.rs#only_in_a_comment",
    "kani:proofs/claim.rs#in_a_block_comment",
    "lean:proofs/Claim.lean#only_in_a_comment",
    "lean:proofs/Claim.lean#in_a_block_comment",
    "bend:proofs/claim.bend#only_in_a_comment",
    # only a part of another name
    "tla:specs/claim.tla#NoDouble",
    "tla:specs/claim.tla#DoubleClaim",
    "kani:proofs/claim.rs#check",
    "kani:proofs/claim.rs#claim",
    "lean:proofs/Claim.lean#claim",
    "lean:proofs/Claim.lean#once",
    "bend:proofs/claim.bend#claim",
    "bend:proofs/claim.bend#law",
    # defined, but not in the form the checker's row of decision 0030 reads
    "tla:specs/claim.tla#Indented",
    "kani:proofs/claim.rs#plain_function",
    "lean:proofs/Claim.lean#not_a_theorem",
    "bend:proofs/claim.bend#inner",
])
def test_a_name_in_a_comment_or_inside_another_name_is_not_found(formal, citation):
    assert why(formal, citation).startswith("names no ")


def test_a_name_is_read_as_text_and_never_as_a_pattern(formal):
    (formal / "specs/claim.tla").write_text("Axb == TRUE\n")
    assert why(formal, "tla:specs/claim.tla#A.b").startswith("names no operator A.b")


def test_one_table_names_each_checker_its_file_suffix_and_its_strength():
    assert {name: (checker.suffix, checker.strength) for name, checker in proof.CHECKERS.items()} == {
        "tla": (".tla", "model"), "kani": (".rs", "bounded"), "lean": (".lean", "proof"), "bend": (".bend", "proof")}


# -- an entry without a prefix is still a pytest node id ---------------------------------

def test_an_unprefixed_entry_is_still_judged_as_a_pytest_node_id(formal, capsys):
    assert why(formal, TEST) == ""
    assert why(formal, "tests/test_demo.py::test_gone") == "names no test function test_gone in tests/test_demo.py"
    assert "is not a pytest node id" in why(formal, "tests/test_demo.py")
    repo(formal, plan_text=plan_text(", checks: [{tests/test_demo.py: [test_gone]}]"))
    [(_, message)] = codes(formal, capsys, "E020")
    assert "names no test function test_gone" in message


def test_a_record_may_cite_a_test_and_a_model_together(formal, capsys):
    repo(formal, plan_text=plan_text(f", checks: [{{tests/test_demo.py: [test_demo]}}, '{MODEL}']"))
    assert codes(formal, capsys, "E020") == []
    (formal / "specs/claim.tla").write_text(TLA.replace("NoDoubleClaim ==", "OneOwner =="))
    [(_, message)] = codes(formal, capsys, "E020")
    assert f"step a cites {MODEL}" in message


def test_a_test_citation_and_a_formal_citation_are_told_apart():
    assert proof.is_test(TEST) and not proof.is_test(MODEL)
    assert not proof.is_test("coq:x.v#y") and not proof.is_test("tests/test_demo.py")


# -- the schema ------------------------------------------------------------------------

def checks_pattern():
    schema = yaml.safe_load((ROOT / ".ubiq/schemas/tracking.yaml").read_text(encoding="utf-8"))
    return re.compile(schema["properties"]["checks"]["items"]["oneOf"][0]["pattern"])


ACCEPTED = [
    MODEL, "kani:proofs/claim.rs#check_claim",
    "lean:proofs/Claim.lean#claim_once'", "lean:proofs/Claim.lean#Claim.once", "bend:proofs/claim.bend#claim_law",
    "coq:proofs/claim.v#claim_once", "tla:specs#NoDoubleClaim",
]
REJECTED = [
    "tests/test_demo.py", "tla:specs/claim.tla", "tla:specs/claim.tla#", "tla:#NoDoubleClaim",
    "specs/claim.tla#NoDoubleClaim", "tla:specs/claim.tla#No Double", "TLA:specs/claim.tla#NoDoubleClaim",
    "tla:specs/claim.tla#A#B", "tla:specs/claim.tla::NoDoubleClaim",
    # A pytest test is cited in the group of its file, never as a string (decision 0042).
    TEST, "tests/test_demo.py::TestGroup::test_inside",
]


@pytest.mark.parametrize("entry", ACCEPTED)
def test_the_schema_accepts_a_formal_citation_as_a_string(entry):
    assert checks_pattern().search(entry)


@pytest.mark.parametrize("entry", REJECTED)
def test_the_schema_rejects_an_entry_of_neither_form(entry):
    assert not checks_pattern().search(entry)


@pytest.mark.parametrize("entry", ACCEPTED + REJECTED)
def test_the_schema_and_the_check_read_the_same_string_form(entry):
    """The schema names no checker, so a new checker is one entry in `proof.CHECKERS`. An entry
    the schema accepts whose checker is unknown is E020."""
    assert bool(checks_pattern().search(entry)) == bool(proof.FORMAL_RE.match(entry))
    assert not any(name in checks_pattern().pattern for name in proof.CHECKERS)


# -- results ---------------------------------------------------------------------------

def test_a_formal_citation_is_judged_by_the_result_keyed_by_the_citation_as_written():
    assert outcome(ran((MODEL, "passed")), [MODEL]) == "passed"
    assert outcome(ran((MODEL, "failed")), [MODEL]) == "failed"
    assert outcome(ran((MODEL, "skipped")), [MODEL]) is None
    # Another spelling of the same file is another key.
    assert outcome(ran(("tla:./specs/claim.tla#NoDoubleClaim", "passed")), [MODEL]) is None
    # A parametrized case extends a node id, never a formal citation.
    assert outcome(ran((f"{MODEL}[a]", "passed")), [MODEL]) is None
    assert outcome(ran((f"{MODEL}[a]", "failed")), [MODEL]) is None


def test_a_formal_citation_with_no_result_withholds_the_pass():
    assert outcome(ran((TEST, "passed")), [TEST, MODEL]) is None
    assert outcome({}, [MODEL]) is None
    assert outcome(ran((TEST, "passed"), (MODEL, "passed")), [TEST, MODEL]) == "passed"
    assert outcome(ran((TEST, "passed"), (MODEL, "failed")), [TEST, MODEL]) == "failed"
    assert outcome(ran((TEST, "failed")), [TEST, MODEL]) == "failed"


# -- what else reads `checks:` -----------------------------------------------------------

def test_the_runner_hands_pytest_the_cited_tests_and_no_formal_citation(formal):
    repo(formal, plan_text=plan_text(f", checks: ['{MODEL}', {TEST}]"))
    assert runner_module().cited_checks(formal) == [TEST]
    assert proof.all_cited([("plan", {"steps": {"a": {"checks": [MODEL, TEST]}}})]) == [MODEL, TEST]


def test_an_issue_body_tells_nobody_to_run_pytest_on_a_formal_citation():
    def body(checks):
        goal = {"name": "g", "path": "docs/g.md", "text": {"AC1": "AC1: Text."},
                "criteria": {"AC1": {"issues": [5], "checks": checks}}}
        return goal_desired(goal, "abc")[0].body

    assert f"python3 -m pytest {TEST}\n" in body([TEST, MODEL])
    assert f"- `{TEST}`\n- `{MODEL}`\n" in body([TEST, MODEL])
    assert "python3 -m pytest" not in body([MODEL])
    assert "\n\n```sh\nubiq check\n```\n\n" in body([MODEL])


def test_record_prs_reads_a_formal_citation_as_a_line_that_states_proof(tmp_path, capsys, monkeypatch):
    """With no pull request that names the step, `--record-prs` finds the one whose diff cited the model."""
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    steps = f"  a:\n    issue: 12\n    requires: []\n    checks:\n      - {MODEL}\n"
    root = sync_repo(tmp_path, ("p", plans.plan_text("p", 1, steps))).root
    sha = committed(root)
    fake = Fake({("GET", "?state=all&per_page=100&page=1"): [{"number": 12, "state": "closed", "body": ""}],
                 ("GET", f"https://api.github.com/repos/o/r/commits/{sha}/pulls"): [{"number": 41, "merged_at": "2"}],
                 ("GET", "https://api.github.com/repos/o/r/pulls/41/files?per_page=100&page=1"): [
                     {"filename": "plans/p.md", "patch": f"@@ -1 +1,2 @@\n+      - {MODEL}\n"}]})
    args = SimpleNamespace(root=str(root), repo=None, apply=False, check=False, record_prs=True, results=None)
    assert cmd_sync(args, fake, 0) == 0
    assert [(e["step"], e["pr"]) for e in json.loads(capsys.readouterr().out)["recorded"]] == [("a", [41])]


CONFIG = 'sync:\n  repo: o/r\n  records:\n    - {glob: "plans/*.md", kind: plan}\n'


def step_plan(checks, note=""):
    return f"---\nname: p\nstatus: active\ntrunk: main\nsteps:\n  a: {{requires: [], checks: {checks}{note}}}\n---\n"


def history(root, checks):
    """A git repository whose first commit holds the model, the test, and a plan that cites `checks`."""
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")
    (root / "ubiq.yaml").write_text(CONFIG)
    (root / "plans").mkdir()
    (root / "plans/p.md").write_text(step_plan(checks))
    git(root, "add", ".")
    git(root, "commit", "-qm", "base")
    return git(root, "rev-parse", "HEAD")


def test_the_base_check_never_runs_a_formal_citation_as_a_test(formal):
    base = history(formal, f"[{TEST}]")
    (formal / "plans/p.md").write_text(step_plan(f"[{TEST}, '{MODEL}']"))
    git(formal, "commit", "-qam", "cite the model")
    ran_nodes = []
    assert cited_checks_fail_on_base.passing_at_base(
        formal, base, run=lambda base_root, node: ran_nodes.append(node) or True) == []
    assert ran_nodes == []


def test_the_edit_check_compares_cited_tests_and_skips_a_formal_citation(formal):
    base = history(formal, f"[{TEST}, '{MODEL}']")
    (formal / "specs/claim.tla").write_text(TLA.replace("<= 1", "<= 2"))
    git(formal, "commit", "-qam", "edit the model")
    assert cited_test_edits.findings(formal, base) == []
    (formal / "tests/test_demo.py").write_text("def test_demo():\n    assert True\n")
    git(formal, "commit", "-qam", "edit the test")
    assert cited_test_edits.findings(formal, base) == [("plans/p.md", "step a", TEST)]


# -- strength: what a pass establishes, named for each citation in the proof text --------

KANI, LEAN, BEND = "kani:proofs/claim.rs#check_claim", "lean:proofs/Claim.lean#claim_once", "bend:proofs/claim.bend#claim_law"
SHA = "a" * 40


@pytest.mark.parametrize("citation, name", [
    (TEST, "example"), ("tests/test_demo.py::TestGroup::test_inside", "example"),
    (MODEL, "model"), (KANI, "bounded"), (LEAN, "proof"), (BEND, "proof"),
])
def test_each_kind_of_citation_has_one_strength(citation, name):
    assert strength(citation) == name


def test_a_record_that_cites_only_tests_keeps_the_proof_text_it_had_before_strengths():
    assert describe([TEST], "abc") == f"Every cited test passed at abc: `{TEST}`."
    assert describe([TEST, "tests/test_demo.py::test_other"]) == (
        f"Every cited test passed at the merged commit: `{TEST}`, `tests/test_demo.py::test_other`.")


def test_the_proof_text_names_the_strength_of_each_citation():
    assert describe([TEST, MODEL], "abc") == f"Every cited check passed at abc: `{TEST}` (example), `{MODEL}` (model)."
    assert describe([TEST, MODEL, KANI, LEAN, BEND], "abc") == (
        f"Every cited check passed at abc: `{TEST}` (example), `{MODEL}` (model), `{KANI}` (bounded), "
        f"`{LEAN}` (proof), `{BEND}` (proof).")
    assert describe([MODEL]) == f"Every cited check passed at the merged commit: `{MODEL}` (model)."


def test_strengths_are_listed_for_each_citation_and_never_merged_into_one():
    text = describe([LEAN, TEST, BEND, "tests/test_demo.py::test_other"], "abc")
    # One strength after each citation, in the order cited, repeated when two citations share it.
    assert re.findall(r"`([^`]+)` \((\w+)\)", text) == [
        (LEAN, "proof"), (TEST, "example"), (BEND, "proof"), ("tests/test_demo.py::test_other", "example")]
    assert text.count("(") == 4 and "strongest" not in text and "score" not in text


def test_judge_quotes_the_strengths_and_a_formal_citation_with_no_result_withholds_the_pass():
    spec = {"checks": [TEST, MODEL]}
    assert judge(spec, "a", "docs/x.feature", ran((TEST, "passed"), (MODEL, "passed")), SHA) == Judgment(
        "passed", f"Every cited check passed at {SHA}: `{TEST}` (example), `{MODEL}` (model).")
    assert judge(spec, "a", "docs/x.feature", ran((TEST, "passed")), SHA) == Judgment(None)
    assert judge(spec, "a", "docs/x.feature", ran((TEST, "passed"), (MODEL, "failed")), SHA) == Judgment("failed")
    # A review cannot stand in for a formal citation that has no result.
    review = {"by": "L", "note": "n", "at": SHA, "date": "2026-12-17"}
    assert judge({"checks": [MODEL], "status": "done", "review": review}, "a", "docs/x.feature", {}, SHA,
                 claimed=True) == Judgment(None)


def test_the_closing_comment_of_a_step_names_the_strength_of_each_citation():
    record = {"name": "p", "path": "docs/p.md", "status": "active", "issue": 9, "trunk": "main",
              "steps": {"a": {"issue": 6, "requires": [], "checks": [TEST, MODEL]}}}
    [step] = [item for item in plan_desired(record, sha=SHA, results=ran((TEST, "passed"), (MODEL, "passed")))
              if item.kind == "plan-step"]
    assert step.state == "closed"
    assert (f"Step `a` of plan `p` is done. Every cited check passed at {SHA}: `{TEST}` (example), "
            f"`{MODEL}` (model).\n\n") in step.close_comment
    [waiting] = [item for item in plan_desired(record, sha=SHA, results=ran((TEST, "passed")))
                 if item.kind == "plan-step"]
    assert waiting.state == "open" and waiting.close_comment == ""
