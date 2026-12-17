"""Release versions have one source and updates preserve unrelated metadata."""

import json
import os
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import pytest
import yaml
from conftest import git

import ubiq

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/release_version.py"


def test_runtime_version_uses_package_metadata(monkeypatch):
    import importlib
    import importlib.metadata

    monkeypatch.setattr(importlib.metadata, "version", lambda name: "9.8.7")
    try:
        assert importlib.reload(ubiq).__version__ == "9.8.7"
    finally:
        monkeypatch.undo()
        importlib.reload(ubiq)
    assert ubiq.__version__ == version("ubiq")


@pytest.mark.repo
@pytest.mark.parametrize("bump, expected_version", [("patch", "0.7.2"), ("minor", "0.8.0"),
                                                   ("major", "1.0.0"), ("invalid", None)])
@pytest.mark.skipif(sys.version_info < (3, 11), reason="The workflow uses Python 3.12 and tomllib.")
def test_release_version_update(tmp_path, bump, expected_version):
    source = '[project]\nname = "ubiq"\nversion = "0.7.1"\n\n[tool.example]\nvalue = "0.7.1"\n'
    path = tmp_path / "pyproject.toml"
    path.write_text(source)
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    git(tmp_path, "add", "pyproject.toml")
    git(tmp_path, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "commit", "-m", "Initial")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "version"],
        cwd=tmp_path,
        env={**os.environ, "RELEASE_BUMP": bump, "RELEASE_BASE_SHA": "HEAD", "GITHUB_OUTPUT": str(tmp_path / "output")},
        capture_output=True,
        text=True,
        check=False,
    )
    valid = expected_version is not None
    assert (result.returncode == 0) == valid, result.stderr
    expected = source.replace('version = "0.7.1"', f'version = "{expected_version}"') if valid else source
    assert path.read_text() == expected


def _release_repo(tmp_path):
    remote = tmp_path / 'remote.git'
    subprocess.run(['git', 'init', '--bare', str(remote)], check=True, capture_output=True)
    repo = tmp_path / 'repo'
    subprocess.run(['git', 'init', '-b', 'main', str(repo)], check=True, capture_output=True)
    git(repo, 'config', 'user.name', 'Release test')
    git(repo, 'config', 'user.email', 'release@example.invalid')
    (repo / 'pyproject.toml').write_text('[project]\nname = "ubiq"\nversion = "0.7.3"\n')
    rulesets = repo / '.github' / 'rulesets'
    rulesets.mkdir(parents=True)
    (rulesets / 'main-required-checks.json').write_text(json.dumps({'rules': [
        {'type': 'required_status_checks', 'parameters': {'required_status_checks': [
            {'context': 'quality', 'integration_id': 15368},
            {'context': 'pr-title', 'integration_id': 15368}]}}]}))
    git(repo, 'add', 'pyproject.toml', '.github')
    git(repo, 'commit', '-m', 'Initial version')
    git(repo, 'remote', 'add', 'origin', str(remote))
    git(repo, 'push', '-u', 'origin', 'main')
    binaries = tmp_path / 'bin'
    binaries.mkdir()
    gh = binaries / 'gh'
    gh.write_text('#!/bin/sh\n'
                  'if [ "$1" = api ]; then\n'
                  '  if [ -n "$GH_CHECK_RUNS" ]; then cat "$GH_CHECK_RUNS"; else echo 1; fi; exit 0\n'
                  'fi\n'
                  'if [ "$1" = workflow ]; then printf "%s\\n" "$*" >> "$GH_DISPATCH_LOG"; exit 0; fi\n'
                  'if [ "$2" = view ]; then\n'
                  '  [ -n "$GH_DRAFT_STATE" ] || exit 1\n'
                  '  echo "$GH_DRAFT_STATE"; exit 0\n'
                  'fi\n'
                  'printf "%s\\n" "$*" >> "$GH_LOG"\n')
    gh.chmod(0o755)
    wheel = tmp_path / 'ubiq-0.7.4-py3-none-any.whl'
    wheel.touch()
    env = {**os.environ, 'RELEASE_WHEEL': str(wheel), 'PATH': f'{binaries}{os.pathsep}{os.environ["PATH"]}',
           'RELEASE_TAG': 'v0.7.4', 'RELEASE_BUMP': 'patch',
           'RELEASE_BASE_SHA': git(repo, 'rev-parse', 'HEAD'), 'DEFAULT_BRANCH': 'main',
           'GH_REPO': 'example/ubiq', 'GH_LOG': str(tmp_path / 'gh.log'),
           'GITHUB_OUTPUT': str(tmp_path / 'output'), 'RUNNER_TEMP': str(tmp_path),
           'GH_CHECK_RUNS': str(_check_runs(tmp_path, quality='success', **{'pr-title': 'skipped'})),
           'GH_DISPATCH_LOG': str(tmp_path / 'dispatch.log'), 'RELEASE_POLL_SECONDS': '0'}
    return repo, remote, env


