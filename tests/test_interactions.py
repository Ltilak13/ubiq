"""Feature interactions are derived from shared symbols, config keys, and codes."""
import json
from pathlib import Path

from ubiq.cli import main
from ubiq.interactions import Interaction, derive
from ubiq.plan import Feature
from ubiq.symbols import Symbol, SymbolRegistry, SymbolUse


def feature(name, codes=(), config=()):
    return Feature(name, f"{name} summary", codes=tuple(codes), config=tuple(config))


def symbol(module, name, owner):
    return Symbol(f"symbol:{module}.{name}", Path(f"{module}.py"), name, owner, (), Path(f"{module}.md"), 1)


def test_shared_config_and_codes_are_named():
    found = derive([feature("b", ["E001"], ["x.y"]), feature("a", ["E001"], ["x.y"]), feature("c", ["E002"])])
    assert found == [Interaction("a", "b", "code:E001"), Interaction("a", "b", "config:x.y")]


def test_isolated_feature_has_no_interactions():
    assert derive([feature("a", ["E001"], ["x"]), feature("b")]) == []


def test_symbol_use_links_user_and_owner():
    registry = SymbolRegistry(
        records=(symbol("pkg.a", "f", "alpha"), symbol("pkg.b", "g", "beta"), symbol("pkg.b", "h", "alpha")),
        uses=(SymbolUse("pkg.b", "pkg.a", "f"),),
    )
    assert derive([feature("alpha"), feature("beta")], registry) == [Interaction("alpha", "beta", "symbol:pkg.a.f")]


def make_repo(tmp_path, a_codes="[E001]", b_codes="[E001]"):
    (tmp_path / "ubiq.yaml").write_text('glossary: [{glob: "features/*.md", term_field: name, ns: feature}]\n'
                                        'docs: ["features/*.md"]\n')
    (tmp_path / "features").mkdir()
    for name, codes in (("beta", b_codes), ("alpha", a_codes), ("loner", "[]")):
        (tmp_path / f"features/{name}.md").write_text(
            f"---\nname: {name}\nrequires: []\ncodes: {codes}\nconfig: []\ndocs: docs/x.md\nsummary: s\n---\n\nBody.\n")


def graph(tmp_path, capsys, *argv):
    status = main(["graph", *argv, "--root", str(tmp_path), "--json"])
    return status, json.loads(capsys.readouterr().out)


def test_graph_lists_interactions_with_reason_and_is_deterministic(tmp_path, capsys):
    make_repo(tmp_path)
    _, first = graph(tmp_path, capsys, "--kind", "interacts")
    _, second = graph(tmp_path, capsys, "--kind", "interacts")
    assert first == second
    assert [(e["source"], e["target"], e["reason"]) for e in first["edges"]] == [
        ("feature:alpha", "feature:beta", "code:E001")]


def test_graph_without_the_kind_omits_interactions(tmp_path, capsys):
    make_repo(tmp_path)
    assert graph(tmp_path, capsys)[1]["edges"] == []


def test_target_without_interactions_shows_none(tmp_path, capsys):
    make_repo(tmp_path)
    assert graph(tmp_path, capsys, "loner", "--kind", "interacts")[1]["edges"] == []
    assert graph(tmp_path, capsys, "beta", "--kind", "interacts")[1]["count"] == 1


def test_mermaid_block_draws_interactions(tmp_path, capsys):
    make_repo(tmp_path)
    main(["graph", "--kind", "interacts", "--format", "mermaid", "--root", str(tmp_path)])
    block = capsys.readouterr().out.rstrip("\n")
    assert "alpha --- beta" in block
    (tmp_path / "features/doc.md").write_text(
        "---\nname: doc\nrequires: []\ncodes: []\nconfig: []\ndocs: docs/x.md\nsummary: s\n---\n\n"
        f"<!-- ubiq:graph kind=interacts -->\n```mermaid\n{block}\n```\n<!-- /ubiq:graph -->\n")
    main(["check", "--root", str(tmp_path), "--json"])
    assert "W009" not in capsys.readouterr().out
