"""`ubiq impact --features`: the features a change involves, and what to run (decision 0004)."""
import json
import subprocess
from pathlib import Path

import pytest
import yaml

from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]

CONFIG = (
    'glossary: [{glob: "features/*.md", term_field: name, ns: feature}]\n'
    'docs: ["features/*.md"]\n'
    'symbols: {coverage: ["src/demo/*.py"]}\n'
)


def sidecar(module: str, name: str, feature: str) -> str:
    return (
        "---\n"
        "symbols:\n"
        f"  {name}:\n"
        f"    id: symbol:demo.{module}.{name}\n"
        f"    term: {name}\n"
        "    form: bound\n"
        f"    feature: {feature}\n"
        f"    scenarios: [tests/test_{module}.py::test_{name}]\n"
        "    params: {type: object, properties: {}}\n"
        "    result: {type: integer, x-python-type: int}\n"
        "    errors: false\n"
        "---\n"
    )


def feature(name: str, requires: str = "", extra: str = "") -> str:
    return f"---\nname: {name}\nrequires: [{requires}]\ncodes: []\nconfig: []\n{extra}---\n\n{name}.\n"


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
         "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
        cwd=root, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repository(tmp_path):
    """core <- app <- shell through requires; user interacts with core; lonely shares nothing."""
    files = {
        "ubiq.yaml": CONFIG,
        "features/core.md": feature("core", extra="checks: [tests/test_core.py::test_core]\nscenario: true\n"),
        "features/core.feature": ("Feature: Core\n\n  @core\n  Scenario: Core counts\n"
                                  "    When I count\n    Then I get one\n"),
        "features/app.md": feature("app", "core"),
        "features/shell.md": feature("shell", "app"),
        "features/user.md": feature("user"),
        "features/lonely.md": feature("lonely"),
        "src/demo/base.py": "def count() -> int:\n    return 1\n",
        "src/demo/base.md": sidecar("base", "count", "core"),
        "src/demo/user.py": "from .base import count\n\n\ndef total() -> int:\n    return count() + 1\n",
        "src/demo/user.md": sidecar("user", "total", "user"),
    }
    for name, body in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(body)
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "base")
    return tmp_path


def impact(root: Path, capsys, *args: str) -> list[dict]:
    assert main(["impact", "--since", "main", "--features", "--root", str(root), "--json", *args]) == 0
    return json.loads(capsys.readouterr().out)["features"]


def test_a_changed_symbol_lists_its_feature_as_direct_and_dependents_as_indirect_with_the_path(
        repository, capsys):
    (repository / "src/demo/base.py").write_text("def count() -> int:\n    return 2\n")
    found = {f["name"]: f for f in impact(repository, capsys)}
    assert list(found) == ["core", "app", "user", "shell"]
    assert found["core"]["involvement"] == "direct"
    assert found["core"]["causes"] == [
        {"kind": "symbol", "item": "demo.base.count", "file": "src/demo/base.py", "side": "head"}]
    assert found["app"]["involvement"] == "indirect"
    assert found["app"]["path"] == [{"kind": "requires", "from": "feature:core", "to": "feature:app"}]
    assert found["user"]["path"] == [{"kind": "interacts", "from": "feature:core", "to": "feature:user",
                                      "reason": "symbol demo.base.count"}]
    assert [hop["to"] for hop in found["shell"]["path"]] == ["feature:app", "feature:shell"]
    assert "lonely" not in found
    assert [f["name"] for f in impact(repository, capsys, "--depth", "1")] == ["core", "app", "user"]

    assert main(["impact", "--since", "main", "--features", "--root", str(repository)]) == 0
    text = capsys.readouterr().out.splitlines()
    assert "direct feature:core  symbol demo.base.count" in text
    assert "indirect feature:shell  feature:core <-requires- feature:app <-requires- feature:shell" in text


def test_a_change_outside_any_symbol_involves_no_feature(repository, capsys):
    (repository / "src/demo/base.py").write_text("def count() -> int:\n    return 1\n\n\nLIMIT = 3\n")
    (repository / "notes.txt").write_text("unrelated\n")
    assert impact(repository, capsys) == []


