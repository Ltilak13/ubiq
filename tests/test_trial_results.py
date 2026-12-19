"""The committed result of a trial: its freshness, its regrading, and what it decides (E023, W029)."""
import json
import subprocess

from test_trials import ROOT, repo

from ubiq.build import schema_clean
from ubiq.cli import main
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.proof import TRIALS
from ubiq.trial_results import (
    attention,
    grade,
    input_digests,
    outcomes,
    result_path,
    stale_inputs,
)
from ubiq.trials import namespace_files

SHA = "a" * 40
GOOD = "---\nname: good\n---\n"
BAD = "---\nnick: bad\n---\n"
CHECK = "  kind: check\n"
KEY = "  kind: key\n  key: answers/key.json\n  rate: 0.5\n"


def trial_repo(root, grader=CHECK, runs=2, passes=1, **extra):
    """A repository whose fixture binds a one-field schema, so a bad record is a schema error."""
    repo(root, grader=grader, runs=runs, passes=passes, goal_trial="", **extra)
    (root / "fixture/records").mkdir()
    (root / "fixture/records/seed.md").write_text(GOOD.replace("good", "seed"))
    (root / "fixture/schema.yaml").write_text("type: object\nrequired: [name]\nproperties:\n  name: {type: string}\n"
                                              "additionalProperties: false\n")
    (root / "fixture/ubiq.yaml").write_text(
        'schemas:\n  - {schema: schema.yaml, files: ["records/*.md"], format: frontmatter}\n')
    (root / "answers/key.json").write_text(json.dumps({"answers": {"q1": "Alpha", "q2": ["b", "a"]}}))
    return root


def index(root):
    return Index(load_config(root))


def write_result(root, runs, *, inputs=None, name="demo", extra=None):
    trial = next(f for f in namespace_files(index(root), "trial") if f.data["name"] == name)
    digests = inputs if inputs is not None else input_digests(index(root), trial)
    body = {"version": 1, "trial": name, "commit": SHA, "agent": {"command": "agent --run", "model": "m"},
            "inputs": digests, "runs": runs, **(extra or {})}
    result_path(trial.path).write_text(json.dumps(body))


def runs(*verdicts, output=None, task="go"):
    return [{"task": task, "run": n, "output": output or {"files": {"records/new.md": GOOD}}, "verdict": v,
             "transcript": {"sha256": f"{n:064x}", "bytes": 10 * n}}
            for n, v in enumerate(verdicts, 1)]


def check(root, capsys, *wanted):
    main(["check", "--root", str(root), "--json"])
    out = json.loads(capsys.readouterr().out)
    return [(d["code"], d["message"]) for d in out["diagnostics"] if d["code"] in wanted]


def test_a_criterion_whose_trial_has_no_result_is_e023(tmp_path, capsys):
    trial_repo(tmp_path)
    [(_, message)] = check(tmp_path, capsys, "E023")
    assert "criterion AC2 of demo-goal names trial demo, which has no result (trials/demo.result.json)" in message


def test_a_fresh_result_with_matching_verdicts_reports_nothing(tmp_path, capsys):
    trial_repo(tmp_path)
    write_result(tmp_path, runs("pass", "pass"))
    assert check(tmp_path, capsys, "E023", "W029", "E009") == []
    assert outcomes(index(tmp_path)) == {(TRIALS, "demo"): "passed"}


def test_a_task_passes_only_when_enough_runs_pass(tmp_path, capsys):
    trial_repo(tmp_path, passes=2)
    bad = {"files": {"records/new.md": BAD}}
    write_result(tmp_path, [runs("pass")[0], {**runs("fail", output=bad)[0], "run": 2}])
    assert check(tmp_path, capsys, "E023") == []
    assert outcomes(index(tmp_path)) == {(TRIALS, "demo"): "failed"}


def test_a_recorded_verdict_that_grading_does_not_give_is_e023(tmp_path, capsys):
    trial_repo(tmp_path)
    bad = {"files": {"records/new.md": BAD}}
    write_result(tmp_path, [{**runs("pass", output=bad)[0]}, {**runs("pass")[0], "run": 2}])
    [(_, message)] = check(tmp_path, capsys, "E023")
    assert "run 1 of task go records verdict pass, but grading its output again gives fail" in message
    # The sync reads recorded verdicts only; the failing check is what stops such a result from merging.
    assert outcomes(index(tmp_path)) == {(TRIALS, "demo"): "passed"}


