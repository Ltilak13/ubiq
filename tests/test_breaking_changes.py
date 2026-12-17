"""`ubiq impact --features`: breaking contract changes and failing scenarios, per feature (decision 0004)."""
import json
from pathlib import Path

from conftest import git
from test_feature_impact import repository, sidecar  # noqa: F401

from ubiq.cli import main
from ubiq.scenarios import RESULTS_VERSION


def contract(*params: tuple[str, bool], result: str = "int", errors: tuple[str, ...] = ()) -> str:
    """A sidecar for `demo.base.count`, whose parameters are `(name, required)` integers."""
    def prop(name: str, needed: bool) -> str:
        default = "" if needed else ', "x-python-default": "0"'
        return (f'        {name}: {{"x-python-kind": "positional-or-keyword", "type": "integer", '
                f'"x-python-type": "int"{default}}}\n')

    props = "".join(prop(n, r) for n, r in params)
    required = "[" + ", ".join(n for n, r in params if r) + "]"
    kind = {"int": "integer", "str": "string"}[result]
    failure = ('{"type": "string", "enum": [' + ", ".join(errors) + "]}") if errors else "false"
    return (sidecar("base", "count", "core").split("    params:")[0]
            + f"    params:\n      type: object\n      additionalProperties: false\n"
              f"      properties:\n{props or '        {}'}\n      required: {required}\n"
            + f'    result: {{"type": "{kind}", "x-python-type": "{result}"}}\n    errors: {failure}\n---\n')


def code(*params: tuple[str, bool], result: str = "int") -> str:
    args = ", ".join(f"{n}: int" + ("" if r else " = 0") for n, r in params)
    return f"def count({args}) -> {result}:\n    return {'1' if result == 'int' else repr('1')}\n"


def release(repository: Path, *params: tuple[str, bool]) -> None:  # noqa: F811
    """Give `count` these parameters on `main`, then branch, so the change under test is the next commit."""
    (repository / "src/demo/base.py").write_text(code(*params))
    (repository / "src/demo/base.md").write_text(contract(*params))
    git(repository, "commit", "-qam", "release")
    git(repository, "checkout", "-q", "-b", "change")


def report(root: Path, capsys, *args: str) -> dict:
    assert main(["impact", "--since", "main", "--features", "--root", str(root), "--json", *args]) == 0
    return json.loads(capsys.readouterr().out)


def test_a_removed_required_parameter_is_breaking_under_its_feature_and_its_dependents(repository, capsys):  # noqa: F811
    release(repository, ("step", True))
    (repository / "src/demo/base.py").write_text(code())
    (repository / "src/demo/base.md").write_text(contract())
    [found] = report(repository, capsys)["breaking"]
    assert (found["feature"], found["symbol"], found["change"], found["detail"]) == (
        "feature:core", "demo.base.count", "removed-parameter", "step")
    assert [d["feature"] for d in found["dependents"]] == ["feature:app", "feature:shell"]
    assert found["dependents"][1]["path"] == [
        {"kind": "requires", "from": "feature:core", "to": "feature:app"},
        {"kind": "requires", "from": "feature:app", "to": "feature:shell"}]


def test_each_change_that_breaks_a_caller_is_named_and_a_compatible_one_is_not(repository, capsys):  # noqa: F811
    release(repository, ("old", True), ("same", False), ("opt", False))
    head = (("opt", True), ("new", True), ("same", False), ("must", False))
    (repository / "src/demo/base.py").write_text(code(*head, result="str"))
    (repository / "src/demo/base.md").write_text(contract(*head, result="str", errors=("OSError",)))
    found = {(b["change"], b["detail"]) for b in report(repository, capsys)["breaking"]}
    assert found == {("removed-parameter", "old"), ("parameter-now-required", "opt"), ("added-required-parameter", "new"),
                     ("changed-result", ""), ("added-error", "OSError")}

    (repository / "src/demo/base.py").write_text(code(("old", True), ("same", False), ("opt", False), ("more", False)))
    (repository / "src/demo/base.md").write_text(contract(("old", True), ("same", False), ("opt", False), ("more", False)))
    assert report(repository, capsys)["breaking"] == []


def test_a_symbol_the_head_no_longer_registers_is_a_removed_symbol(repository, capsys):  # noqa: F811
    (repository / "src/demo/base.py").unlink()
    (repository / "src/demo/base.md").unlink()
    [found] = report(repository, capsys)["breaking"]
    assert (found["feature"], found["symbol"], found["change"]) == ("feature:core", "demo.base.count", "removed-symbol")
    assert [d["feature"] for d in found["dependents"]] == ["feature:app", "feature:shell"]  # read from the head's records