def test_a_removed_symbol_and_an_edited_feature_record_are_direct(repository, capsys):
    (repository / "src/demo/user.py").unlink()
    (repository / "src/demo/user.md").unlink()
    (repository / "features/lonely.md").write_text(feature("lonely") + "More.\n")
    found = {f["name"]: f for f in impact(repository, capsys)}
    assert found["user"]["causes"][0] == {"kind": "symbol", "item": "demo.user.total",
                                          "file": "src/demo/user.py", "side": "baseline"}
    assert found["lonely"]["causes"] == [{"kind": "record", "item": "features/lonely.md",
                                          "file": "features/lonely.md", "side": "head"}]
    assert found["user"]["involvement"] == found["lonely"]["involvement"] == "direct"


def test_the_report_lists_the_scenarios_and_tests_of_every_involved_feature(repository, capsys):
    (repository / "src/demo/user.md").write_text(sidecar("user", "total", "user").replace(
        "test_total]", "test_total, tests/test_user.py::test_more]"))
    found = {f["name"]: f for f in impact(repository, capsys)}
    assert list(found) == ["user", "core", "app", "shell"]
    assert found["user"]["tests"] == ["tests/test_user.py::test_more", "tests/test_user.py::test_total"]
    assert found["core"]["tests"] == ["tests/test_base.py::test_count", "tests/test_core.py::test_core"]
    assert found["core"]["scenarios"] == [{"file": "features/core.feature", "line": 4, "name": "Core counts"}]
    assert found["app"]["tests"] == found["app"]["scenarios"] == []

    assert main(["impact", "--since", "main", "--features", "--markdown", "--root", str(repository)]) == 0
    summary = capsys.readouterr().out
    assert "| `core` | indirect | feature:user -interacts-> feature:core (shares symbol demo.base.count) |" in summary
    assert "- `tests/test_core.py::test_core`" in summary
    assert "- Core counts (`features/core.feature:4`)" in summary


def test_ci_shows_the_feature_report_on_pull_requests_without_failing_the_job():
    workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    steps = [(name, step) for name, job in workflow["jobs"].items() for step in job.get("steps", [])
             if "--features" in step.get("run", "")]
    assert len(steps) == 1
    name, step = steps[0]
    assert "ubiq impact --since" in step["run"] and "--markdown" in step["run"]
    assert '"$GITHUB_STEP_SUMMARY"' in step["run"]
    assert step["if"] == "github.event_name == 'pull_request'"
    assert step["continue-on-error"] is True
    checkout = workflow["jobs"][name]["steps"][0]
    assert checkout["with"]["fetch-depth"] == 0


def test_impact_flags_a_change_that_involves_both_conflicting_features(repository, capsys):
    for name, other in (("core", "user"), ("user", "core")):
        path = repository / f"features/{name}.md"
        path.write_text(path.read_text().replace("codes: []", f"conflicts_with: [{other}]\ncodes: []"))
    (repository / "features/lonely.md").write_text(feature("lonely", extra="conflicts_with: [app]\n"))
    git(repository, "commit", "-qam", "declare conflicts")
    assert main(["impact", "--since", "main", "--features", "--root", str(repository), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["conflicts"] == []

    (repository / "src/demo/base.py").write_text("def count() -> int:\n    return 2\n")
    assert main(["impact", "--since", "main", "--features", "--root", str(repository), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["conflicts"] == [
        {"features": ["feature:core", "feature:user"], "file": "features/core.md", "line": 4}]
    assert main(["impact", "--since", "main", "--features", "--root", str(repository)]) == 0
    assert "conflict feature:core feature:user  features/core.md:4" in capsys.readouterr().out
    assert main(["impact", "--since", "main", "--features", "--markdown", "--root", str(repository)]) == 0
    assert "- `feature:core` and `feature:user` (`features/core.md:4`)" in capsys.readouterr().out
