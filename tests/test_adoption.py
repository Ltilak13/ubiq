"""Scorecards derive observations and check their managed view."""
import json

from ubiq.adoption import measure, source_stamp
from ubiq.cli import build, main


def test_opt_in_view_is_written_and_detects_stale_content(tmp_path, capsys):
    (tmp_path / "ubiq.yaml").write_text('glossary: []\ndocs: ["README.md"]\nadoption: {readme: README.md}\n')
    readme = tmp_path / "README.md"
    readme.write_text("# Test\n\n<!-- ubiq:adoption:start -->\n<!-- ubiq:adoption:end -->\n")
    assert main(["adoption", "--root", str(tmp_path), "--write"]) == 0
    assert "| Feature | Status |" in readme.read_text()
    assert main(["check", "--root", str(tmp_path), "--json"]) == 0
    capsys.readouterr()
    readme.write_text(readme.read_text().replace("| Feature | Status |", "| stale | Status |"))
    assert main(["check", "--root", str(tmp_path), "--json"]) == 1
    assert "E018" in capsys.readouterr().out


def test_missing_markers_fail_closed_and_unconfigured_command_is_available(tmp_path, capsys):
    (tmp_path / "ubiq.yaml").write_text('glossary: []\ndocs: []\n')
    assert main(["adoption", "--root", str(tmp_path), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["features"] and all(row["proof"] == "unavailable" for row in report["features"])
    (tmp_path / "README.md").write_text("# No markers\n")
    (tmp_path / "ubiq.yaml").write_text('glossary: []\ndocs: []\nadoption: {readme: README.md}\n')
    assert main(["adoption", "--root", str(tmp_path), "--write"]) == 2


def test_source_stamp_tracks_actual_changes(tmp_path):
    import subprocess
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    path = tmp_path / "file.md"
    path.write_text("before")
    before = source_stamp(tmp_path)
    path.write_text("after")
    assert before and source_stamp(tmp_path) != before


def test_goal_exemption_conflicts_with_observed_use(tmp_path, capsys):
    (tmp_path / "ubiq.yaml").write_text(
        'glossary: ["glossary/*.md"]\ndocs: []\nadoption: {goal: goal.md}\n')
    (tmp_path / "glossary").mkdir()
    (tmp_path / "glossary/word.md").write_text("---\nterm: word\n---\n")
    (tmp_path / "goal.md").write_text(
        '---\ncriteria:\n  AC1: {scenario: true, adopts: glossary, exemption_reason: no records}\n---\n')
    assert main(["adoption", "--root", str(tmp_path), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert next(row for row in report["features"] if row["feature"] == "glossary")["contradiction"]
    assert "glossary: exemption conflicts with repository evidence" in report["errors"]


def test_importing_repository_keeps_its_own_references_local(tmp_path):
    (tmp_path / "ubiq.yaml").write_text('glossary: ["glossary/*.md"]\ndocs: ["README.md"]\n')
    (tmp_path / "glossary").mkdir()
    (tmp_path / "glossary/word.md").write_text("---\nterm: word\n---\n")
    (tmp_path / "README.md").write_text("See [[word]].\n")
    built = build(tmp_path, _namespace="dependency")
    assert any(ref.resolve(built.glossary) for ref in built.refs)
    row = next(row for row in measure(built)["features"] if row["feature"] == "cross-repository-composition")
    assert row["observations"] == 0


def test_source_stamp_tracks_symlink_target(tmp_path):
    import subprocess
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    link = tmp_path / "linked"
    link.symlink_to("missing-one", target_is_directory=True)
    before = source_stamp(tmp_path)
    link.unlink()
    link.symlink_to("missing-two", target_is_directory=True)
    assert before and source_stamp(tmp_path) != before
