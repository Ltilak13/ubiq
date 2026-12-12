"""The no-code checks sample passes ubiq check, and ubiq check can fail it."""
import os
import platform
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / 'examples/no-code-checks'


def test_sample_passes_ubiq_check(capsys):
    assert main(['check', '--root', str(SAMPLE)]) == 0
    assert '0 errors, 0 warnings' in capsys.readouterr().out


def test_sample_fails_ubiq_check_on_invalid_frontmatter(tmp_path, capsys):
    copy = tmp_path / 'sample'
    shutil.copytree(SAMPLE, copy, ignore=shutil.ignore_patterns('node_modules'))
    spec = copy / 'specs/reservation.md'
    spec.write_text(spec.read_text().replace('status: accepted', 'status: unknown'))
    assert main(['check', '--root', str(copy)]) == 1
    assert 'reservation.md' in capsys.readouterr().out


def test_sample_fails_ubiq_check_on_broken_link(tmp_path, capsys):
    copy = tmp_path / 'sample'
    shutil.copytree(SAMPLE, copy, ignore=shutil.ignore_patterns('node_modules'))
    readme = copy / 'README.md'
    readme.write_text(readme.read_text().replace('specs/reservation.md', 'specs/missing.md'))
    assert main(['check', '--root', str(copy)]) == 1
    capsys.readouterr()


# -- no-code-spec AC2: every check runs in pre-commit and CI with no agent -----------------

def test_the_sample_runs_every_check_in_pre_commit():
    config = yaml.safe_load((SAMPLE / '.pre-commit-config.yaml').read_text())
    hooks = {hook['id'] for repo in config['repos'] for hook in repo['hooks']}
    assert {'ubiq-check', 'cue-vet', 'vale', 'cucumber'} <= hooks


@pytest.mark.repo
def test_ci_runs_the_recipe_on_every_push_and_pull_request():
    workflow = yaml.safe_load((ROOT / '.github/workflows/no-code-checks.yml').read_text())
    triggers = workflow[True] if True in workflow else workflow['on']  # YAML 1.1 reads `on` as true
    assert triggers['push']['branches'] == ['main'] and 'pull_request' in triggers
    runs = [step.get('run', '') for job in workflow['jobs'].values() for step in job.get('steps', [])]
    assert 'scripts/check_no_code_recipe.sh' in runs


@pytest.mark.repo
def test_the_no_code_recipe_passes_with_no_agent():
    """Runs the published recipe end to end: it installs cue and vale by checksum, then runs
    ubiq check, cue vet, vale, cucumber, and pre-commit on a copy of the sample.

    It needs Linux x86-64, network access, and npm, and takes a minute or two, so it runs only
    where UBIQ_RUN_RECIPE=1 (the jobs that prove records for the sync). A skip withholds the
    proof; it never counts as a pass.
    """
    if os.environ.get('UBIQ_RUN_RECIPE') != '1':
        pytest.skip('set UBIQ_RUN_RECIPE=1 to run the no-code recipe')
    if platform.system() != 'Linux' or platform.machine() not in ('x86_64', 'AMD64'):
        pytest.skip('the recipe downloads Linux x86-64 builds of cue and vale')
    missing = [tool for tool in ('curl', 'npm', 'sha256sum') if shutil.which(tool) is None]
    if missing:
        pytest.skip(f"the recipe needs {', '.join(missing)}")
    done = subprocess.run(['bash', str(ROOT / 'scripts/check_no_code_recipe.sh')], cwd=ROOT,
                          capture_output=True, text=True, timeout=900, check=False)
    assert done.returncode == 0, (done.stdout + done.stderr)[-4000:]