def test_a_result_must_record_every_run_of_every_task(tmp_path, capsys):
    trial_repo(tmp_path)
    write_result(tmp_path, runs("pass"))
    [(_, message)] = check(tmp_path, capsys, "E023")
    assert "task go records 1 runs, but the trial makes 2" in message
    write_result(tmp_path, [*runs("pass", "pass"), *runs("pass", task="other")])
    assert any("task other, which the trial does not have" in m for _, m in check(tmp_path, capsys, "E023"))


def test_a_changed_input_makes_the_result_stale_and_decides_nothing(tmp_path, capsys):
    trial_repo(tmp_path)
    write_result(tmp_path, runs("pass", "pass"))
    (tmp_path / "fixture/records/seed.md").write_text(GOOD)
    [(code, message)] = check(tmp_path, capsys, "E023", "W029")
    assert code == "W029" and "fixture changed since commit " + SHA[:12] in message
    assert outcomes(index(tmp_path)) == {}


def test_attention_names_each_criterion_whose_trial_needs_a_run(tmp_path):
    trial_repo(tmp_path)
    [line] = attention(index(tmp_path))
    assert "trial demo needs a run: it has no result, so demo-goal AC2 is not met" in line
    write_result(tmp_path, runs("pass", "pass"))
    assert attention(index(tmp_path)) == []
    (tmp_path / "docs/page.md").write_text("Changed.\n")
    [line] = attention(index(tmp_path))
    assert "its result is stale (docs changed)" in line
    (tmp_path / "trials/demo.result.json").write_text("{")
    assert "its result cannot be read" in attention(index(tmp_path))[0]


def test_every_kind_of_input_changes_a_digest(tmp_path):
    trial_repo(tmp_path, grader=KEY, passes=1)
    before = input_digests(index(tmp_path), next(namespace_files(index(tmp_path), "trial")))
    assert set(before) == {"trial", "persona", "skill", "fixture", "docs", "key"}
    for path in ("trials/demo.md", "personas/reader.md", "skills/demo-skill/SKILL.md", "docs/page.md",
                 "answers/key.json", "fixture/ubiq.yaml"):
        original = (tmp_path / path).read_text()
        (tmp_path / path).write_text(original + "\n# changed\n")
        after = input_digests(index(tmp_path), next(namespace_files(index(tmp_path), "trial")))
        assert stale_inputs(before, after) != [], path
        (tmp_path / path).write_text(original)


def test_a_key_grader_compares_answers_with_the_key_at_the_rate(tmp_path, capsys):
    trial_repo(tmp_path, grader=KEY)
    half = {"answers": {"q1": " alpha ", "q2": ["x"]}}
    full = {"answers": {"q1": "ALPHA", "q2": ["a", "b"]}}
    none = {"answers": {"q1": "beta"}}
    trial = {"grader": {"kind": "key", "key": "answers/key.json", "rate": 0.5}}
    assert grade(tmp_path, trial, half, schema_clean)
    assert grade(tmp_path, trial, full, schema_clean)
    assert not grade(tmp_path, trial, none, schema_clean)
    write_result(tmp_path, [*runs("pass", output=full)[:1], {**runs("fail", output=none)[0], "run": 2}])
    assert check(tmp_path, capsys, "E023") == []


def test_a_check_grader_rejects_files_outside_the_copy(tmp_path):
    trial_repo(tmp_path)
    trial = {"fixture": "fixture", "grader": {"kind": "check"}}
    assert grade(tmp_path, trial, {"files": {"records/new.md": GOOD}}, schema_clean)
    assert not grade(tmp_path, trial, {"files": {"../escape.md": GOOD}}, schema_clean)
    assert not grade(tmp_path, trial, {"files": {"records/new.md": BAD}}, schema_clean)
    assert not grade(tmp_path, trial, {"answers": {}}, schema_clean)
    assert not (tmp_path / "escape.md").exists()


def test_an_unreadable_or_misplaced_result_is_e023(tmp_path, capsys):
    trial_repo(tmp_path)
    path = tmp_path / "trials/demo.result.json"
    for text, reason in (("{", "cannot be read"), ("[]", "is not a trial result"),
                         (json.dumps({"version": 1, "trial": "demo", "commit": "x"}), "40-digit `commit`")):
        path.write_text(text)
        [(_, message)] = check(tmp_path, capsys, "E023")
        assert reason in message
    write_result(tmp_path, runs("pass", "pass"), name="demo", extra={"trial": "other"})
    assert "sits beside trial demo" in check(tmp_path, capsys, "E023")[0][1]


