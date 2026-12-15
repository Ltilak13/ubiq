"""The `runtime` marker: run a test only where a feature's declared runtime is met.

    @pytest.mark.runtime(python=">=3.11", extra="jsonpath", module="jsonpath_ng")

The keywords are those of `ubiq.support.unmet`; an unmet requirement skips the
test with the same actionable message a user would see.
"""

import contextlib
import io
import json
import os
import subprocess
from pathlib import Path

import pytest

from ubiq.build import build
from ubiq.cli import main
from ubiq.support import unmet

_config = None

GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
}


@pytest.fixture(autouse=True)
def isolated_git(monkeypatch):
    """Keep the developer's git configuration out of every test.

    A global `commit.gpgsign = true` or a signing key would otherwise fail every
    test that commits. Git reads no global or system file, and the author and
    committer are fixed.
    """
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for name, value in GIT_IDENTITY.items():
        monkeypatch.setenv(name, value)


@pytest.fixture(autouse=True)
def serial_github_reads(monkeypatch):
    """Read GitHub one request after another, so a test may assert the order of a fake's calls.

    `tests/test_concurrent_reads.py` sets `UBIQ_GITHUB_WORKERS` itself to test the pool.
    """
    monkeypatch.setenv("UBIQ_GITHUB_WORKERS", "1")


REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def repo_build():
    """One build of this checkout, shared by every test that reads the repository's own records."""
    return build(REPO_ROOT)


@pytest.fixture(scope="session")
def repo_check():
    """The `ubiq check --json` exit status and report of this checkout, run once per session."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        status = main(["check", "--root", str(REPO_ROOT), "--json"])
    return status, json.loads(out.getvalue())


def git(root, *args):
    """Run git in `root` and return its stripped standard output; a failure raises."""
    return subprocess.run(["git", "-C", str(root), "-c", "core.hooksPath=/dev/null", *args],
                          capture_output=True, text=True, check=True).stdout.strip()


def pytest_configure(config):
    global _config
    _config = config
    config.addinivalue_line(
        "markers",
        "runtime(python=None, extra=None, module=None, feature=None): skip unless the "
        "declared Python version, pip extra, or module is available")
    config.addinivalue_line(
        "markers",
        "repo: reads this repository's own files (records, workflows, hooks, skills), so it "
        "runs in the repo-tests CI job; the test matrix runs `-m 'not repo'`")


def pytest_runtest_setup(item):
    """Skip a test whose `@pytest.mark.runtime(python=..., extra=..., module=...)` is unmet;
    the marker takes the keywords of `ubiq.support.unmet`."""
    for marker in item.iter_markers("runtime"):
        if marker.args:
            raise TypeError("the runtime marker takes keyword arguments only")
        reason = unmet(**marker.kwargs)
        if reason:
            pytest.skip(reason)


@pytest.hookimpl(tryfirst=True, optionalhook=True)
def pytest_bdd_apply_tag(tag, function):
    """Register each Gherkin tag as a marker before pytest-bdd applies it.

    Feature files tag scenarios with free-form identifiers (criteria such as
    `@AC4`, plan steps, scenario and requirement ids), so they cannot be a
    fixed list. Returning None leaves pytest-bdd to apply the marker.
    """
    if _config is not None:
        _config.addinivalue_line("markers", f"{tag}: Gherkin tag")
