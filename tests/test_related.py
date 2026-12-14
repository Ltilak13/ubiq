"""Forward and inverse lookup over `x-ubiq-ref` edges, and `<!-- ubiq:related -->` views (W013)."""
import json

from ubiq.cli import main

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
    "properties": {
        "name": {"type": "string"},
        "introduced_in": {"type": "string",
                          "x-ubiq-ref": {"ns": "release", "edge": "introduced_in", "single": True,
                                         "inverse": "introduces"}},
        "requires": {"type": "array", "items": {"type": "string"},
                     "x-ubiq-ref": {"ns": "feature", "edge": "requires", "acyclic": True,
                                    "inverse": "required by"}}}}
VIEW = ("# Notes\n\n<!-- ubiq:related target={target} edge={edge} -->\n{body}\n"
        "<!-- /ubiq:related -->\n")


def repo(root, features, releases=("v0.14.0", "v0.15.0"), notes=""):
    """features: name -> frontmatter lines. Releases are plain records, aliased by tag name."""
    (root / "schema.json").write_text(json.dumps(SCHEMA))
    (root / "f").mkdir(exist_ok=True)
    (root / "r").mkdir(exist_ok=True)
    for name, lines in features.items():
        (root / f"f/{name}.md").write_text("---\n" + "\n".join([f"name: {name}", *lines]) + f"\n---\n\n{name}.\n")
    for tag in releases:
        (root / f"r/{tag}.md").write_text(f"---\nname: {tag}\naliases: [release-{tag}]\n---\n\nRelease {tag}.\n")
    (root / "notes.md").write_text(notes)
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "f/*.md", term_field: name, ns: feature}\n'
        '  - {glob: "r/*.md", term_field: name, ns: release}\n'
        'docs: ["f/*.md", "r/*.md", "notes.md"]\n'
        'schemas:\n  - schema: schema.json\n    files: ["f/*.md"]\n    format: frontmatter\n')


def run(root, capsys, *argv):
    status = main([*argv, "--root", str(root), "--json"])
    return status, json.loads(capsys.readouterr().out)


def related(root, capsys, target, edge, *flags):
    status, out = run(root, capsys, "graph", target, "--edge", edge, *flags)
    return status, [(r["record"], r["file"], r["line"]) for r in out["related"]], out


def codes(root, capsys, code):
    status, out = run(root, capsys, "check")
    return status, [d for d in out["diagnostics"] if d["code"] == code]


def test_forward_and_inverse_lookup_and_moving_the_feature(tmp_path, capsys):
    repo(tmp_path, {"login": ["introduced_in: v0.14.0"]})
    status, found, out = related(tmp_path, capsys, "release:v0.14.0", "introduced_in")
    assert status == 0 and found == [("feature:login", "f/login.md", 3)]
    assert out["relationship"] == "introduces"
    _, found, _ = related(tmp_path, capsys, "login", "introduced_in", "--forward")
    assert found == [("release:v0.14.0", "f/login.md", 3)]
    (tmp_path / "f/login.md").write_text(
        (tmp_path / "f/login.md").read_text().replace("v0.14.0", "v0.15.0"))
    assert related(tmp_path, capsys, "release:v0.15.0", "introduced_in")[1] == [
        ("feature:login", "f/login.md", 3)]
    assert related(tmp_path, capsys, "release:v0.14.0", "introduced_in")[1] == []


def test_an_unresolved_target_names_the_file_and_field(tmp_path, capsys):
    repo(tmp_path, {"login": ["introduced_in: v9.9.9"]})
    status, found = codes(tmp_path, capsys, "E006")
    assert status == 1
    [error] = found
    assert error["file"].endswith("f/login.md") and error["line"] == 3
    assert "introduced_in" in error["message"] and "v9.9.9" in error["message"]


