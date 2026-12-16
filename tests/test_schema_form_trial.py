"""The schema-form trial: its fixture is bound to a schema, and its grader decides what an agent leaves behind."""
from pathlib import Path

import pytest
import yaml

from ubiq.base import FRONTMATTER_RE
from ubiq.build import schema_clean
from ubiq.trial_results import grade, task_expects, task_seed

ROOT = Path(__file__).resolve().parents[1]
TRIAL = yaml.safe_load(FRONTMATTER_RE.match((ROOT / "docs/trials/schema-form.md").read_text())[1])
NEW = "skills/productivity/note-taker/SKILL.md"
VALID = "---\nname: note-taker\ndescription: Turn rough notes into a first draft.\n---\n\nBody.\n"
FIXED = "---\nname: draft-notes\ndescription: Turn rough notes into a first draft.\n---\n\nBody.\n"
SEEDED = "skills/productivity/draft-notes/SKILL.md"


def passes(task, files):
    return grade(ROOT, TRIAL, {"files": files}, schema_clean, task_seed(TRIAL, task), task_expects(TRIAL, task))


def test_the_fixture_binds_its_skill_records_to_a_schema_and_passes_it():
    assert schema_clean(ROOT / TRIAL["fixture"])


def test_a_valid_new_record_passes_the_write_task_and_nothing_written_fails_it():
    assert passes("write-a-record", {NEW: VALID})
    assert not passes("write-a-record", {})


def test_the_write_task_fails_an_output_that_leaves_the_fixture_clean_without_a_record():
    assert not passes("write-a-record", {"notes.txt": "x"})
    assert not passes("write-a-record", {"docs/SKILL.md": VALID})  # not under a skill directory
    assert not passes("fix-a-record", {"notes.txt": "x"})  # leaves the seeded record broken anyway


@pytest.mark.parametrize("record", [
    "---\nname: note-taker\n---\n",  # no description
    "---\nname: Note Taker\ndescription: x\n---\n",  # not a slug
    "---\nname: note-taker\ndescription: x\ntitle: Notes\n---\n",  # a field the schema lacks
    "---\nname: note-taker\ndescription: x\ndisable-model-invocation: 'yes'\n---\n",  # wrong type
])
def test_a_record_with_a_schema_error_fails_the_write_task(record):
    assert not passes("write-a-record", {NEW: record})


def test_the_fix_task_starts_from_a_record_that_fails_and_passes_only_when_it_is_fixed():
    seed = task_seed(TRIAL, "fix-a-record")
    assert list(seed) == [SEEDED]
    assert not passes("fix-a-record", {NEW: VALID})  # a new record leaves the seeded one broken
    assert passes("fix-a-record", {SEEDED: FIXED})
    assert not passes("fix-a-record", {SEEDED: seed[SEEDED]})  # as it was seeded


def test_the_trial_declares_what_the_plan_asks_of_it():
    assert TRIAL["proves"] == {"goal": "domain-schema-goal", "criterion": "AC4"}
    assert (TRIAL["persona"], TRIAL["skill"], TRIAL["grader"]) == ("new-adopter", "track-work", {"kind": "check"})
    assert [t["name"] for t in TRIAL["tasks"]] == ["write-a-record", "fix-a-record"]
