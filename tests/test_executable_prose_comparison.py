"""Replay Ubiq's side of the tool comparison on copies of the published inputs."""

import json
import shutil
from pathlib import Path

from ubiq.cli import main

FIXTURES = Path(__file__).parent / "fixtures/executable-prose"


def test_same_repositories_reproduce_comparison(tmp_path, capsys):
    def findings(root):
        status = main(["check", "--root", str(root), "--json"])
        report = json.loads(capsys.readouterr().out)
        errors = [(d["file"], d["line"], d["code"]) for d in report["diagnostics"] if d["severity"] == "error"]
        assert status == int(bool(errors))
        return errors

    agent = shutil.copytree(FIXTURES / "agent", tmp_path / "agent")
    assert main(["init", "--preset", "agent-config", "--root", str(agent)]) == 0
    capsys.readouterr()
    assert findings(agent) == [("notes/memory.md", 3, "E002")]
    (agent / ".ubiq/glossary/export.md").write_text("---\nterm: export manifest\n---\n")
    assert findings(agent) == []

    spec = shutil.copytree(FIXTURES / "spec-kit", tmp_path / "spec-kit")
    assert main(["init", "--preset", "spec-kit", "--root", str(spec)]) == 0
    capsys.readouterr()
    assert findings(spec) == [("specs/001-export/tasks.md", 3, "E006")]
    feature = spec / "specs/001-export"
    tasks = feature / "tasks.md"
    tasks.write_text(tasks.read_text().replace("FR-002", "FR-001"))
    (feature / "plan.md").unlink()
    assert findings(spec) == []
