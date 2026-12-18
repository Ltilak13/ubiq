"""Every record kind (goal, plan, feature, decision) reads its files through `record_files`."""

import json
import re
from collections import Counter

import pytest

from ubiq import schemas
from ubiq.adoption import criterion_inventory
from ubiq.build import check
from ubiq.cli import main
from ubiq.config import load_config
from ubiq.decisions import load_decisions
from ubiq.index import Index
from ubiq.plan import load_features
from ubiq.sync import SyncError, desired_from_config, tracked_kinds_and_records

GOAL = ("name: demo-goal\nstatus: proposed\ncriteria:\n  AC1:\n    adopts: alpha\n"
        "    assessment: unassessed\n    support: []\n    gap: g\n")
PLAN = "name: demo\nstatus: active\nissue: 10\nsteps:\n  first:\n    requires: []\n"
FEATURE = "name: alpha\nsummary: Alpha.\nstatus: shipped\n"
DECISION = ("name: pick\nquestion: 5\nstatus: accepted\ndecided: 2026-01-01\nby: team\n"
            "options: [a, b]\noutcome: [a]\n")
FILES = {"goal": ("goals/demo-goal.md", GOAL), "plan": ("plans/demo.md", PLAN),
         "feature": ("src/ubiq/features/alpha.md", FEATURE), "decision": ("decisions/0001-pick.md", DECISION)}


def record_repo(root):
    """A repository whose four record kinds are each schema-bound, synced, and read by `ubiq check`."""
    for path, frontmatter in FILES.values():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(f"---\n{frontmatter}---\n\n1. AC1: Text.\n")
    (root / "any.json").write_text(json.dumps({"type": "object"}))
    globs = {kind: path.rsplit("/", 1)[0] + "/*.md" for kind, (path, _) in FILES.items()}
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "goals/*-goal.md", term_field: name, ns: goal}\ndocs: ["goals/*.md"]\n'
        f"schemas:\n  - schema: any.json\n    files: {json.dumps(sorted(globs.values()))}\n    format: frontmatter\n"
        "sync:\n  repo: o/r\n  records:\n"
        + "".join(f'    - {{glob: "{glob}", kind: {kind}}}\n' for kind, glob in globs.items())
        + "adoption:\n  goal: goals/demo-goal.md\n")
    return root


def test_every_record_reader_shares_the_schema_walk_parse_through_the_index(tmp_path, capsys, monkeypatch):
    root = record_repo(tmp_path)
    parsed: Counter[str] = Counter()
    read: list = []
    parse, read_once = schemas._parse, schemas._read

    def counting_parse(text, frontmatter, is_json):
        parsed[text] += 1
        return parse(text, frontmatter, is_json)

    def recording_read(index, path, *, frontmatter):
        read.append(path.relative_to(root).as_posix())
        return read_once(index, path, frontmatter=frontmatter)

    def reads(call):
        read.clear()
        call()
        return set(read)

    monkeypatch.setattr(schemas, "_parse", counting_parse)
    monkeypatch.setattr(schemas, "_read", recording_read)
    cfg = load_config(root)
    index = Index(cfg)
    check(root, cfg, index=index)
    paths = {kind: path for kind, (path, _) in FILES.items()}
    # Each reader reads through the index that the check's schema walk filled.
    assert reads(lambda: desired_from_config(index)) >= set(paths.values())
    assert reads(lambda: tracked_kinds_and_records(index)) >= {paths["goal"], paths["plan"], paths["feature"]}
    assert reads(lambda: load_decisions(index)) == {paths["decision"]}
    assert reads(lambda: load_features(root / "src/ubiq/features", index=index)) == {paths["feature"]}
    assert reads(lambda: criterion_inventory(root / paths["goal"], {"alpha"}, index)) == {paths["goal"]}
    # So one check plus every reader parses each record once.
    assert [sum(n for text, n in parsed.items() if frontmatter in text)
            for _, frontmatter in FILES.values()] == [1, 1, 1, 1]


@pytest.mark.parametrize("kind", sorted(FILES))
@pytest.mark.parametrize("frontmatter, reason", [
    ("name: [unclosed\n", r"\(while parsing"),
    ("status: draft\n", r"\(missing field 'name'\)"),
], ids=["unparsable", "nameless"])
def test_every_record_kind_reports_an_unreadable_record_the_same_way_through_the_index(tmp_path, capsys, kind, frontmatter, reason):
    root = record_repo(tmp_path)
    path = FILES[kind][0]
    (root / path).write_text(f"---\n{frontmatter}---\n")
    # The sync names the file, its kind, and why, and stops.
    with pytest.raises(SyncError, match=re.escape(f"{path}: not a readable {kind} ") + reason):
        desired_from_config(Index(load_config(root)))
    # The check reports a file it cannot parse from its schema binding (E009), and does not stop.
    assert main(["check", "--root", str(root), "--json"]) in (0, 1)
    found = json.loads(capsys.readouterr().out)["diagnostics"]
    if "unclosed" in frontmatter:
        assert any(d["code"] == "E009" and d["file"] == path for d in found)
