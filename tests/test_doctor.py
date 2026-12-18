"""scripts/doctor.py checks that the running ubiq imports from the checkout's src/."""
import importlib.util
import sys
from pathlib import Path

import pytest

import ubiq
from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "doctor.py"
RUNNING = Path(ubiq.__file__).resolve().parent


@pytest.fixture(autouse=True)
def _human_identity(monkeypatch):
    """Pin the git identity so each test sets it and none reads the developer's config."""
    monkeypatch.delenv("CI", raising=False)
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "Ada Dev")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "ada@example.com")


def _checkout(tmp_path):
    (tmp_path / "src").symlink_to(RUNNING.parent, target_is_directory=True)
    return tmp_path


def _doctor():
    # The script imports its sibling check_commit_authors, as it does when run directly.
    if str(SCRIPT.parent) not in sys.path:
        sys.path.insert(0, str(SCRIPT.parent))
    spec = importlib.util.spec_from_file_location("doctor", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_doctor_script_passes_when_ubiq_imports_from_the_checkout(tmp_path, capsys):
    # A checkout whose src/ points at the running package, so this holds for an
    # editable install and for an installed wheel alike.
    (tmp_path / "src").symlink_to(RUNNING.parent, target_is_directory=True)
    (tmp_path / "tests").mkdir()
    assert _doctor().main(["--root", str(tmp_path / "tests")]) == 0
    assert "ok" in capsys.readouterr().out


def test_the_doctor_script_fails_and_names_both_paths_when_another_ubiq_shadows_the_checkout(tmp_path, capsys):
    (tmp_path / "src" / "ubiq").mkdir(parents=True)
    (tmp_path / "src" / "ubiq" / "__init__.py").write_text("")
    assert _doctor().main(["--root", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert str(RUNNING) in err
    assert str((tmp_path / "src" / "ubiq").resolve()) in err


@pytest.mark.parametrize(
    ("name", "email"),
    [("Claude", "noreply@anthropic.com"), ("Ada Dev", "bot@openai.com")],
)
def test_the_doctor_script_fails_when_the_git_identity_names_an_agent(tmp_path, capsys, monkeypatch, name, email):
    monkeypatch.setenv("GIT_AUTHOR_NAME", name)
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", email)
    assert _doctor().main(["--root", str(_checkout(tmp_path))]) == 1
    err = capsys.readouterr().err
    assert f"{name} <{email}>" in err
    assert "git config user.name" in err
    assert "git config user.email" in err


def test_the_doctor_script_fails_when_no_git_identity_is_set(tmp_path, capsys, monkeypatch):
    for var in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
        monkeypatch.delenv(var)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("EMAIL", "")
    # macOS builds an identity from the account and host name unless git is told to use only config.
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "user.useConfigOnly")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "true")
    assert _doctor().main(["--root", str(_checkout(tmp_path))]) == 1
    assert "git config user.email" in capsys.readouterr().err


def test_the_doctor_script_skips_the_identity_check_in_ci_where_no_job_commits(tmp_path, monkeypatch):
    monkeypatch.setenv("CI", "true")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Claude")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "noreply@anthropic.com")
    assert _doctor().main(["--root", str(_checkout(tmp_path))]) == 0


def test_the_doctor_script_uses_the_rule_of_check_commit_authors():
    module = _doctor()
    import check_commit_authors

    assert module.names_agent is check_commit_authors.names_agent


def test_the_doctor_script_outside_a_ubiq_checkout_says_so_without_failing(tmp_path, capsys):
    assert _doctor().main(["--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "no ubiq checkout" in out
    assert str(RUNNING) in out


def test_ubiq_has_no_doctor_command(capsys):
    """Only this repository needs the check, so it left the CLI without a hidden name (decision 0024)."""
    with pytest.raises(SystemExit) as exit_:
        main(["doctor"])
    assert exit_.value.code == 2
    assert "invalid choice: 'doctor'" in capsys.readouterr().err


@pytest.mark.repo
def test_dev_env_runs_the_doctor_script():
    text = (ROOT / "scripts" / "dev-env.sh").read_text()
    assert ".venv/bin/python scripts/doctor.py" in text
    assert "ubiq doctor" not in text
