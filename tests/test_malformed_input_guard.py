"""No malformed record or results file may end a command in a traceback.

Each record kind that a command loads through a schema in `.ubiq/schemas/` starts from a valid
record. Every field is dropped, blanked and retyped in turn, and `ubiq check`, `ubiq next` and
`ubiq sync github --check` run on the result, through `main` in `ubiq.cli` with a stub transport.
The results file of `--results` gets the same treatment. The cases come from the record, so a
new field is covered once a valid record carries it.

A command checks each schema file against the metaschema once, and the cases run about 1,400
commands on the same schema files in one process. That check depends on the schema alone, and it
was more than half of this file's time, so the `repo` fixture makes it once per distinct schema
per test. Each record is still validated against its schema in every command.
"""
import json
import shutil
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

from ubiq import cli

ROOT = Path(__file__).resolve().parent.parent
SPEC_EXIT_CODES = {0, 1, 2}  # docs/spec.md: 0 pass, 1 findings or drift, 2 configuration or assembly failure
CONFIG = """\
sync:
  repo: o/r
  records:
    - {glob: "docs/goals/*-goal.md", kind: goal}
    - {glob: "docs/plans/[a-z]*.md", kind: plan}
    - {glob: "docs/decisions/[0-9]*.md", kind: decision}
    - {glob: "features/*.md", kind: feature}
schemas:
  - {schema: ".ubiq/schemas/goal.yaml", files: ["docs/goals/*-goal.md"], format: frontmatter}
  - {schema: ".ubiq/schemas/plan.yaml", files: ["docs/plans/[a-z]*.md"], format: frontmatter}
  - {schema: ".ubiq/schemas/decision.yaml", files: ["docs/decisions/[0-9]*.md"], format: frontmatter}
  - {schema: ".ubiq/schemas/feature.yaml", files: ["features/*.md"], format: frontmatter}
"""
SHA = "0123456789abcdef0123456789abcdef01234567"
REVIEW = {"by": "me", "note": "checked", "at": SHA, "date": "2026-12-01"}
LOCATION = {"path": "src/x.py", "anchor": "x"}
VALID = {
    "goal": ("docs/goals/demo-goal.md", {
        "name": "demo-goal", "status": "proposed", "issue": 5, "priority": "P1",
        "criteria": {
            "AC1": {"assessment": "met", "support": [{"feature": "demo", "implementation": LOCATION,
                                                       "check": LOCATION}], "gap": "g", "review": REVIEW,
                    "issues": [6], "priority": "P2"},
            "AC2": {"assessment": "unassessed", "support": [], "gap": "g", "requires": ["demo"]},
            "AC3": {"checks": ["tests/test_x.py::test_y"], "part_of": "demo-goal"},
        }}, "1. AC1: First.\n2. AC2: Second.\n3. AC3: Third.\n"),
    "plan": ("docs/plans/demo.md", {
        "name": "demo", "status": "active", "issue": 7, "priority": "P1", "trunk": "main",
        "steps": {
            "first": {"requires": [], "issue": 8, "branch": "b", "base": "main", "pr": 3,
                      "checks": ["tests/test_x.py::test_y"], "review": REVIEW,
                      "advances": [{"goal": "demo-goal", "criterion": "AC1"}]},
            "second": {"requires": ["first"], "status": "done", "scenario": True},
        }}, "# Demo\n"),
    "decision": ("docs/decisions/0001-demo.md", {
        "name": "demo", "question": 9, "status": "accepted", "decided": "2026-12-01", "by": "me",
        "options": ["a", "b"], "outcome": ["a"], "closes": True}, "# Demo\n"),
    "feature": ("features/demo.md", {
        "name": "demo", "requires": [], "codes": ["E001"], "config": ["sync"], "docs": "docs/spec.md",
        "summary": "Does a thing.", "status": "shipped", "checks": ["tests/test_x.py::test_y"],
        "review": REVIEW, "issue": 10, "priority": "P1", "pr": 4}, "Body.\n"),
}
RESULTS = {"version": 1,
           "results": [{"feature": "demo.feature", "line": 3, "example": {}, "outcome": "passed"}],
           "checks": [{"test": "tests/test_x.py::test_y", "outcome": "passed"}]}
FEATURE_FILE = "Feature: demo\n\n  @AC1\n  Scenario: s\n    Given a thing\n"
# Two other types per field, chosen so that each shape a reader could trip on appears: null, a scalar
# of the wrong kind, a list where a mapping is expected, and a mapping where a list is.
RETYPES = {str: [None, 7, []], int: [None, "x", []], bool: [None, "x"], list: [None, "x", {}],
           dict: [None, "x", []], type(None): ["x"]}