def _check_runs(tmp_path, **conclusions):
    path = tmp_path / 'check-runs.json'
    path.write_text(json.dumps({'check_runs': [
        {'id': index, 'name': name, 'app': {'id': 15368},
         'status': 'in_progress' if conclusion is None else 'completed', 'conclusion': conclusion}
        for index, (name, conclusion) in enumerate(conclusions.items(), 1)]}))
    return path


def _release_step(repo, env, prefix):
    workflow = Path(__file__).resolve().parents[1] / '.github/workflows/release-version.yml'
    jobs = yaml.safe_load(workflow.read_text())['jobs']
    steps = next(iter(jobs.values()))['steps']
    step = next(s for s in steps if s.get('name', '').startswith(prefix))
    script = step['run'].replace('python scripts/release_version.py', f'"{sys.executable}" "{SCRIPT}"')
    return subprocess.run(['bash', '-e', '-o', 'pipefail', '-c', script], cwd=repo,
                          env=env, capture_output=True, text=True, check=False)


@pytest.mark.skipif(sys.version_info < (3, 11), reason='The workflow uses Python 3.12 and tomllib.')
def test_release_tags_the_version_commit_before_publication(tmp_path):
    repo, remote, env = _release_repo(tmp_path)
    original = git(repo, 'rev-parse', 'HEAD')
    for prefix in ('Update the package version', 'Commit and push'):
        result = _release_step(repo, env, prefix)
        assert result.returncode == 0, result.stderr
    tagged = git(remote, 'rev-parse', 'refs/tags/v0.7.4^{commit}')
    assert tagged == git(remote, 'rev-parse', 'refs/heads/main')
    assert tagged != original
    assert 'version = "0.7.4"' in git(remote, 'show', f'{tagged}:pyproject.toml')
    result = _release_step(repo, env, 'Publish GitHub release')
    assert result.returncode == 0, result.stderr
    assert Path(env['GH_LOG']).read_text().splitlines() == [
        f"release create v0.7.4 --verify-tag --title v0.7.4 --generate-notes {env['RELEASE_WHEEL']}",
    ]


@pytest.mark.parametrize("draft_state", ["", "true", "false"])
def test_release_retry_detects_an_already_published_release(tmp_path, draft_state):
    repo, _, env = _release_repo(tmp_path)
    env["GH_DRAFT_STATE"] = draft_state
    result = _release_step(repo, env, "Find an already published release")
    assert result.returncode == 0, result.stderr
    output = Path(env["GITHUB_OUTPUT"])
    assert (output.read_text() if output.exists() else "") == (
        "exists=true\n" if draft_state == "false" else ""
    )


@pytest.mark.parametrize("draft_state", ["true", "false"])
def test_release_handles_existing_draft_or_published_release(tmp_path, draft_state):
    repo, _, env = _release_repo(tmp_path)
    env["GH_DRAFT_STATE"] = draft_state
    result = _release_step(repo, env, "Publish GitHub release")
    assert result.returncode == 0, result.stderr
    log = Path(env["GH_LOG"])
    if draft_state == "true":
        assert log.read_text().splitlines() == [
            f"release upload v0.7.4 {env['RELEASE_WHEEL']} --clobber",
            "release edit v0.7.4 --draft=false",
        ]
    else:
        assert not log.exists()


