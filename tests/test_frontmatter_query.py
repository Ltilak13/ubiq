"""Frontmatter records for `ubiq query`, and the answer key of the frontmatter-query trial
([decision 0031](../docs/decisions/0031-frontmatter-query-fixture.md)). No test runs an agent."""

import json
from pathlib import Path

import pytest
import yaml

from ubiq.base import FRONTMATTER_RE
from ubiq.cli import main
from ubiq.config import InvalidConfig, load_config
from ubiq.trial_results import grade

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/mattpocock-skills"
TRIAL = yaml.safe_load(
    FRONTMATTER_RE.match((ROOT / "docs/trials/frontmatter-query.md").read_text())[1]
)
KEY = json.loads((ROOT / TRIAL["grader"]["key"]).read_text())["answers"]


def query(root, *args, capsys):
    code = main(["query", "--root", str(root), "--json", *args])
    return code, json.loads(capsys.readouterr().out)


def skills(capsys):
    code, report = query(FIXTURE, "--kind", "skill", capsys=capsys)
    assert code == 0 and report["complete"]
    return report["results"]


def write(root, entry, files):
    (root / "ubiq.yaml").write_text(yaml.safe_dump({"schemas": [entry]}))
    schema = root / "skill.yaml"
    schema.write_text(
        "type: object\nrequired: [name]\nproperties: {name: {type: string}}\n"
    )
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)


ENTRY = {
    "schema": "skill.yaml",
    "files": ["skills/*/SKILL.md"],
    "format": "frontmatter",
    "records": "skill",
}


def test_a_frontmatter_file_is_one_record_with_its_name_as_id_and_no_body(
    tmp_path, capsys
):
    write(
        tmp_path,
        ENTRY,
        {"skills/a/SKILL.md": "---\nname: a\nnote: n\n---\n\nSECRET BODY\n"},
    )
    code, report = query(tmp_path, "--id", "a", capsys=capsys)
    [item] = report["results"]
    assert code == 0 and item["record"] == {
        "name": "a",
        "note": "n",
        "id": "a",
        "kind": "skill",
    }
    assert item["metadata"] == {"file": "skills/a/SKILL.md", "pointer": ""}
    assert item["conformance"] == "valid" and "SECRET BODY" not in json.dumps(report)


def test_a_file_without_a_string_name_is_no_record_and_a_nonconforming_one_is_reported(
    tmp_path, capsys
):
    write(
        tmp_path,
        ENTRY,
        {
            "skills/a/SKILL.md": "---\nnote: n\n---\n",
            "skills/b/SKILL.md": "---\nname: 3\n---\n",
        },
    )
    code, report = query(tmp_path, capsys=capsys)
    assert report["results"] == [] and report["complete"] is False  # b fails its schema
    assert code == 1


def test_an_entry_without_records_is_not_a_query_input(tmp_path, capsys):
    write(
        tmp_path,
        {k: v for k, v in ENTRY.items() if k != "records"},
        {"skills/a/SKILL.md": "---\nname: a\n---\n"},
    )
    _, report = query(tmp_path, capsys=capsys)
    assert report["results"] == [] and report["scope"]["collections"] == 0


@pytest.mark.parametrize(
    "entry",
    [
        {**ENTRY, "format": "document"},
        {**ENTRY, "records": ""},
        {**ENTRY, "records": 3},
    ],
)
def test_records_belongs_on_a_frontmatter_entry_and_names_a_kind(tmp_path, entry):
    write(tmp_path, entry, {})
    with pytest.raises(InvalidConfig, match="records"):
        load_config(tmp_path)


def test_the_fixture_answers_as_a_record_per_skill(capsys):
    found = skills(capsys)
    assert len(found) == 39 and {i["record"]["kind"] for i in found} == {"skill"}
    assert all(i["conformance"] == "valid" for i in found)


def answers(found):
    """The key's answers, computed from `ubiq query` output alone."""
    by = {i["record"]["name"]: i for i in found}

    def folder(name):
        return by[name]["metadata"]["file"].split("/")[1]

    hint = {
        n: i["record"]["argument-hint"]
        for n, i in by.items()
        if "argument-hint" in i["record"]
    }

    def yes(name):
        return "yes" if by[name]["record"].get("disable-model-invocation") else "no"

    return {
        "What is the description of the skill grill-me?": by["grill-me"]["record"][
            "description"
        ],
        "What is the description of the skill triage?": by["triage"]["record"][
            "description"
        ],
        "Does the skill tdd disable model invocation? Answer yes or no.": yes("tdd"),
        "Does the skill wayfinder disable model invocation? Answer yes or no.": yes(
            "wayfinder"
        ),
        "How many skills disable model invocation?": str(
            sum(i["record"].get("disable-model-invocation") is True for i in found)
        ),
        "Which folder under skills/ holds the skill setup-pre-commit?": folder(
            "setup-pre-commit"
        ),
        "How many skills are in the folder skills/productivity?": str(
            sum(folder(n) == "productivity" for n in by)
        ),
        "Which skills declare an argument-hint? Answer with a list of their names.": sorted(
            hint
        ),
        "What is the argument-hint of the skill teach?": hint["teach"],
        "Who is the author in the credits metadata of the skill pr?": by["pr"][
            "record"
        ]["metadata"]["credits"]["author"],
    }


def test_every_answer_of_the_key_follows_from_the_fixtures_frontmatter(capsys):
    assert answers(skills(capsys)) == KEY


def test_every_question_of_the_key_is_asked_by_the_trial_exactly():
    prompt = TRIAL["tasks"][0]["prompt"]
    assert all(f"- {question}" in prompt for question in KEY)


def run(given):
    return grade(ROOT, TRIAL, {"answers": given}, lambda _: True)


def test_the_rate_is_most_of_the_questions_and_the_key_is_not_in_the_fixture():
    assert (
        TRIAL["grader"]["rate"] == 0.8
        and (TRIAL["runs"], TRIAL["pass"]) == (5, 4)
        and len(KEY) == 10
    )
    assert not (FIXTURE / "frontmatter-query.key.json").exists()
    assert not any(FIXTURE.rglob("*.key.json"))


def test_a_run_passes_at_eight_right_answers_and_fails_at_seven():
    keys = list(KEY)
    assert run(dict(KEY)) and run({**KEY, keys[0]: "x", keys[1]: "x"})
    assert not run({**KEY, keys[0]: "x", keys[1]: "x", keys[2]: "x"})
    assert not run({})


def test_case_and_list_order_do_not_matter_to_the_key():
    shouted = {
        q: (a.upper() if isinstance(a, str) else a[::-1]) for q, a in KEY.items()
    }
    assert run(shouted)


def test_the_trial_declares_what_the_plan_asks_of_it():
    assert TRIAL["proves"] == {"goal": "domain-schema-goal", "criterion": "AC6"}
    assert (TRIAL["persona"], TRIAL["grader"]["kind"], TRIAL["fixture"]) == (
        "query-adopter",
        "key",
        "tests/fixtures/mattpocock-skills",
    )
