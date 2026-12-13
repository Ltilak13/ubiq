"""Pull request commits must not name an agent as author or co-author."""

import importlib.util
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_commit_authors.py"
_spec = importlib.util.spec_from_file_location("check_commit_authors", SCRIPT)
assert _spec is not None and _spec.loader is not None
check_commit_authors = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_commit_authors)


def _git(repo, *args, **env):
    import os

    full = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", **env}
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, env=full)


def _commit(repo, message, name="Ada Dev", email="ada@example.com"):
    _git(repo, "commit", "--allow-empty", "-m", message,
         GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email,
         GIT_COMMITTER_NAME=name, GIT_COMMITTER_EMAIL=email)


def _run(repo):
    return subprocess.run([sys.executable, str(SCRIPT), "base", "HEAD"], cwd=repo, check=False, capture_output=True, text=True)


def _repo(tmp_path):
    _git(tmp_path, "init", "-q", "-b", "main")
    _commit(tmp_path, "history on main", name="Claude", email="noreply@anthropic.com")
    _git(tmp_path, "tag", "base")
    return tmp_path


def test_human_commits_pass_and_history_before_base_is_ignored(tmp_path):
    repo = _repo(tmp_path)
    _commit(repo, "feat: change")
    assert _run(repo).returncode == 0


def test_agent_author_fails(tmp_path):
    repo = _repo(tmp_path)
    _commit(repo, "feat: change", name="Claude", email="noreply@anthropic.com")
    result = _run(repo)
    assert result.returncode == 1
    assert "names an agent" in result.stderr


def test_agent_co_author_trailer_fails(tmp_path):
    repo = _repo(tmp_path)
    _commit(repo, "feat: change\n\nCo-Authored-By: Claude Opus <noreply@anthropic.com>")
    assert _run(repo).returncode == 1


def test_human_co_author_trailer_passes(tmp_path):
    repo = _repo(tmp_path)
    _commit(repo, "feat: change\n\nCo-authored-by: Grace <grace@example.com>")
    assert _run(repo).returncode == 0