def test_this_repository_has_no_trial_result_problem():
    from ubiq.build import check as run_check

    assert [d for d in run_check(ROOT).diagnostics if d.code in ("E023", "W029")] == []


def test_the_spec_table_row_and_bullet_for_e023_state_the_same_causes():
    spec = (ROOT / "docs/spec.md").read_text()
    row = next(line for line in spec.splitlines() if line.startswith("| `E023`"))
    bullet = spec[spec.index("- `E023`"):].split("\n- `", 2)[0]
    for clause in ("no result file", "cannot be read", "grading its output again", "as many times as the trial runs it"):
        assert clause in row and clause in " ".join(bullet.split()), clause


def git(root, *args):
    done = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=root, check=True,
                          capture_output=True, text=True)
    return done.stdout.strip()


def history_repo(root):
    """A trial repository in git with two commits on main and a third on a side branch that main lacks."""
    trial_repo(root)
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "one")
    first = git(root, "rev-parse", "HEAD")
    git(root, "switch", "-qc", "side")
    (root / "side.txt").write_text("side\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "side")
    side = git(root, "rev-parse", "HEAD")
    git(root, "switch", "-q", "main")
    (root / "main.txt").write_text("main\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "two")
    return first, side


def test_a_result_at_a_commit_in_the_history_is_accepted(tmp_path, capsys):
    first, _ = history_repo(tmp_path)
    for commit in (first, git(tmp_path, "rev-parse", "HEAD")):
        write_result(tmp_path, runs("pass", "pass"), extra={"commit": commit})
        assert check(tmp_path, capsys, "E023", "W029") == []
        assert outcomes(index(tmp_path)) == {(TRIALS, "demo"): "passed"}


def test_a_result_at_a_commit_that_is_not_an_ancestor_is_e023_and_decides_nothing(tmp_path, capsys):
    _, side = history_repo(tmp_path)
    write_result(tmp_path, runs("pass", "pass"), extra={"commit": side})
    [(_, message)] = check(tmp_path, capsys, "E023")
    assert f"records commit {side[:12]}, which is not an ancestor of the checked commit" in message
    assert outcomes(index(tmp_path)) == {}
    assert "its result records commit" in attention(index(tmp_path))[0]


def test_a_result_at_a_commit_the_repository_lacks_is_e023(tmp_path, capsys):
    history_repo(tmp_path)
    write_result(tmp_path, runs("pass", "pass"))  # the commit is SHA, which no repository holds
    [(_, message)] = check(tmp_path, capsys, "E023")
    assert f"records commit {SHA[:12]}, which is not a commit of this repository" in message


def test_a_shallow_clone_that_lacks_the_commit_cannot_tell_and_reports_nothing(tmp_path, capsys):
    (tmp_path / "origin").mkdir()
    first, _ = history_repo(tmp_path / "origin")
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", "--depth", "1", f"file://{tmp_path / 'origin'}", str(clone))
    write_result(clone, runs("pass", "pass"), extra={"commit": first})
    assert check(clone, capsys, "E023") == []


def test_a_result_inside_a_larger_repository_is_not_compared_with_its_history(tmp_path, capsys):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "commit", "-q", "--allow-empty", "-m", "outer")
    inner = tmp_path / "inner"
    inner.mkdir()
    trial_repo(inner)
    write_result(inner, runs("pass", "pass"))
    assert check(inner, capsys, "E023") == []


def test_a_run_without_a_transcript_makes_the_result_unreadable(tmp_path, capsys):
    trial_repo(tmp_path)
    for broken in (None, {"sha256": "abc", "bytes": 5}, {"sha256": "0" * 64, "bytes": 0}, {"sha256": "0" * 64}):
        run_list = runs("pass", "pass")
        if broken is None:
            del run_list[0]["transcript"]
        else:
            run_list[0]["transcript"] = broken
        write_result(tmp_path, run_list)
        [(_, message)] = check(tmp_path, capsys, "E023")
        assert "needs a `transcript` for each run" in message
        assert outcomes(index(tmp_path)) == {}
