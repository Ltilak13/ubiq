"""scripts/run_trial.py runs a trial outside the checkout and writes a result that `ubiq check` accepts."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from test_trial_results import BAD, GOOD, KEY, check, trial_repo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import run_trial

AGENT = '''
import json, os, sys
from pathlib import Path

log = Path(os.environ["AGENT_LOG"])
with log.open("a") as out:
    out.write(json.dumps({
        "cwd": os.getcwd(), "git": Path(".git").exists(), "seeded": Path("records/seeded.md").exists(), "prompt": sys.stdin.read(),
        "task": Path(os.environ["UBIQ_TRIAL_TASK"]).read_text(),
        "skill": sorted(p.name for p in Path(os.environ["UBIQ_TRIAL_SKILL"]).iterdir()),
        "docs": sorted(str(p) for p in Path(os.environ["UBIQ_TRIAL_DOCS"]).rglob("*.md")),
        "commands": Path(os.environ["UBIQ_TRIAL_COMMANDS"]).read_text().split(),
    }) + "\\n")
mode = os.environ["AGENT_MODE"]
print("agent transcript", mode)
if mode == "good":
    Path("records/new.md").write_text("---\\nname: new\\n---\\n")
elif mode == "bad":
    Path("records/new.md").write_text("---\\nnick: new\\n---\\n")
elif mode == "answers":
    Path("answers.json").write_text(json.dumps({"answers": {"q1": "alpha", "q2": ["a", "b"]}}))
'''


def committed(root):
    for args in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    return root


def run(root, monkeypatch, tmp_path, mode, *extra):
    script = tmp_path / "agent.py"
    script.write_text(AGENT)
    monkeypatch.setenv("AGENT_LOG", str(tmp_path / "agent.log"))
    monkeypatch.setenv("AGENT_MODE", mode)
    scratch = tmp_path / "scratch"
    return run_trial.main(["demo", "--root", str(root), "--agent", f"{sys.executable} {script}", "--model", "fake",
                           "--no-install", "--scratch", str(scratch), *extra])


def log(tmp_path):
    return [json.loads(line) for line in (tmp_path / "agent.log").read_text().splitlines()]


def test_a_passing_trial_writes_a_result_that_ubiq_check_accepts(tmp_path, monkeypatch, capsys):
    root = tmp_path / "repo"
    root.mkdir()
    committed(trial_repo(root))
    assert run(root, monkeypatch, tmp_path, "good") == 0
    result = json.loads((root / "trials/demo.result.json").read_text())
    assert result["agent"] == {"command": result["agent"]["command"], "model": "fake"}
    assert len(result["commit"]) == 40 and [r["verdict"] for r in result["runs"]] == ["pass", "pass"]
    assert result["runs"][0]["output"] == {"files": {"records/new.md": "---\nname: new\n---\n"}}
    capsys.readouterr()
    assert check(root, capsys, "E023", "W029", "E009") == []


def test_each_run_records_the_digest_and_size_of_the_agents_transcript(tmp_path, monkeypatch, capsys):
    root = tmp_path / "repo"
    root.mkdir()
    committed(trial_repo(root))
    assert run(root, monkeypatch, tmp_path, "good") == 0
    for entry in json.loads((root / "trials/demo.result.json").read_text())["runs"]:
        assert entry["transcript"] == {"sha256": hashlib.sha256(b"agent transcript good\n").hexdigest(),
                                       "bytes": len(b"agent transcript good\n")}
    assert "agent transcript good" in capsys.readouterr().err


def test_an_agent_command_that_writes_nothing_leaves_no_result(tmp_path, capsys):
    root = tmp_path / "repo"
    root.mkdir()
    committed(trial_repo(root))
    assert run_trial.main(["demo", "--root", str(root), "--agent", "true", "--no-install"]) == 2
    assert "wrote nothing for go run 1" in capsys.readouterr().err
    assert not (root / "trials/demo.result.json").exists()


def test_each_run_works_in_a_fresh_copy_of_the_fixture_outside_the_checkout(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir()
    committed(trial_repo(root))
    run(root, monkeypatch, tmp_path, "good")
    runs = log(tmp_path)
    assert len(runs) == 2 and len({r["cwd"] for r in runs}) == 2
    for entry in runs:
        cwd = Path(entry["cwd"]).resolve()
        assert not cwd.is_relative_to(root.resolve()) and not entry["git"]
        assert cwd.is_relative_to((tmp_path / "scratch").resolve())
    first = runs[0]
    assert "Do it." in first["prompt"] and "Reader." in first["prompt"] and "Skill." in first["prompt"]
    assert first["task"] == "Do it.\n" and first["skill"] == ["SKILL.md"] and first["commands"] == ["ubiq"]
    assert [Path(d).parts[-2:] for d in first["docs"]] == [("docs", "page.md")]


def test_a_failing_trial_still_writes_its_result_and_exits_1(tmp_path, monkeypatch, capsys):
    root = tmp_path / "repo"
    root.mkdir()
    committed(trial_repo(root))
    assert run(root, monkeypatch, tmp_path, "bad") == 1
    result = json.loads((root / "trials/demo.result.json").read_text())
    assert [r["verdict"] for r in result["runs"]] == ["fail", "fail"]
    capsys.readouterr()
    assert check(root, capsys, "E023", "W029") == []


def test_a_key_trial_reads_the_answers_the_agent_writes(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir()
    committed(trial_repo(root, grader=KEY))
    assert run(root, monkeypatch, tmp_path, "answers") == 0
    assert json.loads((root / "trials/demo.result.json").read_text())["runs"][0]["output"] == {
        "answers": {"q1": "alpha", "q2": ["a", "b"]}}
    assert run(root, monkeypatch, tmp_path, "none") == 1  # no answers.json: every run fails


def test_a_scratch_directory_inside_the_checkout_is_refused(tmp_path, monkeypatch, capsys):
    root = tmp_path / "repo"
    root.mkdir()
    committed(trial_repo(root))
    assert run(root, monkeypatch, tmp_path, "good", "--scratch", str(root / "inside")) == 2
    assert "outside the checkout" in capsys.readouterr().err
    assert not (root / "trials/demo.result.json").exists()


def test_an_unknown_trial_is_exit_2(tmp_path, capsys):
    root = tmp_path / "repo"
    root.mkdir()
    committed(trial_repo(root))
    assert run_trial.main(["nope", "--root", str(root), "--agent", "true", "--no-install"]) == 2
    assert "no trial record named nope" in capsys.readouterr().err


@pytest.mark.parametrize("text", [GOOD, BAD])
def test_the_runner_records_only_files_the_agent_added_or_changed(tmp_path, text):
    (tmp_path / "keep.md").write_text(GOOD)
    before = run_trial.snapshot(tmp_path)
    (tmp_path / "new.md").write_text(text)
    (tmp_path / run_trial.ENVIRONMENT).mkdir()
    (tmp_path / run_trial.ENVIRONMENT / "prompt.md").write_text("x")
    assert run_trial.changed_files(tmp_path, before) == {"new.md": text}


def test_ubiq_is_installed_once_into_a_virtual_environment_outside_the_checkout(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(run_trial.subprocess, "run", lambda command, **kwargs: calls.append(command))
    bin_dir = run_trial.install_ubiq(tmp_path, "/some/checkout")
    assert bin_dir == tmp_path / "venv" / "bin"
    assert calls[0][1:] == ["-m", "venv", str(tmp_path / "venv")]
    assert calls[1] == [str(tmp_path / "venv/bin/python"), "-m", "pip", "install", "-q", "/some/checkout"]


def test_a_task_seed_is_written_into_the_copy_and_graded_again_with_the_output(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir()
    trial_repo(root)
    seed = "    seed:\n      records/seeded.md: |\n        ---\n        nick: bad\n        ---\n"
    text = (root / "trials/demo.md").read_text().replace("    prompt: Do it.\n", f"    prompt: Do it.\n{seed}")
    (root / "trials/demo.md").write_text(text)
    committed(root)
    assert run(root, monkeypatch, tmp_path, "good") == 1  # the agent leaves the seeded record broken
    runs = json.loads((root / "trials/demo.result.json").read_text())["runs"]
    assert [r["verdict"] for r in runs] == ["fail", "fail"]
    assert set(runs[0]["output"]["files"]) == {"records/new.md"}
    assert [entry["seeded"] for entry in log(tmp_path)] == [True, True]
