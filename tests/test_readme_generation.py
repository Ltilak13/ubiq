"""ubiq maps: the managed README section holds a field link for each record that declares the README."""

import json

import pytest
from test_ubiq import make_repo

from ubiq.cli import main

START = "<!-- ubiq:readme:start -->\n"
END = "<!-- ubiq:readme:end -->\n"
CONFIG = ('docs: ["**/*.md"]\n'
          'glossary: [{glob: "skills/*/SKILL.md", term_field: name, ns: skill},'
          ' {glob: "docs/goals/*.md", term_field: name, ns: goal}]\n')


def skill(name, summary, readme="root"):
    return f"---\nname: {name}\nreadme: {readme}\nsummary: {summary}\n---\nBody.\n"


def readme(body, before="# Demo\n\nProse before.\n\n", after="\nProse after.\n"):
    return before + "<details>\n<summary>Skills</summary>\n\n" + START + body + END + "\n</details>\n" + after


def repo(tmp_path, body, **records):
    docs = {"README.md": readme(body)}
    docs.update({f"skills/{name}/SKILL.md": text for name, text in records.items()})
    return make_repo(tmp_path, {}, docs, config=CONFIG)


def maps(tmp_path, capsys, *extra):
    status = main(["maps", "--root", str(tmp_path), *extra])
    return status, capsys.readouterr().out


def check(tmp_path, capsys):
    main(["check", "--root", str(tmp_path), "--json"])
    return [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["severity"] == "error"]


def test_maps_previews_then_writes_only_the_managed_section(tmp_path, capsys):
    repo(tmp_path, "- **a**: [Old words.](skills/a/SKILL.md#summary)\n",
         a=skill("a", "New words."), b=skill("b", "The B thing."))
    before = (tmp_path / "README.md").read_text()
    status, out = maps(tmp_path, capsys)
    assert status == 1 and (tmp_path / "README.md").read_text() == before  # a pending change exits 1
    assert "-- **a**: [Old words.]" in out and "+- **a**: [New words.]" in out
    assert "+- **b**: [The B thing.](skills/b/SKILL.md#summary)" in out
    status, out = maps(tmp_path, capsys, "--write")
    after = (tmp_path / "README.md").read_text()
    assert status == 0 and "updated: README.md" in out
    assert after == readme("- **a**: [New words.](skills/a/SKILL.md#summary)\n"
                           "- **b**: [The B thing.](skills/b/SKILL.md#summary)\n")
    assert check(tmp_path, capsys) == []


def test_generation_is_idempotent(tmp_path, capsys):
    repo(tmp_path, "", a=skill("a", "Do A."), b=skill("b", "Do B."))
    maps(tmp_path, capsys, "--write")
    written = (tmp_path / "README.md").read_text()
    status, out = maps(tmp_path, capsys, "--write")
    assert status == 0 and "updated" not in out and (tmp_path / "README.md").read_text() == written
    status, out = maps(tmp_path, capsys)
    assert status == 0 and "--- a/README.md" not in out


def test_an_entry_keeps_its_place_and_its_field(tmp_path, capsys):
    (tmp_path / "skills" / "a").mkdir(parents=True)
    repo(tmp_path, "- **b**: [Do B.](skills/b/SKILL.md#summary)\n- Note kept.\n"
                   "- **a**: [Old.](skills/a/SKILL.md#description)\n",
         a="---\nname: a\nreadme: root\nsummary: Do A.\ndescription: Say A.\n---\n",
         b=skill("b", "Do B."))
    maps(tmp_path, capsys, "--write")
    assert (tmp_path / "README.md").read_text() == readme(
        "- **b**: [Do B.](skills/b/SKILL.md#summary)\n- Note kept.\n"
        "- **a**: [Say A.](skills/a/SKILL.md#description)\n")


def test_a_member_with_no_text_to_show_is_an_error_and_writes_nothing(tmp_path, capsys):
    repo(tmp_path, "", a="---\nname: a\nreadme: root\n---\n")
    before = (tmp_path / "README.md").read_text()
    status = main(["maps", "--root", str(tmp_path), "--write"])
    assert status == 1 and "sets none of summary, description" in capsys.readouterr().err
    assert (tmp_path / "README.md").read_text() == before