@pytest.mark.skipif(sys.version_info < (3, 11), reason='The workflow uses Python 3.12 and tomllib.')
def test_release_retry_keeps_existing_tag_and_newer_main(tmp_path):
    repo, remote, env = _release_repo(tmp_path)
    for prefix in ('Update the package version', 'Commit and push'):
        result = _release_step(repo, env, prefix)
        assert result.returncode == 0, result.stderr
    tagged = git(remote, 'rev-parse', 'refs/tags/v0.7.4')
    (repo / 'next.md').write_text('Next change\n')
    git(repo, 'add', 'next.md')
    git(repo, 'commit', '-m', 'Next change')
    git(repo, 'push', 'origin', 'main')
    newer = git(remote, 'rev-parse', 'main')
    result = _release_step(repo, env, 'Update the package version')
    assert result.returncode == 0, result.stderr
    assert Path(env['GITHUB_OUTPUT']).read_text().endswith('existing=true\n')
    assert git(repo, 'rev-parse', 'HEAD') == tagged
    assert git(remote, 'rev-parse', 'main') == newer
    assert git(remote, 'rev-parse', 'refs/tags/v0.7.4') == tagged
    result = _release_step(repo, env, 'Publish GitHub release')
    assert result.returncode == 0, result.stderr
    assert 'release create v0.7.4 --verify-tag' in Path(env['GH_LOG']).read_text()


@pytest.mark.skipif(sys.version_info < (3, 11), reason='The workflow uses Python 3.12 and tomllib.')
def test_release_rejects_a_tag_with_wrong_package_version(tmp_path):
    repo, remote, env = _release_repo(tmp_path)
    original = git(repo, 'rev-parse', 'HEAD')
    git(repo, 'tag', 'v0.7.4')
    git(repo, 'push', 'origin', 'refs/tags/v0.7.4')
    result = _release_step(repo, env, 'Update the package version')
    assert result.returncode != 0
    assert 'Refusing to move' in result.stderr
    assert git(remote, 'rev-parse', 'refs/tags/v0.7.4') == original
    assert git(repo, 'status', '--porcelain') == ''


@pytest.mark.skipif(sys.version_info < (3, 11), reason='The workflow uses Python 3.12 and tomllib.')
def test_release_does_not_push_tag_when_main_advances(tmp_path):
    repo, remote, env = _release_repo(tmp_path)
    result = _release_step(repo, env, 'Update the package version')
    assert result.returncode == 0, result.stderr
    other = tmp_path / 'other'
    subprocess.run(['git', 'clone', '--branch', 'main', str(remote), str(other)],
                   check=True, capture_output=True)
    git(other, 'config', 'user.name', 'Release test')
    git(other, 'config', 'user.email', 'release@example.invalid')
    (other / 'new.md').write_text('Concurrent update\n')
    git(other, 'add', 'new.md')
    git(other, 'commit', '-m', 'Concurrent update')
    git(other, 'push', 'origin', 'main')
    advanced = git(remote, 'rev-parse', 'main')
    result = _release_step(repo, env, 'Commit and push')
    assert result.returncode != 0
    assert git(remote, 'rev-parse', 'main') == advanced
    assert git(remote, 'tag', '--list', 'v0.7.4') == ''
    assert not Path(env['GH_LOG']).exists()


