"""Scorecards derive observations and check their managed view."""
import json
from pathlib import Path

import pytest

from ubiq import adoption
from ubiq.adoption import measure, source_stamp
from ubiq.build import build
from ubiq.cli import main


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


def _view_row(name, measured, total, warnings=None):
    return {"feature": name, "status": "observed", "reason": None, "observations": 1, "configured": True,
            "warnings": warnings or {},
            "scope": {"measured": measured, "total": total, "unit": "typed files"} if total is not None else None}


def test_view_shows_counts_but_stays_stable_across_them(tmp_path):
    def report(typed, edges, warnings, revision):
        return {"features": [_view_row("typed-coverage", typed, typed), _view_row("composition-edges", edges, 25),
                             _view_row("markdown-references", None, None, {"W002": warnings})],
                "source": {"feature_revision": revision}}
    before = adoption.render(report(117, 17, 0, "a" * 40), tmp_path)
    after = adoption.render(report(118, 18, 9, "b" * 40), tmp_path)
    assert "| all 117 typed files |" in before
    assert "| 17/25 typed files |" in before
    assert "| present, 0 W002 warnings |" in before
    assert "**3 shipped features:** 3 observed." in before
    assert "/blob/main/src/ubiq/features/" in before and "a" * 40 not in before
    assert before != after and adoption.stable(before) == adoption.stable(after)


def test_view_keeps_all_some_and_none_distinct_without_counts(tmp_path):
    view = adoption.render({"features": [_view_row("a", 6, 6), _view_row("b", 0, 6), _view_row("c", 4, 6),
                                         {**_view_row("d", None, None), "unit": "terms", "observations": 12}]},
                           tmp_path)
    assert "| all 6 typed files |" in view
    assert "| none of 6 typed files |" in view
    assert "| 4/6 typed files |" in view
    assert "| 12 terms |" in view
    rows = adoption.stable(view).splitlines()[4:7]
    assert len({row.split("|")[3] for row in rows}) == 3


def test_check_ignores_count_drift_but_flags_status_change(tmp_path, capsys):
    root = _committed_glossary(tmp_path, 'glossary: ["glossary/*.md"]\ndocs: ["*.md"]\n'
                                         'adoption: {readme: adoption.md}\n')
    (root / "adoption.md").write_text("<!-- ubiq:adoption:start -->\n<!-- ubiq:adoption:end -->\n")
    assert main(["adoption", "--root", str(root), "--write"]) == 0
    assert "| 1 terms |" in (root / "adoption.md").read_text()
    (root / "glossary/other.md").write_text("---\nterm: other\n---\n")
    assert main(["check", "--root", str(root), "--json"]) == 0
    capsys.readouterr()
    (root / "glossary/word.md").unlink()
    (root / "glossary/other.md").unlink()
    (root / "README.md").write_text("Plain.\n")
    assert main(["check", "--root", str(root), "--json"]) == 1
    assert "adoption block is stale" in capsys.readouterr().out


def test_warning_counts_match_check(tmp_path, capsys):
    from test_ubiq import make_repo
    root = tmp_path / "project"
    root.mkdir()
    make_repo(root, {"session.md": "---\nterm: session\n---\n", "play.md": "Plain.\n"}, {"doc.md": "Hi.\n"},
              config='glossary: ["glossary/*.md"]\ndocs: ["**/*.md"]\nunlinked_mentions: warn\n')
    # Overlay sources and dependency prose outside the root are not this repository's to link.
    (root / ".ubiq/overlays").mkdir(parents=True)
    (root / ".ubiq/overlays/play.md").write_text(
        "---\nsource: glossary/play.md\nterm: play\n---\n\nA session begins.\n")
    (tmp_path / "upstream").mkdir()
    (tmp_path / "upstream/notes.md").write_text("A session ends.\n")
    (root / "dependency").symlink_to(tmp_path / "upstream", target_is_directory=True)
    main(["check", "--root", str(root), "--json"])
    checked = sum(d["code"] == "W002" for d in json.loads(capsys.readouterr().out)["diagnostics"])
    main(["adoption", "--root", str(root), "--json"])
    report = json.loads(capsys.readouterr().out)
    row = next(row for row in report["features"] if row["feature"] == "markdown-references")
    assert row["warnings"] == {"W002": checked} == {"W002": 0}



