"""The first-finding demo reaches a real finding on a fresh repository."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "demo_first_finding.sh"


def test_a_fresh_repository_reaches_a_finding():
    ubiq = Path(sys.executable).with_name("ubiq")
    env = {**os.environ, "UBIQ": str(ubiq)}
    result = subprocess.run(
        ["bash", str(SCRIPT)], check=False, env=env, capture_output=True, text=True, timeout=90
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "E002 unresolved reference" in result.stdout
    assert "first finding in" in result.stdout


def test_the_demo_fails_when_no_finding_prints(tmp_path):
    fake = tmp_path / "ubiq"
    fake.write_text("#!/bin/sh\nexit 0\n")
    fake.chmod(0o755)
    env = {**os.environ, "UBIQ": str(fake)}
    result = subprocess.run(
        ["bash", str(SCRIPT)], check=False, env=env, capture_output=True, text=True, timeout=90
    )
    assert result.returncode != 0


def test_the_readme_links_the_demo():
    readme = (ROOT / "README.md").read_text()
    assert "(scripts/demo_first_finding.sh)" in readme
    assert SCRIPT.is_file()