@pytest.mark.parametrize("messages, expected", [
    (["fix(parser): handle empty input"], "0.7.4"),
    (["fix: bug", "feat: option", "fix: another bug"], "0.8.0"),
    (["feat!: remove old API", "fix: bug"], "1.0.0"),
    (["refactor(api)!: remove old API"], "1.0.0"),
    (["chore: cleanup\n\nBREAKING CHANGE: remove old API"], "1.0.0"),
    (["fix: cleanup\n\nBREAKING-CHANGE: remove old API"], "1.0.0"),
    (["FEAT(parser): option"], "0.8.0"),
    (["docs: clarify usage", "ci: checks", "ordinary commit"], None),
    ([], None),
])
@pytest.mark.skipif(sys.version_info < (3, 11), reason="Requires tomllib.")
def test_conventional_commit_selection(tmp_path, messages, expected):
    repo, _, env = _release_repo(tmp_path)
    git(repo, "tag", "v0.7.3")
    for message in messages:
        git(repo, "commit", "--allow-empty", "-m", message)
    env.update(RELEASE_BUMP="auto", RELEASE_TAG="", RELEASE_BASE_SHA=git(repo, "rev-parse", "HEAD"))
    result = _release_step(repo, env, "Update the package version")
    assert result.returncode == 0, result.stderr
    output = Path(env["GITHUB_OUTPUT"]).read_text()
    if expected:
        assert f"tag=v{expected}\n" in output
        assert f'version = "{expected}"' in (repo / "pyproject.toml").read_text()
    else:
        assert output == "release=false\n"
        assert git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize("requested, valid", [
    ("v1.2.3", True), ("1.2.3", True), ("v01.2.3", False),
    ("1.2.3rc1", False), ("1.2.3\nignored", False), ("0.7.2", False),
])
@pytest.mark.skipif(sys.version_info < (3, 11), reason="Requires tomllib.")
def test_exact_version_override(tmp_path, requested, valid):
    repo, _, env = _release_repo(tmp_path)
    # Exact versions take precedence, including when auto has no baseline tag.
    env.update(RELEASE_TAG=requested, RELEASE_BUMP="auto")
    result = _release_step(repo, env, "Update the package version")
    assert (result.returncode == 0) == valid, result.stderr
    if valid:
        assert "tag=v1.2.3\n" in Path(env["GITHUB_OUTPUT"]).read_text()
    else:
        assert git(repo, "status", "--porcelain") == ""


@pytest.mark.skipif(sys.version_info < (3, 11), reason="Requires tomllib.")
def test_auto_retry_uses_dispatch_commit(tmp_path):
    repo, remote, env = _release_repo(tmp_path)
    git(repo, "tag", "v0.7.3")
    git(repo, "commit", "--allow-empty", "-m", "fix: regression")
    env.update(RELEASE_BUMP="auto", RELEASE_TAG="", RELEASE_BASE_SHA=git(repo, "rev-parse", "HEAD"))
    result = _release_step(repo, env, "Update the package version")
    assert result.returncode == 0, result.stderr
    env["RELEASE_TAG"] = "v0.7.4"
    result = _release_step(repo, env, "Commit and push")
    assert result.returncode == 0, result.stderr
    tagged = git(remote, "rev-parse", "refs/tags/v0.7.4")
    git(repo, "commit", "--allow-empty", "-m", "feat!: next release")
    env["RELEASE_TAG"] = ""
    result = _release_step(repo, env, "Update the package version")
    assert result.returncode == 0, result.stderr
    assert git(repo, "rev-parse", "HEAD") == tagged
    assert Path(env["GITHUB_OUTPUT"]).read_text().endswith("tag=v0.7.4\nexisting=true\n")


