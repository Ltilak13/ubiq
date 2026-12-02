"""The release smoke test's checks (scripts/smoke_release_wheel.py), run against the source CLI.

The release workflow runs the script on the exact wheel it publishes. These tests prove its
checks on every pull request: the expected next steps, a wheel missing a feature record, and
an adoption increment that advances or regresses.
"""

import importlib.util
import os
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("smoke_release_wheel", ROOT / "scripts/smoke_release_wheel.py")
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


def records(tmp_path, **features):
    folder = tmp_path / "features"
    folder.mkdir()
    for name, (status, requires) in features.items():
        (folder / f"{name}.md").write_text(f"---\nname: {name}\nstatus: {status}\nrequires: [{requires}]\n---\n")
    return folder


def test_next_steps_skip_adopted_features_and_hold_back_unmet_prerequisites(tmp_path):
    folder = records(tmp_path, glossary=("shipped", ""), schemas=("shipped", "glossary"),
                     queries=("shipped", "glossary, schemas"), drafts=("planned", "glossary"))
    assert smoke.expected_next(folder, ["glossary"]) == ["schemas"]
    assert smoke.expected_next(folder, ["glossary", "schemas"]) == ["queries"]


def test_a_wheel_missing_a_feature_record_fails_before_publishing(tmp_path):
    folder = records(tmp_path, glossary=("shipped", ""), schemas=("shipped", "glossary"))
    wheel = tmp_path / "ubiq-0.0.0-py3-none-any.whl"
    with ZipFile(wheel, "w") as archive:
        archive.writestr("ubiq/features/glossary.md", "")
    with pytest.raises(SystemExit, match="missing bundled feature records: ubiq/features/schemas.md"):
        smoke.check_feature_records(wheel, folder)
    with ZipFile(wheel, "a") as archive:
        archive.writestr("ubiq/features/schemas.md", "")
    smoke.check_feature_records(wheel, folder)


@pytest.fixture
def source_cli(tmp_path):
    """A `ubiq` executable that runs this checkout, standing in for the installed wheel."""
    cli = tmp_path / "bin" / "ubiq"
    cli.parent.mkdir()
    cli.write_text(f'#!/bin/sh\nPYTHONPATH="{ROOT / "src"}" exec "{sys.executable}" -m ubiq.cli "$@"\n')
    cli.chmod(0o755)
    return cli


@pytest.fixture
def glossary_only(tmp_path):
    repo = tmp_path / "repo"
    (repo / "glossary").mkdir(parents=True)
    (repo / "glossary" / "widget.md").write_text("---\nterm: widget\nns: example\n---\n\nA tracked item.\n")
    (repo / "ubiq.yaml").write_text("glossary: ['glossary/*.md']\n")
    return repo


@pytest.mark.skipif(os.name == "nt", reason="the stand-in CLI is a shell script")
def test_one_adoption_step_advances_the_next_steps(source_cli, glossary_only):
    used = ["glossary"]
    smoke.check_adoption(source_cli, glossary_only, used, smoke.expected_next(smoke.RECORDS, used))
    (glossary_only / "glossary.schema.json").write_text(
        '{"type":"object","required":["term"],"properties":{"term":{"type":"string"}}}\n')
    (glossary_only / "ubiq.yaml").write_text(
        "glossary: ['glossary/*.md']\nschemas:\n  - schema: glossary.schema.json\n"
        "    files: ['glossary/*.md']\n    format: frontmatter\n")
    used = ["glossary", "frontmatter-schemas"]
    smoke.check_adoption(source_cli, glossary_only, used, smoke.expected_next(smoke.RECORDS, used))


@pytest.mark.skipif(os.name == "nt", reason="the stand-in CLI is a shell script")
def test_a_regressed_recommendation_fails_the_release(source_cli, glossary_only):
    with pytest.raises(SystemExit, match="Expected used=\\['glossary'\\] and next=\\['not-a-feature'\\]"):
        smoke.check_adoption(source_cli, glossary_only, ["glossary"], ["not-a-feature"])
