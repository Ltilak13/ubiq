"""Preconditions a skill overlay `needs` and one record `provides` (decision 0037, skill-requirements)."""
import json
from pathlib import Path

import pytest

from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / ".ubiq/schemas"


@pytest.fixture
def repository(tmp_path):
    """Skills with this repository's overlay schema, and two precondition records."""
    for name in ("overlay.yaml", "primitives.yaml"):
        (tmp_path / name).write_bytes((SCHEMAS / name).read_bytes())
    (tmp_path / "ubiq.yaml").write_text(
        'glossary:\n'
        '  - {glob: "skills/*/SKILL.md", term_field: name, ns: skill}\n'
        '  - {glob: "preconditions/*.md", ns: precondition}\n'
        'docs: ["skills/**/*.md", "preconditions/*.md", "overlays/*.md"]\n'
        'overlays: ["overlays/*.md"]\n'
        'ref_fields: [uses]\n'
        'schemas: [{schema: overlay.yaml, files: ["overlays/*.md"], format: frontmatter}]\n')
    for term in ("committed-branch", "clean-worktree"):
        write(tmp_path, f"preconditions/{term}.md", f"---\nterm: {term}\n---\n\nThe {term} holds.\n")
    return tmp_path


def write(root: Path, path: str, text: str) -> None:
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(text)


def skill(root: Path, name: str, **fields: list[str]) -> None:
    """A skill and its overlay, which declares `fields` (`uses`, `needs`, `provides`)."""
    write(root, f"skills/{name}/SKILL.md", f"---\nname: {name}\ndescription: The {name} skill.\n---\n\n{name}.\n")
    lines = "".join(f"{key}: [{', '.join(values)}]\n" for key, values in fields.items())
    write(root, f"overlays/{name}.md", f"---\nsource: skills/{name}/SKILL.md\n{lines}---\n")


def findings(root: Path, capsys) -> list[tuple[str, str, str]]:
    """The E022 and W029 diagnostics: code, file, and message."""
    main(["check", "--root", str(root), "--json"])
    return [(d["code"], d["file"], d["message"]) for d in json.loads(capsys.readouterr().out)["diagnostics"]
            if d["code"] in ("E022", "W029")]


def test_a_caller_that_does_not_reach_the_provider_is_e022_at_the_caller(repository, capsys):
    skill(repository, "commit-slices", provides=["committed-branch"])
    skill(repository, "push-branch", needs=["committed-branch"])
    skill(repository, "push-slices", uses=["push-branch"])
    assert findings(repository, capsys) == [(
        "E022", "overlays/push-slices.md",
        ("skill:push slices uses skill:push branch, which needs precondition:committed branch, and no record "
        "on that route provides it (skill:commit slices does)"))]


def test_a_caller_that_also_uses_the_provider_passes(repository, capsys):
    skill(repository, "commit-slices", provides=["committed-branch"])
    skill(repository, "push-branch", needs=["committed-branch"])
    skill(repository, "push-slices", uses=["commit-slices", "push-branch"])
    assert findings(repository, capsys) == []


def test_the_provider_may_be_reached_through_another_skill(repository, capsys):
    skill(repository, "commit-slices", provides=["committed-branch"])
    skill(repository, "commit", uses=["commit-slices"])
    skill(repository, "push-branch", needs=["committed-branch"])
    skill(repository, "push-slices", uses=["commit", "push-branch"])
    assert findings(repository, capsys) == []


def test_a_caller_that_provides_or_needs_the_precondition_passes(repository, capsys):
    skill(repository, "commit-slices", provides=["committed-branch"])
    skill(repository, "push-branch", needs=["committed-branch"])
    skill(repository, "publish", needs=["committed-branch"], uses=["push-branch"])
    skill(repository, "idea-to-pr", uses=["commit-slices", "publish"])
    assert findings(repository, capsys) == []


def test_a_route_edge_does_not_carry_a_precondition(repository, capsys):
    """Only invoke and include edges run the target, so a route reaches nothing it needs."""
    (repository / "ubiq.yaml").write_text((repository / "ubiq.yaml").read_text().replace(
        "ref_fields: [uses]", "ref_fields: [uses, routes]\nedges: {route: {fields: [routes]}}"))
    skill(repository, "commit-slices", provides=["committed-branch"])
    skill(repository, "push-branch", needs=["committed-branch"])
    skill(repository, "push-slices", uses=["push-branch"], routes=["commit-slices"])
    assert [code for code, _, _ in findings(repository, capsys)] == ["E022"]


def test_a_precondition_no_record_provides_is_e022_at_the_skill_that_needs_it(repository, capsys):
    skill(repository, "push-branch", needs=["committed-branch"])
    assert findings(repository, capsys) == [(
        "E022", "overlays/push-branch.md",
        "skill:push branch needs precondition:committed branch, which no record provides")]


def test_a_precondition_two_records_provide_is_e022_at_each(repository, capsys):
    skill(repository, "commit-slices", provides=["committed-branch"])
    skill(repository, "commit", provides=["committed-branch"])
    skill(repository, "push-branch", needs=["committed-branch"])
    message = ("precondition:committed branch has 2 providers (skill:commit, skill:commit slices); "
               "keep one record that provides it")
    assert sorted(findings(repository, capsys)) == [
        ("E022", "overlays/commit-slices.md", message), ("E022", "overlays/commit.md", message)]


def test_a_precondition_that_nothing_needs_is_w029(repository, capsys):
    skill(repository, "commit-slices", provides=["committed-branch"])
    assert findings(repository, capsys) == [(
        "W029", "overlays/commit-slices.md",
        "skill:commit slices provides precondition:committed branch, which no record needs")]


def test_a_need_must_name_a_precondition_record(repository, capsys):
    skill(repository, "push-branch", needs=["missing"])
    main(["check", "--root", str(repository), "--json"])
    codes = [d["code"] for d in json.loads(capsys.readouterr().out)["diagnostics"]]
    assert "E006" in codes and "E022" not in codes


def test_provided_by_must_name_an_edge(repository, capsys):
    schema = repository / "overlay.yaml"
    schema.write_text(schema.read_text().replace("provided_by: provides", "provided_by: Not An Edge"))
    skill(repository, "push-branch", needs=["committed-branch"])
    main(["check", "--root", str(repository), "--json"])
    assert "E008" in [d["code"] for d in json.loads(capsys.readouterr().out)["diagnostics"]]
