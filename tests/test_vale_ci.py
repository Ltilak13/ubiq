"""Vale runs on this repository's prose in CI, from one pin that every script reads (decision 0032)."""

import json
import re
import subprocess
from pathlib import Path

import pytest
import yaml

from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.repo
SCRIPTS = [ROOT / "scripts" / name for name in ("install_vale.sh", "check_vale.sh", "check_no_code_recipe.sh")]


def _pin():
    return dict(line.split("=", 1) for line in (ROOT / "scripts/vale-pin.env").read_text().splitlines()
                if line and not line.startswith("#"))


def test_one_file_pins_vale_and_no_script_names_a_version_or_checksum_of_its_own():
    pin = _pin()
    assert re.fullmatch(r"\d+\.\d+\.\d+", pin["VALE_VERSION"]) and re.fullmatch(r"[0-9a-f]{64}", pin["VALE_SHA256"])
    for script in SCRIPTS:
        text = script.read_text()
        assert pin["VALE_VERSION"] not in text and pin["VALE_SHA256"] not in text, script.name
        assert not re.search(r"vale_version|errata-ai/vale", text) or script.name == "install_vale.sh", script.name
    assert "vale-pin.env" in (ROOT / "scripts/install_vale.sh").read_text()
    for name in ("check_vale.sh", "check_no_code_recipe.sh"):
        assert "install_vale.sh" in (ROOT / "scripts" / name).read_text()


def test_the_pin_is_not_a_ubiq_install_pin():
    # The release workflow rewrites the install pins of PINNED_DOCS; the Vale pin is in none of them.
    docs = (ROOT / "scripts/check_release_docs.py").read_text()
    assert "vale" not in docs.lower()


def test_the_published_recipe_names_the_pinned_version():
    assert f"| vale | {_pin()['VALE_VERSION']} |" in (ROOT / "docs/no-code-checks.md").read_text()


def test_the_vale_job_runs_the_script_on_the_top_of_a_stack_after_ubiq_check():
    job = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())["jobs"]["vale"]
    assert job["needs"] == "stack" and job["if"] == "needs.stack.outputs.top == 'true'"
    runs = [step["run"] for step in job["steps"] if "run" in step]
    assert runs.index("ubiq check") < runs.index("scripts/check_vale.sh")
    assert "scenarios" not in job["needs"]


def test_the_ini_runs_the_generated_style_on_live_docs_and_the_hedging_style_on_the_spec():
    ini = (ROOT / ".vale.ini").read_text()
    live = re.search(r"\[\{([^}]*)\}\]\nBasedOnStyles = Ubiq\n", ini).group(1).split(",")
    assert live == ["README.md", "AGENTS.md", "docs/*.md", "docs/agents/**/*.md", "docs/policies/**/*.md",
                    "docs/goals/**/*.md", "skills/**/*.md"]
    spec = re.search(r"\[\{([^}]*)\}\]\nBasedOnStyles = Spec\n", ini).group(1).split(",")
    assert spec == ["docs/spec.md", "src/ubiq/features/*.md"]
    assert "Vale.Spelling" not in ini and "Vocab = Ubiq" in ini
    assert (ROOT / ".vale/styles/Spec/Hedging.yml").is_file()
    generated = [".vale/styles/Ubiq/Swap.yml", ".vale/styles/config/vocabularies/Ubiq/accept.txt"]
    ignored = subprocess.run(["git", "check-ignore", *generated], cwd=ROOT, check=False, capture_output=True, text=True)
    assert ignored.stdout.split() == generated


def test_this_repository_exports_a_valid_style_and_no_use_instead_word_conflicts(capsys):
    assert main(["terms", "--format", "vale-swap", "--root", str(ROOT)]) == 0
    assert yaml.safe_load(capsys.readouterr().out)["extends"] == "substitution"
    main(["check", "--json", "--root", str(ROOT)])
    assert [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] == "W030"] == []
