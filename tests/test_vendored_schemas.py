"""The vendored GitHub schemas: pinned by hash, and checking each workflow, the action, and the hooks."""

import hashlib
import json
import shutil
from pathlib import Path

import pytest
import yaml

from ubiq.cli import main

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / ".ubiq" / "schemas" / "vendor"
PINS = json.loads((VENDOR / "pins.json").read_text())["files"]

BINDINGS = {"github-workflow.json": ".github/workflows/*.yml", "github-action.json": "action.yml",
            "pre-commit-hooks.json": ".pre-commit-hooks.yaml"}


def upstream(name):
    """The file as SchemaStore served it: the two edits that make it Draft 2020-12 undone."""
    text = (VENDOR / name).read_text()
    text = text.replace('"$schema": "https://json-schema.org/draft/2020-12/schema"',
                        '"$schema": "http://json-schema.org/draft-07/schema#"')
    return text.replace('"dependentRequired": {', '"dependencies": {')


@pytest.mark.parametrize("name", sorted(PINS))
def test_each_vendored_schema_matches_its_pinned_hash(name):
    assert hashlib.sha256(upstream(name).encode()).hexdigest() == PINS[name]["upstream_sha256"]


def test_every_vendored_schema_is_pinned_and_bound_in_this_repository():
    assert sorted(p.name for p in VENDOR.glob("*.json") if p.name != "pins.json") == sorted(PINS) == sorted(BINDINGS)
    schemas = yaml.safe_load((ROOT / "ubiq.yaml").read_text())["schemas"]
    bound = {s["schema"]: s["files"] for s in schemas}
    for name, files in BINDINGS.items():
        assert bound[f".ubiq/schemas/vendor/{name}"] == [files]


def errors(root, capsys):
    capsys.readouterr()
    status = main(["check", "--root", str(root), "--json"])
    found = [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["severity"] == "error"]
    assert (status == 1) == bool(found)
    return found


def repo(root, name, path, text):
    (root / ".ubiq/schemas/vendor").mkdir(parents=True)
    shutil.copy(VENDOR / name, root / ".ubiq/schemas/vendor" / name)
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)
    (root / "ubiq.yaml").write_text(f'docs: []\nschemas:\n  - schema: ".ubiq/schemas/vendor/{name}"\n'
                                    f'    files: ["{path}"]\n')


def test_a_workflow_that_follows_the_pinned_schema_passes(tmp_path, capsys):
    repo(tmp_path, "github-workflow.json", ".github/workflows/ci.yml",
         "on: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n")
    assert errors(tmp_path, capsys) == []


@pytest.mark.parametrize("text", [
    "on: push\njobs:\n  test:\n    runs-onn: ubuntu-latest\n    steps:\n      - run: echo hi\n",
    "on: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - working-directory: x\n",
    "on: push\n",
])
def test_a_workflow_that_breaks_the_pinned_schema_fails_at_its_file(tmp_path, capsys, text):
    repo(tmp_path, "github-workflow.json", ".github/workflows/ci.yml", text)
    [error] = errors(tmp_path, capsys)
    assert error["code"] == "E009" and error["file"].endswith("ci.yml")
