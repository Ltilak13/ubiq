"""Generated blocks are regenerated on a pull request, so a web edit needs no checkout."""
import hashlib
import importlib.util
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/regenerate_blocks.py"


def load():
    spec = importlib.util.spec_from_file_location("regenerate_blocks", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def evidence(tmp_path, pinned):
    record = tmp_path / ".ubiq/knowledge/governance.yaml"
    record.parent.mkdir(parents=True)
    record.write_text(yaml.safe_dump({"goals": [{"id": name, "evidence": [{"path": name, "sha256": digest}]}
                                                for name, digest in pinned.items()]}))
    return record


def test_a_hash_that_was_current_follows_the_regenerated_file(tmp_path):
    (tmp_path / "goal.md").write_text("old block\n")
    record = evidence(tmp_path, {"goal.md": sha("old block\n")})
    refreshed = load().regenerate(tmp_path, lambda root: (root / "goal.md").write_text("new block\n"))
    assert refreshed == ["goal.md"]
    assert sha("new block\n") in record.read_text() and sha("old block\n") not in record.read_text()


def test_a_hash_a_person_left_stale_is_not_refreshed(tmp_path):
    """The script vouches only for its own change: an edited file still needs a review (E010)."""
    (tmp_path / "goal.md").write_text("a person edited this\n")
    record = evidence(tmp_path, {"goal.md": sha("the reviewed text\n")})
    before = record.read_text()
    refreshed = load().regenerate(tmp_path, lambda root: (root / "goal.md").write_text("edited and regenerated\n"))
    assert refreshed == [] and record.read_text() == before


def test_a_file_the_rewrite_leaves_alone_keeps_its_hash(tmp_path):
    (tmp_path / "goal.md").write_text("current\n")
    record = evidence(tmp_path, {"goal.md": sha("current\n")})
    before = record.read_text()
    assert load().regenerate(tmp_path, lambda root: None) == [] and record.read_text() == before


def test_the_script_leaves_this_repository_unchanged():
    """Every generated block here is current, and the script runs the real commands to find out."""
    def status():
        return subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True, check=False).stdout
    before = status()
    done = subprocess.run([sys.executable, str(SCRIPT), str(ROOT)], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    assert status() == before and "refreshed evidence hash" not in done.stdout


def test_the_workflow_pushes_with_an_app_token_to_same_repository_pull_requests():
    workflow = yaml.load((ROOT / ".github/workflows/regenerate-blocks.yml").read_text(), Loader=yaml.BaseLoader)
    assert set(workflow["on"]) == {"pull_request"}
    assert workflow["permissions"] == {"contents": "read"}  # the workflow's own token cannot push
    job = workflow["jobs"]["regenerate"]
    assert "github.event.pull_request.head.repo.full_name == github.repository" in job["if"]
    assert "vars.UBIQ_APP_ID != ''" in job["if"]
    app, checkout, *rest = job["steps"]
    assert app["uses"].startswith("actions/create-github-app-token@")
    assert checkout["with"]["token"] == "${{ steps.app.outputs.token }}"
    assert checkout["with"]["ref"] == "${{ github.event.pull_request.head.ref }}"
    commands = [step.get("run", "") for step in rest]
    assert "python scripts/regenerate_blocks.py" in commands
    assert "git diff --quiet" in commands[-1] and "git push" in commands[-1]
    # A branch name or title in a script is an injection: only fixed text and env reach the shell.
    assert all("${{" not in command for command in commands)
