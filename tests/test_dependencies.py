"""Named dependency declarations and read-only checkout validation."""

import ast
import json
from pathlib import Path

import pytest
import yaml
from conftest import git
from test_query_repositories import commit, workspace
from test_query_repositories import configure as configure_corpus

import ubiq.build
from ubiq.build import assemble_layout
from ubiq.cli import main
from ubiq.config import Dependency, InvalidConfig, load_config
from ubiq.dependencies import (
    LoadedDependency,
    UnavailableDependency,
    load_dependency,
    validate_checkout,
)
from ubiq.index import Index


def configure(root, declarations):
    root.mkdir(exist_ok=True)
    (root / "ubiq.yaml").write_text(yaml.safe_dump({"edges": {"external": declarations}}))
    return load_config(root)


@pytest.mark.parametrize("entry, message", [
    ({"name": "shared", "path": "../shared"}, "required"),
    ({"name": "shared", "path": "../shared", "required": "yes"}, "required"),
    ({"name": "a/b", "path": "../shared", "required": True}, "name"),
    ({"name": "shared", "path": "../shared", "required": True, "revision": "main"}, "SHA"),
    ({"name": "shared", "path": "../shared", "required": True, "typo": 1}, "typo"),
    (12, "path"),
])
def test_malformed_declarations(tmp_path, entry, message):
    with pytest.raises(InvalidConfig, match=message):
        configure(tmp_path, [entry])


def test_duplicate_names(tmp_path):
    entry = {"name": "shared", "path": "../shared", "required": True}
    with pytest.raises(InvalidConfig, match="duplicate"):
        configure(tmp_path, [entry, entry])


def test_required_optional_and_legacy_absence(tmp_path):
    entry = {"name": "shared", "path": "absent", "required": True}
    with pytest.raises(InvalidConfig, match="shared.*not found"):
        assemble_layout(Index(configure(tmp_path, [entry])))
    assert not assemble_layout(Index(configure(tmp_path, [{**entry, "required": False}]))).partial
    assert assemble_layout(Index(configure(tmp_path, ["absent"]))).partial


def test_optional_present_invalid_fails(tmp_path):
    other = tmp_path / "shared"
    other.mkdir()
    (other / "ubiq.yaml").write_text("glossary: 12")
    with pytest.raises(InvalidConfig, match="shared"):
        assemble_layout(Index(configure(tmp_path, [{"name": "shared", "path": "shared", "required": False}])))


