"""Feature interactions are derived from records, never declared (decision 0004)."""
import json
from pathlib import Path

import pytest

from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]


def _sidecar(module: str, name: str, feature: str) -> str:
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


def _feature(name: str, codes: list[str], config: list[str]) -> str:
    return (f"---\nname: {name}\nrequires: []\ncodes: [{', '.join(codes)}]\n"
            f"config: [{', '.join(config)}]\n---\n\n{name.capitalize()}.\n")


@pytest.fixture
def repository(tmp_path):
    schema = ROOT / ".ubiq/schemas/symbol.json"
    (tmp_path / schema.name).write_bytes(schema.read_bytes())
    (tmp_path / "primitives.json").write_bytes((schema.parent / "primitives.json").read_bytes())
    (tmp_path / "ubiq.yaml").write_text(
        'glossary: [{glob: "features/*.md", term_field: name, ns: feature}]\n'
        'docs: ["*.md", "features/*.md"]\n'
        'symbols: {coverage: ["src/demo/*.py"]}\n'
        'schemas: [{schema: symbol.json, files: ["src/demo/*.md"], format: frontmatter}]\n'
    )
    features = tmp_path / "features"
    features.mkdir()
    (features / "alpha.md").write_text(_feature("alpha", ["E101"], []))
    (features / "beta.md").write_text(_feature("beta", [], ["sync.records"]))
    (features / "gamma.md").write_text(_feature("gamma", ["E101"], ["sync"]))
    (features / "lonely.md").write_text(_feature("lonely", ["E199"], ["alone"]))
    package = tmp_path / "src/demo"
    package.mkdir(parents=True)
    (package / "base.py").write_text("def count() -> int:\n    return 1\n")
    (package / "base.md").write_text(_sidecar("base", "count", "alpha"))
    (package / "user.py").write_text(
        "from .base import count\n\n\ndef total() -> int:\n    return count() + 1\n")
    (package / "user.md").write_text(_sidecar("user", "total", "beta"))
    return tmp_path


def graph(root: Path, capsys, *args: str) -> dict:
    assert main(["graph", *args, "--kind", "interacts", "--root", str(root), "--json"]) == 0
    return json.loads(capsys.readouterr().out)


def test_interaction_edges_are_derived_and_name_what_is_shared(repository, capsys):
    assert main(["check", "--root", str(repository)]) == 0
    capsys.readouterr()
    edges = graph(repository, capsys)["edges"]
    assert [(e["source"], e["target"], e["reason"]) for e in edges] == [
        ("feature:alpha", "feature:beta", "symbol demo.base.count"),
        ("feature:alpha", "feature:gamma", "code E101"),
        ("feature:beta", "feature:gamma", "config sync"),
    ]
    assert {e["kind"] for e in edges} == {"interacts"}
    assert (edges[0]["file"], edges[0]["line"]) == ("src/demo/user.py", 5)
    assert (edges[1]["file"], edges[1]["line"]) == ("features/alpha.md", 4)


def test_a_feature_that_shares_nothing_has_no_interactions(repository, capsys):
    assert graph(repository, capsys, "lonely")["count"] == 0
    assert graph(repository, capsys, "lonely", "--callers")["count"] == 0
    # Once beta stops using its symbol, alpha shares only its code with gamma.
    (repository / "src/demo/user.py").write_text("def total() -> int:\n    return 2\n")
    reasons = [e["reason"] for e in graph(repository, capsys, "alpha")["edges"]]
    assert reasons == ["code E101"]


def test_a_walk_from_a_feature_shows_every_interaction_it_has(repository, capsys):
    forward = graph(repository, capsys, "gamma")["edges"]
    assert [(e["source"], e["target"]) for e in forward] == [
        ("feature:gamma", "feature:alpha"), ("feature:gamma", "feature:beta")]
    callers = graph(repository, capsys, "gamma", "--callers")["edges"]
    assert [(e["source"], e["target"]) for e in callers] == [
        ("feature:alpha", "feature:gamma"), ("feature:beta", "feature:gamma")]


def test_interaction_output_is_deterministic(repository, capsys):
    runs = []
    for _ in range(2):
        assert main(["graph", "--kind", "interacts", "--root", str(repository)]) == 0
        runs.append(capsys.readouterr().out)
    assert runs[0] == runs[1]
    assert runs[0].splitlines()[0] == ("feature:alpha -interacts-> feature:beta  "
                                       "src/demo/user.py:5  shares symbol demo.base.count")


def test_a_marked_mermaid_block_draws_interactions(repository, capsys):
    assert main(["graph", "--kind", "interacts", "--format", "mermaid", "--root", str(repository)]) == 0
    chart = capsys.readouterr().out
    assert "  alpha --- beta\n" in chart and "-->" not in chart
    (repository / "map.md").write_text(
        "# Map\n\n<!-- ubiq:graph kind=interacts -->\n```mermaid\n" + chart + "```\n<!-- /ubiq:graph -->\n")
    assert main(["check", "--root", str(repository)]) == 0
    capsys.readouterr()
    (repository / "features/lonely.md").write_text(_feature("lonely", ["E101"], ["alone"]))
    assert main(["check", "--root", str(repository), "--json"]) == 0
    assert "W009" in capsys.readouterr().out
