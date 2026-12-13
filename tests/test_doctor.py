"""scripts/doctor.py checks that the running ubiq imports from the checkout's src/."""
import importlib.util
from pathlib import Path

import pytest

import ubiq
from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "doctor.py"
RUNNING = Path(ubiq.__file__).resolve().parent


def _doctor():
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