@pytest.mark.parametrize("markers", ["", START + END + START + END])
def test_a_readme_without_exactly_one_managed_section_is_an_error(tmp_path, capsys, markers):
    make_repo(tmp_path, {}, {"README.md": "# Demo\n\n" + markers, "skills/a/SKILL.md": skill("a", "Do A.")},
              config=CONFIG)
    status = main(["maps", "--root", str(tmp_path)])
    assert status == 1
    assert "README.md needs exactly one generated block" in capsys.readouterr().err


def test_a_historical_readme_is_not_rewritten(tmp_path, capsys):
    repo(tmp_path, "", a=skill("a", "Do A."))
    (tmp_path / "ubiq.yaml").write_text(CONFIG + "historical: [README.md]\n")
    _, out = maps(tmp_path, capsys, "--write")
    assert "updated: README.md" not in out
    assert "- **a**" not in (tmp_path / "README.md").read_text()


def test_a_collapsed_section_reports_a_missing_member_and_a_stale_value(tmp_path, capsys):
    repo(tmp_path, "- **a**: [Stale words.](skills/a/SKILL.md#summary)\n",
         a=skill("a", "Fresh words."), b=skill("b", "The B thing."))
    errors = {(d["code"], d["file"], d["line"]) for d in check(tmp_path, capsys)}
    assert ("E013", "README.md", 9) in errors
    assert ("E015", "skills/b/SKILL.md", 3) in errors


def test_a_stale_field_link_outside_the_markers_is_reported(tmp_path, capsys):
    make_repo(tmp_path, {}, {"README.md": "See [words](skills/a/SKILL.md#summary).\n",
                             "skills/a/SKILL.md": "---\nname: a\nsummary: Fresh.\n---\n"}, config=CONFIG)
    [error] = check(tmp_path, capsys)
    assert (error["code"], error["file"], error["line"]) == ("E013", "README.md", 1)


GOAL = ("---\nname: {name}\ncriteria:\n  AC1:\n    text: One.\n{extra}---\n# Goal\n")


ASSESSED_IN = {"type": "object", "properties": {"goal": {"type": "string",
               "x-ubiq-ref": {"ns": "goal", "edge": "assessed_in"}}, "criterion": {"type": "string"}}}
SCHEMA = {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "properties": {
    "name": {"type": "string"},
    "criteria": {"type": "object", "patternProperties": {"^AC[1-9][0-9]*$": {"type": "object", "properties": {
        "assessed_in": ASSESSED_IN}}}}}}


def goals(tmp_path, **bodies):
    docs = {f"docs/goals/{name}.md": text for name, text in bodies.items()}
    docs["README.md"] = "A claim: [it works](docs/goals/a.md#AC1).\n"
    docs["goal.json"] = json.dumps(SCHEMA)
    make_repo(tmp_path, {}, docs, config=CONFIG + (
        "schemas:\n  - schema: goal.json\n    files: [\"docs/goals/*.md\"]\n    format: frontmatter\n"))


def test_a_claim_links_to_a_goal_criterion(tmp_path, capsys):
    goals(tmp_path, a=GOAL.format(name="a", extra=""))
    assert check(tmp_path, capsys) == []
    (tmp_path / "README.md").write_text("A claim: [it works](docs/goals/a.md#AC9).\n")
    [error] = check(tmp_path, capsys)
    assert error["code"] == "E013" and "AC9" in error["message"]


def test_criteria_that_assess_each_other_are_one_reported_cycle(tmp_path, capsys):
    ring = "    assessed_in: {{goal: {other}, criterion: AC1}}\n"
    goals(tmp_path, a=GOAL.format(name="a", extra=ring.format(other="b")),
          b=GOAL.format(name="b", extra=ring.format(other="a")))
    cycles = [d for d in check(tmp_path, capsys) if d["code"] == "E014"]
    assert [d["file"] for d in cycles] == ["docs/goals/a.md"]
    assert "assessed_in cycle: a/AC1 (a.md:6) -> b/AC1 (b.md:6) -> a/AC1" in cycles[0]["message"]