def results_file(root: Path, scenario: str, test: str) -> Path:
    path = root / "results.json"
    path.write_text(json.dumps({
        "version": RESULTS_VERSION, "execution_error": False,
        "results": [{"feature": "features/core.feature", "line": 4, "example": {}, "outcome": scenario}],
        "checks": [{"test": "tests/test_core.py::test_core", "outcome": test}]}))
    return path


def test_a_failing_scenario_is_reported_under_the_feature_that_owns_it(repository, capsys):  # noqa: F811
    path = results_file(repository, "failed", "passed")
    found = report(repository, capsys, "--results", str(path))
    [failed] = found["failing"]
    assert (failed["feature"], failed["kind"], failed["item"], failed["file"]) == (
        "feature:core", "scenario", "core", "features/core.feature")
    assert [d["feature"] for d in failed["dependents"]] == ["feature:app", "feature:shell"]
    assert found["features"] == [] and found["breaking"] == []  # the change itself involves nothing


def test_a_failing_cited_test_is_reported_and_passing_results_report_nothing(repository, capsys):  # noqa: F811
    [failed] = report(repository, capsys, "--results", str(results_file(repository, "passed", "failed")))["failing"]
    assert (failed["kind"], failed["item"]) == ("test", "tests/test_core.py::test_core")
    assert report(repository, capsys, "--results", str(results_file(repository, "passed", "passed")))["failing"] == []
    assert report(repository, capsys)["failing"] == []


def test_the_text_and_markdown_reports_name_the_breakage_and_a_bad_results_file_fails(repository, capsys):  # noqa: F811
    release(repository, ("step", True))
    (repository / "src/demo/base.py").write_text(code())
    (repository / "src/demo/base.md").write_text(contract())
    path = results_file(repository, "failed", "passed")
    base = ["impact", "--since", "main", "--features", "--root", str(repository), "--results", str(path)]
    assert main(base) == 0
    text = capsys.readouterr().out
    assert "breaking feature:core demo.base.count removed-parameter step  dependents: feature:app, feature:shell" in text
    assert "failing feature:core scenario core  dependents: feature:app" in text
    assert main([*base, "--markdown"]) == 0
    summary = capsys.readouterr().out
    assert "- `feature:core`: removed-parameter `step` of `demo.base.count`; depended on by `feature:app`" in summary
    assert "- `feature:core`: scenario `core` (`features/core.feature`); depended on by `feature:app`" in summary
    path.write_text("not json")
    assert main(base) == 2
    assert "--results" in capsys.readouterr().err
    assert main(["impact", "--since", "main", "--root", str(repository), "--results", str(path)]) == 2
    assert "--features" in capsys.readouterr().err


def test_a_symbol_removed_with_its_feature_is_still_a_removed_symbol(repository, capsys):  # noqa: F811
    (repository / "src/demo/base.py").unlink()
    (repository / "src/demo/base.md").unlink()
    (repository / "features/core.md").unlink()
    found = [b for b in report(repository, capsys)["breaking"] if b["symbol"] == "demo.base.count"]
    assert [(b["feature"], b["change"], b["dependents"]) for b in found] == [("feature:core", "removed-symbol", [])]


def test_a_feature_that_only_interacts_with_the_owner_is_not_its_dependent(repository, capsys):  # noqa: F811
    """`user` calls the symbol that `core` owns, so it is involved by a change, but it does not require `core`."""
    release(repository, ("step", True))
    (repository / "src/demo/base.py").write_text(code())
    (repository / "src/demo/base.md").write_text(contract())
    [found] = report(repository, capsys)["breaking"]
    assert "feature:user" not in [d["feature"] for d in found["dependents"]]


def test_a_feature_that_requires_an_interacting_feature_is_not_a_dependent(repository, capsys):  # noqa: F811
    (repository / "features/tail.md").write_text(
        "---\nname: tail\nrequires: [user]\n---\n\nThe tail feature.\n")
    git(repository, "add", "-A")
    git(repository, "commit", "-qm", "tail")
    path = results_file(repository, "failed", "passed")
    [failed] = report(repository, capsys, "--results", str(path))["failing"]
    assert [d["feature"] for d in failed["dependents"]] == ["feature:app", "feature:shell"]
