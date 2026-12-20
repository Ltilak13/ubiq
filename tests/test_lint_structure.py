"""The lint ratchet: a new lazy import, long function or long signature fails ruff."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

CASES = {
    "PLC0415": "def f():\n    import os\n    return os\n",
    "PLR0913": "def f(a, b, c, d, e, f, g, h, i, j, k, l):\n    return a\n",
    "PLR0915": "def f(x):\n" + "    x = x + 1\n" * 170 + "    return x\n",
    "C901": "def f(x):\n"
    + "".join(f"    if x == {n}:\n        return {n}\n" for n in range(46))
    + "    return 0\n",
}


@pytest.mark.repo
@pytest.mark.parametrize("code", sorted(CASES))
def test_new_structure_violation_fails_lint(code: str, tmp_path: Path) -> None:
    # tmp_path sits outside the repository, so point ruff at its settings.
    target = tmp_path / "src" / "ubiq" / "fresh.py"
    target.parent.mkdir(parents=True)
    target.write_text(CASES[code])
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--config",
            str(ROOT / "pyproject.toml"),
            "--no-cache",
            str(target),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert code in result.stdout, result.stdout + result.stderr


@pytest.mark.repo
def test_no_file_of_the_package_is_exempt_from_the_lazy_import_rule_and_the_thresholds_are_lowered() -> None:
    import tomllib

    lint = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["ruff"]["lint"]
    exempt = [glob for glob, codes in lint["per-file-ignores"].items()
              if "PLC0415" in codes and glob.startswith("src/")]
    assert exempt == []
    assert lint["mccabe"]["max-complexity"] <= 24
    assert lint["pylint"]["max-statements"] <= 94
