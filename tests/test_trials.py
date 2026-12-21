"""Trial and persona records, and their cross-record checks (E006, E022)."""
import json
import shutil
from pathlib import Path

from ubiq.cli import main
from ubiq.proof import TRIALS, judge

ROOT = Path(__file__).resolve().parents[1]
GOAL = ("---\nname: demo-goal\nstatus: active\nsummary: s\ncriteria:\n  AC1:\n    assessment: unassessed\n"
        "    support: []\n    gap: g\n  AC2:\n    trial: demo{trial}\n---\n\nGoal.\n")
TRIAL = ("---\nname: demo\nproves:\n  goal: demo-goal\n  criterion: {criterion}\npersona: reader\n"
         "skill: demo-skill\nfixture: {fixture}\ntasks:\n  - name: go\n    prompt: Do it.\ngrader:\n{grader}"
         "runs: {runs}\npass: {passes}\n---\n\nTrial.\n")
PERSONA = "---\nname: reader\nreads:\n  - {read}\ncommands:\n  - ubiq\n---\n\nReader.\n"
SKILL = "---\nname: demo-skill\ndescription: A skill.\n---\n\nSkill.\n"


def repo(root, *, criterion="AC2", fixture="fixture", grader="  kind: check\n", runs=3, passes=2,
         read="docs/page.md", goal_trial=""):
    """A repository with one goal, trial, persona, skill, and fixture; each argument breaks one link."""
    shutil.copytree(ROOT / ".ubiq/schemas", root / ".ubiq/schemas")
    for folder in ("goals", "trials", "personas", "skills/demo-skill", "fixture", "docs", "answers"):
        (root / folder).mkdir(parents=True)
    (root / "goals/demo-goal.md").write_text(GOAL.format(trial=goal_trial))
    (root / "trials/demo.md").write_text(TRIAL.format(criterion=criterion, fixture=fixture, grader=grader,
                                                       runs=runs, passes=passes))
    (root / "personas/reader.md").write_text(PERSONA.format(read=read))
    (root / "skills/demo-skill/SKILL.md").write_text(SKILL)
    (root / "docs/page.md").write_text("A page.\n")
    (root / "answers/key.json").write_text("{}\n")
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "goals/*-goal.md", term_field: name, ns: goal}\n'
        '  - {glob: "trials/*.md", term_field: name, ns: trial}\n'
        '  - {glob: "personas/*.md", term_field: name, ns: persona}\n'
        '  - {glob: "skills/*/SKILL.md", term_field: name, ns: skill}\n'
        'docs: ["docs/*.md"]\nschemas:\n'
        '  - {schema: .ubiq/schemas/goal.yaml, files: ["goals/*-goal.md"], format: frontmatter}\n'
        '  - {schema: .ubiq/schemas/trial.yaml, files: ["trials/*.md"], format: frontmatter}\n'
        '  - {schema: .ubiq/schemas/persona.yaml, files: ["personas/*.md"], format: frontmatter}\n'
        '  - {schema: .ubiq/schemas/skill.yaml, files: ["skills/*/SKILL.md"], format: frontmatter}\n'
        'sync:\n  repo: o/r\n  records:\n    - {glob: "goals/*-goal.md", kind: goal}\n')
    return root


def codes(root, capsys, *wanted):
    main(["check", "--root", str(root), "--json"])
    out = json.loads(capsys.readouterr().out)
    return [(Path(d["file"]).name, d["message"]) for d in out["diagnostics"] if d["code"] in wanted]


def test_a_consistent_trial_and_criterion_report_nothing(tmp_path, capsys):
    repo(tmp_path)
    assert codes(tmp_path, capsys, "E006", "E009", "E022") == []


def test_a_trial_that_proves_a_missing_criterion_is_e006(tmp_path, capsys):
    repo(tmp_path, criterion="AC9")
    [(name, message)] = codes(tmp_path, capsys, "E006")
    assert name == "demo.md" and "'AC9' names no criterion of demo-goal" in message