def mutations(value, path=()):
    """Yield (path, replacement or DROP) for each way to break one field of `value`."""
    if isinstance(value, dict):
        for key, inner in value.items():
            yield (*path, key), DROP
            yield from mutations(inner, (*path, key))
    elif isinstance(value, list):
        for index, inner in enumerate(value):
            yield (*path, index), DROP
            yield from mutations(inner, (*path, index))
    elif isinstance(value, str):
        yield path, ""
    if path:
        yield from ((path, other) for other in RETYPES[type(value)])


DROP = object()


def apply(data, path, replacement):
    data = json.loads(json.dumps(data))
    *parents, last = path
    target = data
    for step in parents:
        target = target[step]
    if replacement is DROP:
        del target[last]
    else:
        target[last] = replacement
    return data


def cases(data):
    seen = set()
    for path, replacement in mutations(data):
        mutated = apply(data, path, replacement)
        key = json.dumps(mutated, sort_keys=True)
        if key not in seen and mutated != data:
            seen.add(key)
            yield path, replacement, mutated


def stub_transport(method, url, token, payload=None):
    if "page=1" in url and ("/issues?" in url or "/pulls" in url):
        return []
    return {}


@pytest.fixture
def repo(tmp_path, monkeypatch):
    shutil.copytree(ROOT / ".ubiq" / "schemas", tmp_path / ".ubiq" / "schemas")
    (tmp_path / "ubiq.yaml").write_text(CONFIG)
    (tmp_path / "demo.feature").write_text(FEATURE_FILE)
    for relative, data, body in VALID.values():
        write_record(tmp_path, relative, data, body)
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    conforming = set()  # the schemas that passed the metaschema in this test, as canonical JSON

    def check_schema_once(schema, *args, **kwargs):
        text = json.dumps(schema, sort_keys=True)
        if text not in conforming:
            real_check_schema(schema, *args, **kwargs)  # raises SchemaError, which is not kept
            conforming.add(text)

    monkeypatch.setattr(Draft202012Validator, "check_schema", check_schema_once)
    monkeypatch.setattr(cli, "cmd_sync", lambda args: real_sync(args, stub_transport, pause=0))
    monkeypatch.setattr(cli, "cmd_next", lambda args: real_next(args, stub_transport))
    return tmp_path


real_sync, real_next = cli.cmd_sync, cli.cmd_next
real_check_schema = Draft202012Validator.check_schema


def write_record(root, relative, data, body):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\n" + yaml.safe_dump(data, sort_keys=False) + "---\n\n" + body)


def run_all(root, results=None):
    """Run the three commands through `main`; return the (command, exit code) pairs that break the rule."""
    extra = ["--results", str(results)] if results else []
    commands = {"check": ["check", "--root", str(root), *extra],
                "next": ["next", "--root", str(root), *extra],
                "sync": ["sync", "github", "--check", "--root", str(root), *extra]}
    bad = []
    for name, argv in commands.items():
        try:
            code = cli.main(argv)
        except Exception as exc:  # noqa: BLE001 - the rule under test: nothing leaves main
            bad.append(f"{name}: {type(exc).__name__}: {exc}")
        else:
            if code not in SPEC_EXIT_CODES:
                bad.append(f"{name}: exit {code}")
    return bad


def test_the_valid_records_run_clean(repo, capsys):
    assert run_all(repo) == []


def test_a_schema_edited_between_commands_is_still_checked_against_the_metaschema(repo, capsys):
    def codes():
        cli.main(["check", "--root", str(repo), "--json"])
        return [d["code"] for d in json.loads(capsys.readouterr().out)["diagnostics"]]

    assert "E008" not in codes()
    schema = repo / ".ubiq" / "schemas" / "decision.yaml"
    schema.write_text(schema.read_text().replace("type: object", "type: 5", 1))
    assert "E008" in codes()
    assert "E008" in codes()  # a failed check is not remembered either


@pytest.mark.parametrize("kind", sorted(VALID))
def test_a_malformed_record_field_never_ends_a_command_in_a_traceback(repo, capsys, kind):
    relative, data, body = VALID[kind]
    failures = []
    for path, replacement, mutated in cases(data):
        write_record(repo, relative, mutated, body)
        for problem in run_all(repo):
            label = "drop" if replacement is DROP else f"set {replacement!r}"
            failures.append(f"{kind} {'.'.join(map(str, path))} {label} -> {problem}")
    assert failures == []


def test_a_malformed_results_file_never_ends_a_command_in_a_traceback(repo, capsys):
    results = repo / "results.json"
    failures = []
    for path, replacement, mutated in cases(RESULTS):
        results.write_text(json.dumps(mutated))
        for problem in run_all(repo, results):
            label = "drop" if replacement is DROP else f"set {replacement!r}"
            failures.append(f"results {'.'.join(map(str, path))} {label} -> {problem}")
    for text in ("", "[]", "null", "{"):
        results.write_text(text)
        failures += [f"results {text!r} -> {p}" for p in run_all(repo, results)]
    assert failures == []
