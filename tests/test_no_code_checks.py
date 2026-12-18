"""The no-code checks sample passes ubiq check, and ubiq check can fail it."""
import os
import platform
import re
import shutil
import subprocess
import sys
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


# -- simplification-2/release-recipe-tag: the recipe takes the ubiq hook from the checkout ---

def _run_recipe_with_stub_tools(tmp_path, config):
    """Run the recipe script in a fixture checkout whose tools are stubs; return the run and
    the pre-commit config that the script handed to pre-commit."""
    root = tmp_path / 'checkout'
    (root / 'scripts').mkdir(parents=True)
    (root / 'examples/no-code-checks').mkdir(parents=True)
    for name in ('check_no_code_recipe.sh', 'install_vale.sh', 'vale-pin.env'):
        shutil.copy(ROOT / 'scripts' / name, root / 'scripts')
    (root / 'examples/no-code-checks/.pre-commit-config.yaml').write_text(config)
    git = ['git', '-C', str(root), '-c', 'user.name=t', '-c', 'user.email=t@example.com']
    subprocess.run([*git, 'init', '--quiet'], check=True)
    subprocess.run([*git, 'add', '.'], check=True)
    subprocess.run([*git, 'commit', '--quiet', '--no-verify', '-m', 'fixture'], check=True)
    head = subprocess.run([*git, 'rev-parse', 'HEAD'], check=True, capture_output=True, text=True).stdout.strip()
    stubs, seen = tmp_path / 'stubs', tmp_path / 'seen.yaml'
    stubs.mkdir()
    for tool in ('curl', 'sha256sum', 'tar', 'python', 'npm', 'ubiq', 'cue', 'vale', 'pre-commit'):
        body = f'cp .pre-commit-config.yaml "{seen}"\n' if tool == 'pre-commit' else ''
        if tool == 'sha256sum':
            # The recipe pipes the checksum line in under pipefail. A stub that exits before
            # it reads the line gives the writer SIGPIPE, and the recipe ends with status 141.
            body = 'cat > /dev/null\n'
        (stubs / tool).write_text(f'#!/bin/sh\n{body}exit 0\n')
        (stubs / tool).chmod(0o755)
    env = {**os.environ, 'PATH': f"{stubs}{os.pathsep}{os.environ['PATH']}"}
    done = subprocess.run(['bash', str(root / 'scripts/check_no_code_recipe.sh')], check=False, env=env,
                          capture_output=True, text=True, timeout=120)
    return done, root, head, seen


@pytest.mark.skipif(sys.platform == 'win32', reason='the recipe script is a bash script')
def test_the_recipe_takes_the_ubiq_hook_from_the_checkout_not_from_the_pinned_tag(tmp_path):
    """The release pins the example to a tag that exists only after its last step, so
    pre-commit must not be asked for that tag."""
    config = (SAMPLE / '.pre-commit-config.yaml').read_text()
    unreleased = re.sub(r'rev: v[\d.]+', 'rev: v999.0.0', config)
    assert unreleased != config
    done, root, head, seen = _run_recipe_with_stub_tools(tmp_path, unreleased)
    assert done.returncode == 0, done.stderr
    repos = yaml.safe_load(seen.read_text())['repos']
    assert {'repo': str(root), 'rev': head, 'hooks': [{'id': 'ubiq-check'}]} in repos
    assert 'v999.0.0' not in seen.read_text()
    assert [repo for repo in repos if repo['repo'] == 'local'] == [
        repo for repo in yaml.safe_load(config)['repos'] if repo['repo'] == 'local']


@pytest.mark.skipif(sys.platform == 'win32', reason='the recipe script is a bash script')
def test_the_recipe_fails_when_the_example_has_no_ubiq_pin_to_replace(tmp_path):
    config = (SAMPLE / '.pre-commit-config.yaml').read_text().replace(
        'https://github.com/Ltilak13/ubiq', 'https://example.com/other')
    done, _root, _head, seen = _run_recipe_with_stub_tools(tmp_path, config)
    assert done.returncode == 1 and 'No ubiq pin to replace' in done.stderr
    assert not seen.exists()
