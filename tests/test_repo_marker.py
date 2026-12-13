"""Tests of this repository's own files carry the `repo` marker, so CI runs them in one job."""

import subprocess
import sys
from pathlib import Path

import pytest
from test_dogfood_diagrams import replace_once

ROOT = Path(__file__).resolve().parents[1]


def _collected(*args):
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider",
                          "-W", "error::pytest.PytestUnknownMarkWarning", *args],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return {line for line in out.splitlines() if "::" in line}


@pytest.mark.repo
def test_the_repo_marker_selects_the_self_check_and_not_a_library_test():
    selected = _collected("-m", "repo", "tests/test_ubiq.py")
    rest = _collected("-m", "not repo", "tests/test_ubiq.py")
    assert "tests/test_ubiq.py::test_dogfood_ubiq_repo_is_clean" in selected
    assert "tests/test_ubiq.py::test_dogfood_ubiq_repo_is_clean" not in rest
    assert "tests/test_ubiq.py::test_init_scaffolds_and_passes_check" in rest


def test_a_replacement_that_changes_nothing_fails():
    assert replace_once("a b c", "b", "x") == "a x c"
    for text in ("a c", "b b"):
        with pytest.raises(AssertionError):
            replace_once(text, "b", "x")
