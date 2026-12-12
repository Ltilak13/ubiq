"""The suite runs git without the developer's configuration."""

import subprocess

from conftest import git


def test_global_and_system_configuration_are_not_read(tmp_path):
    git(tmp_path, "init", "-q")
    assert subprocess.run(["git", "config", "--global", "--list"], check=False, capture_output=True, text=True,
                          cwd=tmp_path).stdout == ""
    assert subprocess.run(["git", "config", "commit.gpgsign"], check=False, capture_output=True, text=True,
                          cwd=tmp_path).stdout == ""


def test_commit_uses_the_fixed_identity(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "commit", "-q", "--allow-empty", "-m", "x")
    assert git(tmp_path, "log", "-1", "--format=%an <%ae> %cn <%ce>") == "t <t@example.com> t <t@example.com>"
