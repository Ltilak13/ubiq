"""Step definitions for the scenarios that Markdown specs in docs/specs/*.md keep in ```gherkin fences.

A spec is a Markdown file whose prose says what a command reports and whose fenced
scenarios prove it. This module joins the fences of each spec into one Gherkin feature in a
temporary directory and binds it. Each scenario builds a small repository in a temporary
directory, runs `ubiq check` in it, and asserts the exit status and the diagnostics. Each
phrase is one literal pattern on one function (decision 0002).
"""

import atexit
import json
import re
import shutil
import tempfile
from pathlib import Path

import pytest

pytest.importorskip("pytest_bdd")  # the minimum-dependency and wheel jobs install pytest only

from pytest_bdd import given, parsers, scenarios, then, when

from ubiq.cli import main

SPECS = Path(__file__).resolve().parents[2] / "docs" / "specs"
FENCE = re.compile(r"^```gherkin\n(.*?)^```$", re.DOTALL | re.MULTILINE)


def gherkin(spec: Path) -> str:
    """The Gherkin that `spec` keeps in fenced blocks, in order, as one feature."""
    return "\n".join(FENCE.findall(spec.read_text(encoding="utf-8")))


def features() -> list[str]:
    """One feature file for each spec, written to a temporary directory that exit removes."""
    directory = Path(tempfile.mkdtemp(prefix="ubiq-spec-scenarios-"))
    atexit.register(shutil.rmtree, directory, ignore_errors=True)
    paths = []
    for spec in sorted(SPECS.glob("*.md")):
        feature = directory / f"{spec.stem}.feature"
        feature.write_text(gherkin(spec), encoding="utf-8")
        paths.append(str(feature))
    return paths


scenarios(*features())


@pytest.fixture
def repo(tmp_path):
    return {"root": tmp_path, "status": None, "diagnostics": []}


@given(parsers.parse('the file "{path}":'))
def _(repo, path, docstring):
    target = repo["root"] / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(docstring + "\n")


@when('I run "ubiq check"')
def _(repo, capsys):
    repo["status"] = main(["check", "--json", "--root", str(repo["root"])])
    repo["diagnostics"] = json.loads(capsys.readouterr().out)["diagnostics"]


@then(parsers.parse("it exits with status {status:d}"))
def _(repo, status):
    assert repo["status"] == status, repo["diagnostics"]


@then("it reports nothing")
def _(repo):
    assert repo["diagnostics"] == []


@then(parsers.parse("it reports no {code}"))
def _(repo, code):
    assert not [d for d in repo["diagnostics"] if d["code"] == code], repo["diagnostics"]


@then(parsers.parse('it reports {code} at "{path}" line {line:d} saying "{text}"'))
def _(repo, code, path, line, text):
    assert any(d["code"] == code and d["file"] == path and d["line"] == line and text in d["message"]
               for d in repo["diagnostics"]), repo["diagnostics"]