def test_aliases_and_repeats_list_the_feature_once(tmp_path, capsys):
    repo(tmp_path, {"login": ["requires: [core, core-alias, core]"], "core": []})
    (tmp_path / "f/core.md").write_text("---\nname: core\naliases: [core-alias]\n---\n\ncore.\n")
    _, found, _ = related(tmp_path, capsys, "core", "requires")
    assert found == [("feature:login", "f/login.md", 3)]
    repo(tmp_path, {"login": ["introduced_in: v0.14.0"]})
    (tmp_path / "f/login.md").write_text("---\nname: login\nintroduced_in: release-v0.14.0\n---\n\nlogin.\n")
    assert related(tmp_path, capsys, "release:v0.14.0", "introduced_in")[1] == [
        ("feature:login", "f/login.md", 3)]


def test_required_by_is_a_view_not_a_second_edge(tmp_path, capsys):
    repo(tmp_path, {"a": ["requires: [b]"], "b": []})
    _, found, out = related(tmp_path, capsys, "b", "requires")
    assert found == [("feature:a", "f/a.md", 3)] and out["relationship"] == "required by"
    assert related(tmp_path, capsys, "a", "requires")[1] == []  # nothing requires a
    _, graph = run(tmp_path, capsys, "graph", "--kind", "requires")
    assert len(graph["edges"]) == 1
    assert codes(tmp_path, capsys, "E014") == (0, [])


def test_a_real_prerequisite_cycle_is_still_reported(tmp_path, capsys):
    repo(tmp_path, {"a": ["requires: [b]"], "b": ["requires: [a]"]})
    status, found = codes(tmp_path, capsys, "E014")
    assert status == 1 and [d["message"] for d in found] == ["requires cycle: a -> b -> a"]


def test_a_stale_related_view_names_the_view_and_declaration_and_passes_after_regeneration(tmp_path, capsys):
    notes = VIEW.format(target="v0.14.0", edge="introduced_in",
                        body="| Record | Declared in |\n| --- | --- |\n| feature:login | f/login.md:3 |")
    repo(tmp_path, {"login": ["introduced_in: v0.14.0"]}, notes=notes)
    assert codes(tmp_path, capsys, "W013") == (0, [])
    (tmp_path / "f/login.md").write_text(
        (tmp_path / "f/login.md").read_text().replace("v0.14.0", "v0.15.0"))
    status, [warning] = codes(tmp_path, capsys, "W013")
    assert status == 0 and warning["file"].endswith("notes.md") and warning["line"] == 3
    assert "'introduces' for release:v0.14.0" in warning["message"]
    assert "feature:login at f/login.md:3" in warning["message"]
    assert "ubiq graph v0.14.0 --edge introduced_in" in warning["message"]
    main(["graph", "v0.14.0", "--edge", "introduced_in", "--root", str(tmp_path)])
    printed = capsys.readouterr().out.splitlines()[1:]
    (tmp_path / "notes.md").write_text(VIEW.format(target="v0.14.0", edge="introduced_in",
                                                   body="\n".join(printed)))
    assert codes(tmp_path, capsys, "W013") == (0, [])


def test_an_unreadable_view_is_reported(tmp_path, capsys):
    repo(tmp_path, {"login": []}, notes="<!-- ubiq:related target=nope edge=requires -->\nx\n"
                                         "<!-- /ubiq:related -->\n<!-- ubiq:related edge=requires -->\n")
    _, found = codes(tmp_path, capsys, "W013")
    assert len(found) == 2 and "must name one record" in found[0]["message"]
    assert "no closing" in found[1]["message"] or "missing attribute" in found[1]["message"]


def test_inverse_must_be_text(tmp_path, capsys):
    repo(tmp_path, {"a": []})
    bad = json.loads((tmp_path / "schema.json").read_text())
    bad["properties"]["requires"]["x-ubiq-ref"]["inverse"] = 3
    (tmp_path / "schema.json").write_text(json.dumps(bad))
    assert codes(tmp_path, capsys, "E008")[0] == 1
