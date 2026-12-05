"""Named dependency declarations and read-only checkout validation."""

import json
import subprocess

import pytest
import yaml
from test_query_repositories import commit, workspace
from test_query_repositories import configure as configure_corpus

from ubiq.build import assemble_layout
from ubiq.cli import main
from ubiq.config import Dependency, InvalidConfig, load_config
from ubiq.dependencies import validate_checkout


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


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
        assemble_layout(configure(tmp_path, [entry]))
    assert not assemble_layout(configure(tmp_path, [{**entry, "required": False}])).partial
    assert assemble_layout(configure(tmp_path, ["absent"])).partial


def test_optional_present_invalid_fails(tmp_path):
    other = tmp_path / "shared"
    other.mkdir()
    (other / "ubiq.yaml").write_text("glossary: 12")
    with pytest.raises(InvalidConfig, match="shared"):
        assemble_layout(configure(tmp_path, [{"name": "shared", "path": "shared", "required": False}]))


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
    assert assemble_layout(configure(tmp_path, [entry])).repositories[0].name == "stable"
    with pytest.raises(InvalidConfig, match="revision mismatch"):
        assemble_layout(configure(tmp_path, [{**entry, "revision": "0" * 40}]))
    record.write_text("---\nterm: changed\n---\n")
    with pytest.raises(InvalidConfig, match="dirty.*glossary/part.md"):
        assemble_layout(configure(tmp_path, [entry]))
    git(other, "checkout", "--", "glossary/part.md")
    (other / "glossary/new.md").write_text("---\nterm: new\n---\n")
    with pytest.raises(InvalidConfig, match="dirty.*glossary/new.md"):
        assemble_layout(configure(tmp_path, [entry]))
    (other / "glossary/new.md").unlink()
    (other / "unrelated.txt").write_text("unrelated")
    other.rename(tmp_path / "relocated")
    assert assemble_layout(configure(tmp_path, [{**entry, "path": "relocated"}])).repositories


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
        assemble_layout(configure(tmp_path, [entry]))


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
        assemble_layout(configure(tmp_path, [entry]))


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
            validate_checkout(dependency, load_config(other))
    else:
        validate_checkout(dependency, load_config(other))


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