def test_pins_and_dirty_inputs(tmp_path):
    other = tmp_path / "shared"
    other.mkdir()
    (other / "glossary").mkdir()
    record = other / "glossary/part.md"
    record.write_text("---\nterm: part\n---\n")
    git(other, "init", "-q")
    git(other, "add", "glossary/part.md")
    git(other, "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "initial")
    sha = git(other, "rev-parse", "HEAD")
    entry = {"name": "stable", "path": "shared", "revision": sha, "required": True}
    assert assemble_layout(Index(configure(tmp_path, [entry]))).repositories[0].name == "stable"
    with pytest.raises(InvalidConfig, match="revision mismatch"):
        assemble_layout(Index(configure(tmp_path, [{**entry, "revision": "0" * 40}])))
    record.write_text("---\nterm: changed\n---\n")
    with pytest.raises(InvalidConfig, match="dirty.*glossary/part.md"):
        assemble_layout(Index(configure(tmp_path, [entry])))
    git(other, "checkout", "--", "glossary/part.md")
    (other / "glossary/new.md").write_text("---\nterm: new\n---\n")
    with pytest.raises(InvalidConfig, match="dirty.*glossary/new.md"):
        assemble_layout(Index(configure(tmp_path, [entry])))
    (other / "glossary/new.md").unlink()
    (other / "unrelated.txt").write_text("unrelated")
    other.rename(tmp_path / "relocated")
    assert assemble_layout(Index(configure(tmp_path, [{**entry, "path": "relocated"}]))).repositories


@pytest.mark.parametrize("mode", ["symlink", "ignored", "subdirectory", "linked"])
def test_dirty_pin_boundary_cases(tmp_path, mode):
    other = tmp_path / "shared"
    other.mkdir()
    git(other, "init", "-q")
    root = other / "nested" if mode == "subdirectory" else other
    root.mkdir(exist_ok=True)
    (root / "glossary").mkdir()
    record = root / "glossary/part.md"
    record.write_text("---\nterm: part\n---\n")
    (root / ".gitignore").write_text("glossary/new.md\n")
    (root / "README.md").write_text("[extra](extra.md)\n")
    (root / "extra.md").write_text("Original\n")
    git(other, "add", ".")
    git(other, "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "initial")
    sha = git(other, "rev-parse", "HEAD")
    if mode == "symlink":
        (tmp_path / "alias").symlink_to(root, target_is_directory=True)
        root = tmp_path / "alias"
    if mode == "ignored":
        (root / "glossary/new.md").write_text("---\nterm: new\n---\n")
    elif mode == "linked":
        (root / "extra.md").write_text("Changed\n")
    else:
        record.write_text("---\nterm: changed\n---\n")
    entry = {"name": "shared", "path": str(root), "required": True, "revision": sha}
    with pytest.raises(InvalidConfig, match="dirty"):
        assemble_layout(Index(configure(tmp_path, [entry])))


def test_pinned_installed_inputs_cannot_leave_checkout(tmp_path):
    other = tmp_path / "shared"
    other.mkdir()
    (tmp_path / "outside.md").write_text("outside")
    (other / "ubiq.yaml").write_text("glossary: []\ndocs: []\nedges:\n  install: ['../outside.md']\n")
    git(other, "init", "-q")
    git(other, "add", "ubiq.yaml")
    git(other, "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "initial")
    entry = {"name": "shared", "path": "shared", "required": True,
             "revision": git(other, "rev-parse", "HEAD")}
    with pytest.raises(InvalidConfig, match="leave checkout"):
        assemble_layout(Index(configure(tmp_path, [entry])))


@pytest.mark.parametrize("ignore, dirty", [([], True), (["build/**"], False)])
def test_pinned_build_output_is_dirty_only_without_an_ignore(tmp_path, ignore, dirty):
    """`pip install <checkout>` leaves build/lib copies of every module; they are not inputs."""
    other = tmp_path / "shared"
    other.mkdir()
    (other / "ubiq.yaml").write_text(yaml.safe_dump({"ignore": ignore, "symbols": {"coverage": ["x.py"]}}))
    (other / ".gitignore").write_text("build/\n")
    git(other, "init", "-q")
    git(other, "add", ".")
    git(other, "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "initial")
    (other / "build/lib").mkdir(parents=True)
    (other / "build/lib/x.py").write_text("x = 1\n")
    dependency = Dependency("shared", other, git(other, "rev-parse", "HEAD"), True)
    if dirty:
        with pytest.raises(InvalidConfig, match="dirty.*build/lib/x.py"):
            validate_checkout(dependency, Index(load_config(other)))
    else:
        validate_checkout(dependency, Index(load_config(other)))


@pytest.mark.parametrize("command", ["check", "query"])
@pytest.mark.parametrize("changed", ["s.md", "linked.md", "README.md"])
def test_dirty_pinned_input_fails_check_and_query(tmp_path, capsys, command, changed):
    """`ubiq check` and `ubiq query` read the same pinned inputs of a dependency.

    `s.md` is a schema-declared source, `linked.md` is linked from a historical
    doc, and `README.md` is the README a record declares membership in.
    """
    local, dependency, config, entry, _, _, other_config = workspace(tmp_path)
    other_config.update(glossary=["glossary/*.md"], historical=["CHANGELOG.md"])
    (dependency / "ubiq.yaml").write_text(yaml.safe_dump(other_config))
    (dependency / "glossary").mkdir()
    (dependency / "glossary/part.md").write_text("---\nterm: part\nreadme: root\n---\n")
    (dependency / "README.md").write_text("[part](glossary/part.md)\n")
    (dependency / "CHANGELOG.md").write_text("[linked](linked.md)\n")
    (dependency / "linked.md").write_text("linked\n")
    entry["revision"] = commit(dependency)
    configure_corpus(local, config, [entry])
    with (dependency / changed).open("a") as output:
        output.write("changed\n")
    code = main([command, "--root", str(local), "--json"]
                + (["--repository", "shared"] if command == "query" else []))
    messages = [d["message"] for d in json.loads(capsys.readouterr().out)["diagnostics"]]
    assert code == 1
    assert any("pinned inputs are dirty" in message and changed in message for message in messages)


def _pinned(tmp_path):
    other = tmp_path / "shared"
    (other / "glossary").mkdir(parents=True)
    (other / "glossary/part.md").write_text("---\nterm: part\n---\n")
    git(other, "init", "-q")
    git(other, "add", ".")
    git(other, "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "initial")
    return other, Dependency("shared", other, git(other, "rev-parse", "HEAD"), True)


def test_load_dependency_returns_the_loaded_dependency_or_why_it_is_unavailable(tmp_path):
    other, dependency = _pinned(tmp_path)
    loaded = load_dependency(dependency, "shared", assess=True)
    assert isinstance(loaded, LoadedDependency)
    assert loaded.config.root == other.resolve()
    assert [(t.term, t.repository) for t in loaded.glossary.terms] == [("part", "shared")]
    assert other / "glossary/part.md" in loaded.inputs and loaded.bindings == []
    (other / "glossary/part.md").write_text("---\nterm: changed\n---\n")
    dirty = load_dependency(dependency, "shared")
    assert isinstance(dirty, UnavailableDependency) and not dirty.missing
    assert "pinned inputs are dirty" in dirty.reason
    absent = load_dependency(Dependency("gone", tmp_path / "gone"))
    assert isinstance(absent, UnavailableDependency) and absent.missing and absent.absent
    (tmp_path / "file").write_text("")
    not_a_directory = load_dependency(Dependency("file", tmp_path / "file"))
    assert isinstance(not_a_directory, UnavailableDependency)
    assert not_a_directory.missing and not not_a_directory.absent
    assert not_a_directory.reason == "dependency 'file': checkout directory not found"


def test_an_unnamed_dependency_with_an_invalid_glossary_is_read_by_check_and_unavailable_to_query(
        tmp_path, capsys):
    other = tmp_path / "legacy"
    (other / "glossary").mkdir(parents=True)
    (other / "glossary/part.md").write_text("---\nterm: part\n---\n")
    (other / "glossary/bad.md").write_text("---\nterm: [unclosed\n---\n")
    (other / "ubiq.yaml").write_text("glossary: ['glossary/*.md']\nedges:\n  install: ['glossary/*.md']\n")
    named = load_dependency(Dependency("legacy", other), "legacy")
    assert isinstance(named, UnavailableDependency) and "bad.md" in named.reason
    unnamed = load_dependency(Dependency(None, other), "legacy")
    assert isinstance(unnamed, LoadedDependency) and unnamed.glossary.invalid
    cfg = configure(tmp_path / "local", ["../legacy"])
    repository, = assemble_layout(Index(cfg)).repositories
    assert [t.term for t in repository.glossary.terms] == ["part"]
    assert main(["query", "--all-repositories", "--root", str(cfg.root), "--json"]) == 1
    entry = next(e for e in json.loads(capsys.readouterr().out)["scope"]["repositories"]
                 if not e["local"])
    assert entry["status"] == "unavailable" and "bad.md" in entry["reason"]


def test_build_does_not_import_query():
    tree = ast.parse(Path(ubiq.build.__file__).read_text())
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    imported |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                 and node.module is None for alias in node.names}
    assert "query" not in imported