def _adoption_since(root, capsys):
    capsys.readouterr()
    assert main(["adoption", "--root", str(root), "--since", "HEAD", "--json"]) == 0
    return {item["feature"] for item in json.loads(capsys.readouterr().out)["changes"]}


def _committed_glossary(tmp_path, config='glossary: ["glossary/*.md"]\ndocs: ["*.md"]\n'):
    from test_coverage import git
    (tmp_path / "ubiq.yaml").write_text(config)
    (tmp_path / "glossary").mkdir()
    (tmp_path / "glossary/word.md").write_text("---\nterm: word\n---\n")
    (tmp_path / "README.md").write_text("See [[word]].\n")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "base")
    return tmp_path


def test_since_ignores_features_whose_counts_alone_changed(tmp_path, capsys):
    root = _committed_glossary(tmp_path)
    (root / "glossary/other.md").write_text("---\nterm: other\n---\n")
    (root / "README.md").write_text("See [[word]] and [[other]].\n")
    assert _adoption_since(root, capsys) == set()


def test_since_lists_a_feature_whose_configuration_changed(tmp_path, capsys):
    root = _committed_glossary(tmp_path, 'glossary: ["glossary/*.md"]\ndocs: ["*.md"]\nunlinked_mentions: off\n')
    (root / "ubiq.yaml").write_text('glossary: ["glossary/*.md"]\ndocs: ["*.md"]\nunlinked_mentions: warn\n')
    assert _adoption_since(root, capsys) == {"markdown-references"}


def test_since_lists_a_feature_whose_status_changed(tmp_path, capsys):
    root = _committed_glossary(tmp_path)
    (root / "glossary/word.md").unlink()
    (root / "README.md").write_text("Plain.\n")
    assert _adoption_since(root, capsys) == {"glossary"}


def test_since_ignores_a_feature_whose_exemption_reason_alone_changed():
    from ubiq.adoption import changes
    row = {"feature": "glossary", "status": "not applicable", "scope": None,
           "configured": [], "warnings": None, "reason": "No terms here."}
    reworded = {**row, "reason": "This repository defines no terms."}
    assert changes({"features": [row]}, {"features": [reworded]}) == []


@pytest.mark.parametrize("frontmatter", ["name: [unclosed\n", "name: a\n1: b\n"], ids=["invalid-yaml", "int-key"])
def test_unreadable_schema_bound_record_is_e009_not_a_crash(tmp_path, capsys, frontmatter):
    (tmp_path / "ubiq.yaml").write_text(
        'glossary: []\ndocs: []\nadoption: {readme: README.md}\n'
        'schemas:\n  - files: ["f/*.md"]\n    schema: .ubiq/schemas/f.json\n    format: frontmatter\n'
        'sync:\n  repo: o/r\n  records:\n    - {glob: "g/*-goal.md", kind: goal}\n')
    (tmp_path / ".ubiq/schemas").mkdir(parents=True)
    (tmp_path / ".ubiq/schemas/f.json").write_text(json.dumps({"type": "object"}))
    (tmp_path / "f").mkdir()
    (tmp_path / "f/a.md").write_text(f"---\n{frontmatter}---\n")
    (tmp_path / "README.md").write_text("# Test\n\n<!-- ubiq:adoption:start -->\n<!-- ubiq:adoption:end -->\n")
    assert main(["check", "--root", str(tmp_path), "--json"]) == 1
    codes = {(d["code"], d["file"]) for d in json.loads(capsys.readouterr().out)["diagnostics"]}
    assert ("E009", "f/a.md") in codes


def test_unknown_row_cites_the_criterion_that_proves_it(tmp_path):
    row = {**_view_row("overlap", None, None), "observations": 0, "configured": [], "criterion": "AC17", "scenario": True}
    view = adoption.render({"features": [row, {**row, "feature": "other", "criterion": None, "scenario": False}]},
                           tmp_path)
    assert "criterion AC17 proves it with a scenario" in view
    assert "| No use observed in files |" in view
    assert '"unknown" means' in view


def test_precommit_config_rewrites_the_scorecard():
    import yaml
    config = yaml.safe_load((Path(__file__).parents[1] / ".pre-commit-config.yaml").read_text())
    entries = {hook["entry"] for repo in config["repos"] for hook in repo["hooks"] if "entry" in hook}
    assert "ubiq adoption --write" in entries