def test_a_criterion_that_names_a_missing_trial_is_e006(tmp_path, capsys):
    repo(tmp_path)
    (tmp_path / "goals/demo-goal.md").write_text(GOAL.format(trial="-gone"))
    [(name, message)] = codes(tmp_path, capsys, "E006")
    assert name == "demo-goal.md" and "demo-gone" in message


def test_a_trial_that_names_a_missing_persona_or_skill_is_e006(tmp_path, capsys):
    repo(tmp_path)
    text = (tmp_path / "trials/demo.md").read_text()
    (tmp_path / "trials/demo.md").write_text(text.replace("persona: reader", "persona: nobody")
                                             .replace("skill: demo-skill", "skill: no-skill"))
    messages = [message for _, message in codes(tmp_path, capsys, "E006")]
    assert any("nobody" in m for m in messages) and any("no-skill" in m for m in messages)


def test_a_missing_fixture_or_answer_key_is_e022(tmp_path, capsys):
    repo(tmp_path, fixture="nowhere", grader="  kind: key\n  key: answers/gone.json\n  rate: 0.8\n")
    messages = [message for _, message in codes(tmp_path, capsys, "E022")]
    assert any("fixture nowhere" in m for m in messages) and any("answers/gone.json" in m for m in messages)


def test_a_present_answer_key_passes(tmp_path, capsys):
    repo(tmp_path, grader="  kind: key\n  key: answers/key.json\n  rate: 0.8\n")
    assert codes(tmp_path, capsys, "E009", "E022") == []


def test_a_key_grader_without_a_key_and_a_check_grader_with_one_are_schema_errors(tmp_path, capsys):
    repo(tmp_path, grader="  kind: key\n")
    assert codes(tmp_path, capsys, "E009")
    other = tmp_path / "other"
    other.mkdir()
    repo(other, grader="  kind: check\n  key: answers/key.json\n")
    assert codes(other, capsys, "E009")


def test_a_trial_cannot_need_more_passing_runs_than_it_makes(tmp_path, capsys):
    repo(tmp_path, runs=2, passes=3)
    [(name, message)] = codes(tmp_path, capsys, "E022")
    assert name == "demo.md" and "needs 3 passing runs but makes 2" in message


def test_a_persona_that_reads_nothing_is_e022(tmp_path, capsys):
    repo(tmp_path, read="docs/gone.md")
    [(name, message)] = codes(tmp_path, capsys, "E022")
    assert name == "reader.md" and "docs/gone.md" in message


def test_a_criterion_that_names_a_trial_proving_another_criterion_is_e022(tmp_path, capsys):
    repo(tmp_path, criterion="AC1")
    [(name, message)] = codes(tmp_path, capsys, "E022")
    assert name == "demo-goal.md" and "criterion AC2 names trial demo, which proves demo-goal AC1" in message


def test_a_criterion_with_a_trial_stores_no_assessment(tmp_path, capsys):
    repo(tmp_path)
    text = (tmp_path / "goals/demo-goal.md").read_text().replace(
        "    trial: demo\n", "    trial: demo\n    assessment: met\n    support: []\n    gap: g\n")
    (tmp_path / "goals/demo-goal.md").write_text(text)
    assert codes(tmp_path, capsys, "E009")


def test_a_trial_criterion_is_proved_only_by_its_recorded_result():
    spec = {"trial": "demo"}
    assert judge(spec, "AC2", "g.feature", None).outcome is None
    assert judge(spec, "AC2", "g.feature", {}).outcome is None
    assert judge(spec, "AC2", "g.feature", {(TRIALS, "demo"): "failed"}).outcome == "failed"
    passed = judge(spec, "AC2", "g.feature", {(TRIALS, "demo"): "passed"}, "abc")
    assert passed.proved and "trial `demo`" in passed.text and "abc" in passed.text
    assert not judge({**spec, "scenario": True}, "AC2", "g.feature", {(TRIALS, "demo"): "passed"}).proved