@pytest.mark.repo
def test_release_inputs_and_skip_conditions():
    workflow = Path(__file__).resolve().parents[1] / ".github/workflows/release-version.yml"
    config = yaml.safe_load(workflow.read_text())
    inputs = config[True]["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"bump", "version"}
    assert inputs["bump"]["default"] == "auto"
    assert inputs["bump"]["options"] == ["auto", "patch", "minor", "major"]
    steps = config["jobs"]["release"]["steps"]
    names = ("Validate the release", "Smoke-test incremental adoption", "Commit and push", "Publish GitHub release")
    release_steps = [step for step in steps if step.get("name", "").startswith(names)]
    assert len(release_steps) == len(names)
    for name, step in zip(names, release_steps):
        assert step["name"].startswith(name)
        assert "steps.version.outputs.release == 'true'" in step["if"]
    assert release_steps[-1]["env"]["RELEASE_WHEEL"] == "${{ steps.wheel.outputs.path }}"


@pytest.mark.skipif(sys.version_info < (3, 11), reason='The workflow uses Python 3.12 and tomllib.')
def test_release_runs_required_checks_on_the_version_commit_first(tmp_path):
    repo, remote, env = _release_repo(tmp_path)
    for prefix in ('Update the package version', 'Commit and push'):
        result = _release_step(repo, env, prefix)
        assert result.returncode == 0, result.stderr
    assert Path(env['GH_DISPATCH_LOG']).read_text().splitlines() == [
        f'workflow run {name} --ref release/v0.7.4'
        for name in ('ci.yml', 'no-code-checks.yml', 'inventory-example.yml', 'pr-title.yml')]
    assert 'All 2 required checks passed' in result.stdout
    # The temporary branch is gone once main and the tag are pushed.
    assert git(remote, 'branch', '--list', 'release/*') == ''


@pytest.mark.skipif(sys.version_info < (3, 11), reason='The workflow uses Python 3.12 and tomllib.')
@pytest.mark.parametrize('conclusions, message', [
    ({'quality': 'failure', 'pr-title': 'skipped'}, 'Required checks failed on the release commit: quality (failure)'),
    ({'quality': 'success'}, 'Timed out waiting for required checks: pr-title'),
])
def test_release_pushes_nothing_to_main_unless_required_checks_pass(tmp_path, conclusions, message):
    repo, remote, env = _release_repo(tmp_path)
    original = git(remote, 'rev-parse', 'main')
    env.update(GH_CHECK_RUNS=str(_check_runs(tmp_path, **conclusions)), RELEASE_CHECK_MINUTES='0')
    result = _release_step(repo, env, 'Update the package version')
    assert result.returncode == 0, result.stderr
    result = _release_step(repo, env, 'Commit and push')
    assert result.returncode != 0
    assert message in result.stderr
    assert git(remote, 'rev-parse', 'main') == original
    assert git(remote, 'tag', '--list', 'v0.7.4') == ''
    assert git(remote, 'branch', '--list', 'release/*') == ''


def _release_docs_checker():
    import importlib.util

    path = Path(__file__).resolve().parents[1] / "scripts" / "check_release_docs.py"
    spec = importlib.util.spec_from_file_location("check_release_docs", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _docs_root(tmp_path, pin="v1.2.3", query="Available from v1.2.0."):
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text(f"pip install 'ubiq[gherkin] @ git+https://github.com/Ltilak13/ubiq.git@{pin}'\n")
    (tmp_path / "docs" / "query.md").write_text(query + "\n")
    return tmp_path


def test_release_docs_accept_matching_pin_and_released_claims(tmp_path):
    check = _release_docs_checker().check
    assert check("1.2.3", _docs_root(tmp_path)) == []


def test_release_docs_reject_stale_pin(tmp_path):
    check = _release_docs_checker().check
    problems = check("1.2.4", _docs_root(tmp_path))
    assert problems == ["README.md: install pin v1.2.3 must be v1.2.4"]


def test_release_docs_reject_unreleased_claims(tmp_path):
    check = _release_docs_checker().check
    root = _docs_root(tmp_path, query="Relationship queries are unreleased.")
    problems = check("v1.2.3", root)
    assert len(problems) == 1 and problems[0].startswith("docs/query.md:1:")


@pytest.mark.repo
@pytest.mark.skipif(sys.version_info < (3, 11), reason="The check reads pyproject.toml with tomllib.")
def test_repository_docs_match_the_package_version():
    import tomllib

    root = Path(__file__).resolve().parents[1]
    current = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
    assert _release_docs_checker().check(current, root) == []


def test_release_docs_check_every_pin_site(tmp_path):
    check = _release_docs_checker().check
    root = _docs_root(tmp_path)
    (root / "docs" / "guide.md").write_text("Use `uses: Ltilak13/ubiq@main`.\n")
    (root / ".pre-commit-hooks.yaml").write_text("#   - repo: https://github.com/Ltilak13/ubiq\n#     rev: v0.5.0\n")
    (root / "skills" / "apply-ubiq").mkdir(parents=True)
    (root / "skills" / "apply-ubiq" / "SKILL.md").write_text("Install the skills.\n")
    assert check("1.2.3", root) == [
        ".pre-commit-hooks.yaml: install pin v0.5.0 must be v1.2.3",
        "docs/guide.md: install pin main must be v1.2.3",
        "skills/apply-ubiq/SKILL.md: no install pin found",
    ]


def test_release_docs_update_every_pin_site(tmp_path):
    module = _release_docs_checker()
    root = _docs_root(tmp_path)
    (root / "docs" / "guide.md").write_text("Use `uses: Ltilak13/ubiq@main` or `git+https://github.com/Ltilak13/ubiq@v1.0.0`.\n")
    hooks = "repos:\n  - repo: https://github.com/Ltilak13/ubiq\n    rev: v0.5.0\n  - repo: local\n"
    (root / ".pre-commit-hooks.yaml").write_text(hooks)
    module.update_pin("1.3.0", root)
    assert (root / "docs" / "guide.md").read_text() == (
        "Use `uses: Ltilak13/ubiq@v1.3.0` or `git+https://github.com/Ltilak13/ubiq@v1.3.0`.\n")
    assert (root / ".pre-commit-hooks.yaml").read_text() == hooks.replace("v0.5.0", "v1.3.0")
    assert module.check("1.3.0", root) == []


def test_pinned_docs_cannot_name_what_their_tag_lacks(tmp_path):
    module = _release_docs_checker()
    root = tmp_path
    (root / "src" / "ubiq").mkdir(parents=True)
    cli = 'sub.add_parser("check")\n'
    (root / "src" / "ubiq" / "cli.py").write_text(cli)
    (root / ".pre-commit-hooks.yaml").write_text("- id: ubiq-check\n")
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "old")
    git(root, "tag", "v1.0.0")
    (root / "src" / "ubiq" / "cli.py").write_text(cli + 'sub.add_parser("next")\n')
    (root / ".pre-commit-hooks.yaml").write_text("- id: ubiq-check\n- id: ubiq-maps\n")
    (root / "README.md").write_text(
        "pip install 'ubiq.git@v1.0.0'\n\n```sh\nubiq check\n```\n\nRun `ubiq next`, or ubiq is fine.\n")
    (root / "docs").mkdir()
    (root / "docs" / "guide.md").write_text("Use `uses: Ltilak13/ubiq@v1.0.0` with `id: ubiq-maps`.\n")
    assert module.check_pinned(root) == [
        "README.md: names `ubiq next`, which v1.0.0 lacks",
        "docs/guide.md: names hook id ubiq-maps, which v1.0.0 lacks",
    ]
    assert module.main(["x", "--pinned", str(root)]) == 1
    (root / "README.md").write_text("pip install 'ubiq.git@v9.9.9'\nRun `ubiq next`.\n")
    (root / "docs" / "guide.md").unlink()
    assert module.check_pinned(root) == []  # a tag that git cannot resolve is skipped


@pytest.mark.repo
def test_release_workflow_commits_every_pinned_doc():
    workflow = Path(__file__).resolve().parents[1] / ".github/workflows/release-version.yml"
    steps = yaml.safe_load(workflow.read_text())["jobs"]["release"]["steps"]
    step = next(step for step in steps if step.get("name", "").startswith("Commit and push"))
    for name in _release_docs_checker().PINNED_DOCS:
        assert name in step["run"], name


@pytest.mark.repo
def test_release_workflow_checks_documentation_for_new_tags():
    workflow = Path(__file__).resolve().parents[1] / ".github/workflows/release-version.yml"
    steps = yaml.safe_load(workflow.read_text())["jobs"]["release"]["steps"]
    step = next(step for step in steps if step.get("name") == "Check the release documentation")
    assert "check_release_docs.py --update-pin" in step["run"]
    assert "outputs.existing == 'false'" in step["if"]


def test_release_docs_update_the_pin_and_still_reject_unreleased_claims(tmp_path):
    main = _release_docs_checker().main
    root = _docs_root(tmp_path)
    assert main(["check", "--update-pin", "1.3.0", str(root)]) == 0
    assert (root / "README.md").read_text() == (
        "pip install 'ubiq[gherkin] @ git+https://github.com/Ltilak13/ubiq.git@v1.3.0'\n")
    (root / "docs" / "query.md").write_text("Relationship queries are unreleased.\n")
    assert main(["check", "--update-pin", "1.3.1", str(root)]) == 1


@pytest.mark.repo
@pytest.mark.skipif(sys.version_info < (3, 11), reason='The workflow uses Python 3.12 and tomllib.')
def test_release_commits_the_readme_pin_with_the_version(tmp_path):
    repo, remote, env = _release_repo(tmp_path)
    (repo / 'README.md').write_text("pip install 'ubiq[gherkin] @ git+https://github.com/Ltilak13/ubiq.git@v0.7.3'\n")
    git(repo, 'add', 'README.md')
    git(repo, 'commit', '-m', 'docs: add install pin')
    git(repo, 'push', 'origin', 'main')
    env = {**env, 'RELEASE_BASE_SHA': git(repo, 'rev-parse', 'HEAD')}
    for prefix in ('Update the package version', 'Commit and push'):
        if prefix == 'Commit and push':
            subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / 'scripts/check_release_docs.py'),
                            '--update-pin', 'v0.7.4', str(repo)], check=True)
        result = _release_step(repo, env, prefix)
        assert result.returncode == 0, result.stderr
    tagged = git(remote, 'rev-parse', 'refs/tags/v0.7.4^{commit}')
    assert git(remote, 'show', f'{tagged}:README.md') == (
        "pip install 'ubiq[gherkin] @ git+https://github.com/Ltilak13/ubiq.git@v0.7.4'")


