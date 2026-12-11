"""`ubiq doctor` checks that the running ubiq imports from the checkout's src/."""
from pathlib import Path

import ubiq
from ubiq.cli import main

RUNNING = Path(ubiq.__file__).resolve().parent


def test_doctor_passes_when_ubiq_imports_from_the_checkout(tmp_path, capsys):
    # A checkout whose src/ points at the running package, so this holds for an
    # editable install and for an installed wheel alike.
    (tmp_path / "src").symlink_to(RUNNING.parent, target_is_directory=True)
    (tmp_path / "tests").mkdir()
    assert main(["doctor", "--root", str(tmp_path / "tests")]) == 0
    assert "ok" in capsys.readouterr().out


def test_doctor_fails_and_names_both_paths_when_another_ubiq_shadows_the_checkout(tmp_path, capsys):
    (tmp_path / "src" / "ubiq").mkdir(parents=True)
    (tmp_path / "src" / "ubiq" / "__init__.py").write_text("")
    assert main(["doctor", "--root", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert str(RUNNING) in err
    assert str((tmp_path / "src" / "ubiq").resolve()) in err


def test_doctor_outside_a_ubiq_checkout_says_so_without_failing(tmp_path, capsys):
    assert main(["doctor", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "no ubiq checkout" in out
    assert str(RUNNING) in out