@pytest.mark.repo
def test_the_documented_relationship_query_resolves_to_the_acceptance_record(capsys):
    """The query guide's release example runs as written (issue 216): a stale claim cannot pass."""
    import shlex

    from ubiq.cli import main

    root = Path(__file__).resolve().parents[1]
    [line] = [line.strip() for line in (root / "docs/query.md").read_text().splitlines()
              if line.strip().startswith("ubiq query") and "REQ-RELEASE" in line and "verified_by" in line]
    args = shlex.split(line)[1:]
    args[args.index("--root") + 1] = str(root / args[args.index("--root") + 1])
    assert main(args) == 0
    out = capsys.readouterr().out
    assert out.startswith("query: ok (1 records)") and "#/acceptance/" in out


@pytest.mark.repo
def test_release_workflow_runs_its_logic_from_the_script():
    text = (SCRIPT.parents[1] / ".github/workflows/release-version.yml").read_text()
    assert "python scripts/release_version.py version" in text
    assert 'python scripts/release_version.py wait-for-checks "$commit"' in text
    assert "python - " not in text


@pytest.mark.repo
def test_release_dry_run_covers_what_the_release_pins_and_runs():
    """The dry-run job runs on every file the release rewrites or executes, and calls the same steps."""
    import re

    root = Path(__file__).resolve().parents[1]
    workflow = yaml.safe_load((root / ".github/workflows/release-dry-run.yml").read_text())
    paths = set(workflow[True]["pull_request"]["paths"])
    pinned = re.search(r"PINNED_DOCS = \((.*?)\)", (root / "scripts/check_release_docs.py").read_text(), re.DOTALL)
    pinned_files = set(re.findall(r'"([^"]+)"', pinned[1]))

    def covered(name):
        return any(name == path or (path.endswith("/**") and name.startswith(path[:-2])) for path in paths)

    needed = {".github/workflows/release-version.yml", ".github/workflows/release-dry-run.yml",
              "scripts/release_version.py", "scripts/check_no_code_recipe.sh", "pyproject.toml", *pinned_files}
    assert sorted(name for name in needed if not covered(name)) == []
    job = workflow["jobs"]["release-dry-run"]
    assert any(step.get("run") == "scripts/release_dry_run.sh" for step in job["steps"])
    dry_run = (root / "scripts/release_dry_run.sh").read_text()
    for step in ("release_version.py version", "check_release_docs.py --update-pin", "release_validate.sh",
                 "check_no_code_recipe.sh", "check_self_adoption.py"):
        assert step in dry_run
    assert "git push" not in dry_run and "git tag" not in dry_run and "gh " not in dry_run
    release = (root / ".github/workflows/release-version.yml").read_text()
    assert "scripts/release_validate.sh" in release
